"""Tests for venue map positions and the hosts' policy documents API."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import rag.knowledge as knowledge
from models import UserRole
from schemas.venue import VenueCreate, VenueUpdate
from services import geocoding, venue_service
from tests.factories import auth_headers, make_event, make_user, make_venue


@pytest.fixture()
def fake_map(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Answer map lookups from a small table and record every query."""
    places = {
        "Hitex Rd, Hyderabad, Telangana": (17.47, 78.37),
        "Pune, Maharashtra": (18.52, 73.86),
    }
    asked: list[str] = []

    def search(query: str) -> tuple[float, float] | None:
        asked.append(query)
        return places.get(query)

    monkeypatch.setattr(geocoding, "_search", search)
    monkeypatch.setattr(geocoding, "SECONDS_BETWEEN_REQUESTS", 0)
    return asked


def test_lookup_falls_back_from_the_full_address_to_the_city(fake_map: list[str]) -> None:
    found = geocoding.find_coordinates("Unknown Hall", "12 Some Lane, Kothrud, Pune, Maharashtra")

    assert found == (18.52, 73.86)
    assert fake_map == [
        "Unknown Hall, 12 Some Lane, Kothrud, Pune, Maharashtra",
        "12 Some Lane, Kothrud, Pune, Maharashtra",
        "Pune, Maharashtra",
    ]


def test_new_venue_gets_its_position_and_a_moved_one_gets_a_new_one(
    db_session: Session, fake_map: list[str]
) -> None:
    venue = venue_service.create_venue(
        db_session, VenueCreate(name="Expo Hall", location="Hitex Rd, Hyderabad, Telangana", capacity=500)
    )
    assert (venue.latitude, venue.longitude) == (17.47, 78.37)

    moved = venue_service.update_venue(db_session, venue.id, VenueUpdate(location="Kothrud, Pune, Maharashtra"))
    assert (moved.latitude, moved.longitude) == (18.52, 73.86)

    asked_before = len(fake_map)
    venue_service.update_venue(db_session, venue.id, VenueUpdate(capacity=600))
    assert len(fake_map) == asked_before


def test_a_venue_that_cannot_be_found_is_still_saved(db_session: Session) -> None:
    venue = venue_service.create_venue(db_session, VenueCreate(name="Hall", location="Nowhere", capacity=10))

    assert venue.id is not None
    assert (venue.latitude, venue.longitude) == (None, None)


def test_a_position_sent_by_the_host_is_kept(db_session: Session, fake_map: list[str]) -> None:
    venue = venue_service.create_venue(
        db_session, VenueCreate(name="Hall", location="Pune, Maharashtra", capacity=10, latitude=18.5, longitude=73.8)
    )

    assert (venue.latitude, venue.longitude) == (18.5, 73.8)
    assert fake_map == []


@pytest.fixture()
def fake_embeddings(monkeypatch: pytest.MonkeyPatch, patched_session_factory: None) -> None:
    """Embed text as a fixed small vector, so no model is loaded."""
    monkeypatch.setattr(knowledge, "_embed_texts", lambda texts: [[1.0, 0.0] for _ in texts])


def test_hosts_add_list_read_replace_and_delete_policies(
    client: TestClient, db_session: Session, fake_embeddings: None
) -> None:
    host = make_user(db_session, email="host@example.com", role=UserRole.ADMIN.value)
    attendee = make_user(db_session, email="asha@example.com")
    db_session.commit()
    text = "Hackathon teams have 2 to 4 members. Check-in closes 30 minutes after the start."

    added = client.post(
        "/api/knowledge",
        json={"title": "Hackathon Rules", "category": "hackathon_rules", "text": text},
        headers=auth_headers(host),
    )
    assert added.status_code == 201
    body: dict[str, Any] = added.json()
    assert body["source"] == "hackathon_rules.md"
    assert body["title"] == "Hackathon Rules"
    assert body["text"] == text
    assert body["chunk_count"] == 1

    listed = client.get("/api/knowledge", headers=auth_headers(host)).json()
    assert [doc["title"] for doc in listed] == ["Hackathon Rules"]
    assert client.get(f"/api/knowledge/{body['id']}", headers=auth_headers(host)).json()["text"] == text

    replaced = client.post(
        "/api/knowledge",
        json={"title": "Hackathon Rules", "category": "hackathon_rules", "text": text + " Bring a laptop."},
        headers=auth_headers(host),
    )
    assert replaced.json()["id"] == body["id"]
    assert replaced.json()["text"].endswith("Bring a laptop.")

    assert client.get("/api/knowledge", headers=auth_headers(attendee)).status_code == 403
    assert client.get("/api/knowledge").status_code == 401

    assert client.delete(f"/api/knowledge/{body['id']}", headers=auth_headers(host)).status_code == 204
    assert client.get("/api/knowledge", headers=auth_headers(host)).json() == []
    assert client.delete(f"/api/knowledge/{body['id']}", headers=auth_headers(host)).status_code == 404


def test_long_policies_are_put_back_together_from_their_chunks(fake_embeddings: None) -> None:
    words = [f"word{n}" for n in range(500)]
    knowledge.add_documents([{"source": "long.md", "title": "Long", "text": " ".join(words)}])

    (document,) = knowledge.list_documents()

    assert len(document.chunks) > 1
    assert knowledge.document_text(document).split() == words


def test_policies_for_a_venue_and_an_event_are_kept_apart(
    client: TestClient, db_session: Session, fake_embeddings: None
) -> None:
    host = make_user(db_session, email="host@example.com", role=UserRole.ADMIN.value)
    hall = make_venue(db_session, name="T-Hub Innovation Hall")
    other_hall = make_venue(db_session, name="HITEX Exhibition Centre")
    hackathon = make_event(db_session, hall, title="Namma Hack")
    db_session.commit()
    headers = auth_headers(host)

    def add(title: str, **scope: int) -> dict[str, Any]:
        reply = client.post(
            "/api/knowledge",
            json={"title": title, "category": "general", "text": f"{title}: these are the rules for it.", **scope},
            headers=headers,
        )
        assert reply.status_code == 201, reply.text
        return reply.json()

    site = add("Registration")
    venue_rule = add("Parking", venue_id=hall.id)
    other_venue_rule = add("Parking", venue_id=other_hall.id)
    event_rule = add("Team size", event_id=hackathon.id)

    assert site["applies_to"] == "Whole site" and site["source"] == "registration.md"
    assert venue_rule["applies_to"] == "Venue: T-Hub Innovation Hall"
    assert venue_rule["source"] == f"venue-{hall.id}-parking.md"
    assert other_venue_rule["id"] != venue_rule["id"]
    assert event_rule["applies_to"] == "Event: Namma Hack"

    def listed(query: str) -> list[str]:
        return [doc["title"] for doc in client.get(f"/api/knowledge{query}", headers=headers).json()]

    assert listed(f"?venue_id={hall.id}") == ["Parking"]
    assert listed(f"?event_id={hackathon.id}") == ["Team size"]
    assert listed("?scope=site") == ["Registration"]

    public = client.get(f"/api/events/{hackathon.id}/policies")
    assert public.status_code == 200
    assert [(rule["title"], rule["applies_to"]) for rule in public.json()] == [
        ("Team size", "Event: Namma Hack"),
        ("Parking", "Venue: T-Hub Innovation Hall"),
    ]

    both = client.post(
        "/api/knowledge",
        json={"title": "X", "text": "Some rule text that is long enough.", "event_id": hackathon.id, "venue_id": hall.id},
        headers=headers,
    )
    missing = client.post(
        "/api/knowledge", json={"title": "X", "text": "Some rule text that is long enough.", "event_id": 9999}, headers=headers
    )
    assert both.status_code == 422
    assert missing.status_code == 404


def test_search_for_an_event_uses_its_rules_its_venue_and_the_site_only(
    db_session: Session, fake_embeddings: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    hall = make_venue(db_session, name="T-Hub Innovation Hall")
    other_hall = make_venue(db_session, name="HITEX Exhibition Centre")
    hackathon = make_event(db_session, hall, title="Namma Hack")
    db_session.commit()
    knowledge.add_documents(
        [
            {"source": "site.md", "text": "Registration is free for everyone."},
            {"source": "venue-a.md", "text": "T-Hub has no parking.", "venue_id": hall.id},
            {"source": "venue-b.md", "text": "HITEX has free parking.", "venue_id": other_hall.id},
            {"source": "event-a.md", "text": "Namma Hack teams have 2 to 4 members.", "event_id": hackathon.id},
        ]
    )
    monkeypatch.setattr(knowledge, "_embed_query", lambda _query: [1.0, 0.0])

    scoped = knowledge.query_knowledge_base("parking", top_k=10, event_id=hackathon.id)
    everything = knowledge.query_knowledge_base("parking", top_k=10)

    assert sorted(match["source"] for match in scoped) == ["event-a.md", "site.md", "venue-a.md"]
    assert {match["source"]: match["applies_to"] for match in everything} == {
        "site.md": "Whole site",
        "venue-a.md": "Venue: T-Hub Innovation Hall",
        "venue-b.md": "Venue: HITEX Exhibition Centre",
        "event-a.md": "Event: Namma Hack",
    }


def test_sources_are_named_by_title_and_scope() -> None:
    assert knowledge.source_label({"source": "venue-8-parking.md", "title": "Parking", "applies_to": "Venue: T-Hub"}) == "Parking (Venue: T-Hub)"
    assert knowledge.source_label({"source": "registration.md", "title": "Registration", "applies_to": "Whole site"}) == "Registration"
    assert knowledge.source_label({"source": "old_policy.md", "title": "old_policy.md"}) == "old_policy.md"
