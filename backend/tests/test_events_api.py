"""API tests for the /api/events endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from models import User, UserRole, Venue
from tests.factories import auth_headers, make_event, make_registration, make_user, make_venue

TEN_AM = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)


def iso(value: datetime) -> str:
    """Format a UTC datetime the way the frontend sends it, e.g. 2027-01-15T10:00:00Z."""
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def new_event(venue_id: int, **overrides: object) -> dict[str, object]:
    """Build a valid request body for POST /api/events."""
    body: dict[str, object] = {
        "title": "Python AI Workshop",
        "venue_id": venue_id,
        "start_time": iso(TEN_AM),
        "end_time": iso(TEN_AM + timedelta(hours=4)),
        "capacity": 40,
        "category": "workshop",
    }
    body.update(overrides)
    return body


@pytest.fixture()
def admin(db_session: Session) -> User:
    user = make_user(db_session, email="admin@example.com", role=UserRole.ADMIN.value)
    db_session.commit()
    return user


@pytest.fixture()
def user(db_session: Session) -> User:
    account = make_user(db_session, email="user@example.com")
    db_session.commit()
    return account


@pytest.fixture()
def venue(db_session: Session) -> Venue:
    hall = make_venue(db_session)
    db_session.commit()
    return hall


# --- POST /api/events -----------------------------------------------------------------


def test_admin_can_create_an_event(client: TestClient, admin: User, venue: Venue) -> None:
    response = client.post("/api/events", json=new_event(venue.id), headers=auth_headers(admin))

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Python AI Workshop"
    assert body["status"] == "scheduled"
    assert body["venue_name"] == "Innovation Hub"
    assert body["created_by"] == admin.id
    assert body["start_time"] == "2027-01-15T10:00:00Z"
    assert body["confirmed_registrations"] == 0
    assert body["available_seats"] == 40


def test_only_an_admin_can_create_an_event(client: TestClient, user: User, venue: Venue) -> None:
    as_user = client.post("/api/events", json=new_event(venue.id), headers=auth_headers(user))
    logged_out = client.post("/api/events", json=new_event(venue.id))

    assert as_user.status_code == 403
    assert logged_out.status_code == 401


def test_create_reports_a_double_booking_with_the_conflicting_event(
    client: TestClient, admin: User, venue: Venue
) -> None:
    client.post(
        "/api/events", json=new_event(venue.id, title="Morning Summit"), headers=auth_headers(admin)
    )

    response = client.post(
        "/api/events", json=new_event(venue.id, title="Overlap"), headers=auth_headers(admin)
    )

    assert response.status_code == 409
    assert "already booked" in response.json()["detail"]
    assert response.json()["conflicts"][0]["title"] == "Morning Summit"


def test_create_maps_each_business_error_to_its_status_code(
    client: TestClient, admin: User, venue: Venue
) -> None:
    headers = auth_headers(admin)

    unknown_venue = client.post("/api/events", json=new_event(99), headers=headers)
    too_big = client.post("/api/events", json=new_event(venue.id, capacity=500), headers=headers)
    bad_times = client.post(
        "/api/events",
        json=new_event(venue.id, end_time=iso(TEN_AM - timedelta(hours=1))),
        headers=headers,
    )
    blank_title = client.post("/api/events", json=new_event(venue.id, title="  "), headers=headers)

    assert unknown_venue.status_code == 404
    assert too_big.status_code == 400
    assert bad_times.status_code == 422
    assert blank_title.status_code == 422


# --- GET /api/events and /api/events/{id} ---------------------------------------------


def test_list_returns_events_with_a_count(
    client: TestClient, user: User, venue: Venue, db_session: Session
) -> None:
    make_event(db_session, venue, title="LangGraph Workshop", category="workshop")
    make_event(
        db_session,
        venue,
        title="AI Summit",
        category="conference",
        start_time=TEN_AM + timedelta(days=1),
        end_time=TEN_AM + timedelta(days=1, hours=2),
    )
    db_session.commit()

    response = client.get("/api/events", headers=auth_headers(user))

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert [event["title"] for event in body["events"]] == ["LangGraph Workshop", "AI Summit"]


def test_list_filters_by_keyword_category_status_and_date(
    client: TestClient, user: User, venue: Venue, db_session: Session
) -> None:
    make_event(db_session, venue, title="LangGraph Workshop", category="workshop")
    make_event(
        db_session,
        venue,
        title="AI Summit",
        category="conference",
        status="cancelled",
        start_time=TEN_AM + timedelta(days=1),
        end_time=TEN_AM + timedelta(days=1, hours=2),
    )
    db_session.commit()
    headers = auth_headers(user)

    def titles(**params: object) -> list[str]:
        response = client.get("/api/events", params=params, headers=headers)
        assert response.status_code == 200
        return [event["title"] for event in response.json()["events"]]

    assert titles(query="langgraph") == ["LangGraph Workshop"]
    assert titles(category="conference") == ["AI Summit"]
    assert titles(status="cancelled") == ["AI Summit"]
    assert titles(start_date="2027-01-16") == ["AI Summit"]
    assert titles(end_date="2027-01-15") == ["LangGraph Workshop"]
    assert titles(start_date="2027-01-15", end_date="2027-01-16", limit=1) == ["LangGraph Workshop"]


def test_list_filters_by_the_city_or_name_of_the_venue(
    client: TestClient, db_session: Session
) -> None:
    hitex = make_venue(
        db_session, name="HITEX Exhibition Centre", location="Izzat Nagar, Hyderabad, Telangana"
    )
    nimhans = make_venue(
        db_session, name="NIMHANS Convention Centre", location="Hosur Rd, Bengaluru, Karnataka"
    )
    make_event(db_session, hitex, title="Cloud Native Day", category="conference")
    make_event(db_session, nimhans, title="GenAI Build Night", category="ai-ml")
    db_session.commit()

    def titles(**params: object) -> list[str]:
        response = client.get("/api/events", params=params)
        assert response.status_code == 200
        return [event["title"] for event in response.json()["events"]]

    assert titles(location="bengaluru") == ["GenAI Build Night"]
    assert titles(location="Telangana") == ["Cloud Native Day"]
    assert titles(location="hitex") == ["Cloud Native Day"]
    assert titles(location="Bengaluru", category="conference") == []
    assert titles(location="Mumbai") == []
    assert len(titles(location="  ")) == 2


def test_list_rejects_invalid_filters(client: TestClient, user: User) -> None:
    headers = auth_headers(user)

    assert client.get("/api/events?status=postponed", headers=headers).status_code == 422
    assert client.get("/api/events?limit=0", headers=headers).status_code == 422


def test_events_can_be_read_without_logging_in(
    client: TestClient, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue, title="Open Day")
    db_session.commit()

    listed = client.get("/api/events")
    fetched = client.get(f"/api/events/{event.id}")
    missing = client.get("/api/events/99")

    assert listed.status_code == 200
    assert [item["title"] for item in listed.json()["events"]] == ["Open Day"]
    assert fetched.status_code == 200
    assert fetched.json()["venue_name"] == "Innovation Hub"
    assert missing.status_code == 404


def test_changing_an_event_still_needs_a_login(
    client: TestClient, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue)
    db_session.commit()

    assert client.post("/api/events", json=new_event(venue.id)).status_code == 401
    assert client.put(f"/api/events/{event.id}", json={"capacity": 10}).status_code == 401
    assert client.delete(f"/api/events/{event.id}").status_code == 401
    assert client.post(f"/api/events/{event.id}/register").status_code == 401


def test_get_returns_one_event_with_seat_counts(
    client: TestClient, user: User, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue, capacity=40)
    make_registration(db_session, user, event)
    db_session.commit()

    response = client.get(f"/api/events/{event.id}", headers=auth_headers(user))

    assert response.status_code == 200
    assert response.json()["confirmed_registrations"] == 1
    assert response.json()["available_seats"] == 39
    assert "participants" not in response.json()


def test_get_returns_404_for_an_unknown_event(client: TestClient, user: User) -> None:
    response = client.get("/api/events/99", headers=auth_headers(user))

    assert response.status_code == 404
    assert response.json()["detail"] == "Event 99 not found."


# --- PUT /api/events/{id} -------------------------------------------------------------


def test_admin_can_update_some_fields(
    client: TestClient, admin: User, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue)
    db_session.commit()

    response = client.put(
        f"/api/events/{event.id}",
        json={"title": "Cloud & AI Meetup", "capacity": 50},
        headers=auth_headers(admin),
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Cloud & AI Meetup"
    assert response.json()["capacity"] == 50
    assert response.json()["start_time"] == "2027-01-15T10:00:00Z"


def test_update_enforces_the_booking_rules(
    client: TestClient, admin: User, user: User, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue, capacity=40)
    make_registration(db_session, user, event)
    make_registration(db_session, admin, event)
    db_session.commit()
    headers = auth_headers(admin)

    below_registered = client.put(f"/api/events/{event.id}", json={"capacity": 1}, headers=headers)
    above_venue = client.put(f"/api/events/{event.id}", json={"capacity": 500}, headers=headers)
    unknown = client.put("/api/events/99", json={"capacity": 10}, headers=headers)
    as_user = client.put(
        f"/api/events/{event.id}", json={"capacity": 10}, headers=auth_headers(user)
    )

    assert below_registered.status_code == 409
    assert above_venue.status_code == 400
    assert unknown.status_code == 404
    assert as_user.status_code == 403


# --- image_url ------------------------------------------------------------------------

IMAGE_URL = "https://img.example.com/events/2027/01/0123456789abcdef0123456789abcdef.webp"


def test_event_can_be_created_with_an_image_and_read_back(
    client: TestClient, admin: User, venue: Venue
) -> None:
    headers = auth_headers(admin)

    created = client.post(
        "/api/events", json=new_event(venue.id, image_url=f"  {IMAGE_URL} "), headers=headers
    )
    event_id = created.json()["id"]
    fetched = client.get(f"/api/events/{event_id}", headers=headers)
    listed = client.get("/api/events", headers=headers)

    assert created.status_code == 201
    assert created.json()["image_url"] == IMAGE_URL
    assert fetched.json()["image_url"] == IMAGE_URL
    assert listed.json()["events"][0]["image_url"] == IMAGE_URL


def test_event_without_an_image_returns_null(
    client: TestClient, admin: User, venue: Venue
) -> None:
    response = client.post("/api/events", json=new_event(venue.id), headers=auth_headers(admin))

    assert response.status_code == 201
    assert response.json()["image_url"] is None


@pytest.mark.parametrize(
    "image_url",
    [
        "javascript:alert(1)",
        "ftp://example.com/a.webp",
        "poster.webp",
        "//example.com/a.webp",
        "https://example.com/a b.webp",
        "https://example.com/" + "a" * 500,
    ],
)
def test_image_url_must_be_a_web_address_or_site_path(
    client: TestClient, admin: User, venue: Venue, image_url: str
) -> None:
    response = client.post(
        "/api/events", json=new_event(venue.id, image_url=image_url), headers=auth_headers(admin)
    )

    assert response.status_code == 422


def test_image_can_be_set_changed_and_removed_by_update(
    client: TestClient, admin: User, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue)
    db_session.commit()
    url = f"/api/events/{event.id}"
    headers = auth_headers(admin)

    added = client.put(url, json={"image_url": IMAGE_URL}, headers=headers)
    kept = client.put(url, json={"title": "Renamed"}, headers=headers)
    site_path = client.put(url, json={"image_url": "/images/events/workshop.webp"}, headers=headers)
    removed = client.put(url, json={"image_url": None}, headers=headers)

    assert added.json()["image_url"] == IMAGE_URL
    assert kept.json()["title"] == "Renamed"
    assert kept.json()["image_url"] == IMAGE_URL
    assert site_path.json()["image_url"] == "/images/events/workshop.webp"
    assert removed.status_code == 200
    assert removed.json()["image_url"] is None


def test_an_empty_image_url_removes_the_image(
    client: TestClient, admin: User, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue, image_url=IMAGE_URL)
    db_session.commit()

    response = client.put(
        f"/api/events/{event.id}", json={"image_url": ""}, headers=auth_headers(admin)
    )

    assert response.status_code == 200
    assert response.json()["image_url"] is None


# --- DELETE /api/events/{id} ----------------------------------------------------------


def test_admin_can_cancel_an_event_and_its_registrations(
    client: TestClient, admin: User, user: User, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue)
    make_registration(db_session, user, event)
    db_session.commit()

    response = client.delete(
        f"/api/events/{event.id}",
        params={"reason": "Speaker rescheduled"},
        headers=auth_headers(admin),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "cancelled"
    assert body["reason"] == "Speaker rescheduled"
    assert body["cancelled_registrations_count"] == 1

    after = client.get(f"/api/events/{event.id}", headers=auth_headers(user)).json()
    assert after["status"] == "cancelled"
    assert after["confirmed_registrations"] == 0


def test_cancel_twice_is_a_conflict_and_only_admins_can_cancel(
    client: TestClient, admin: User, user: User, venue: Venue, db_session: Session
) -> None:
    event = make_event(db_session, venue)
    db_session.commit()

    as_user = client.delete(f"/api/events/{event.id}", headers=auth_headers(user))
    first = client.delete(f"/api/events/{event.id}", headers=auth_headers(admin))
    second = client.delete(f"/api/events/{event.id}", headers=auth_headers(admin))
    unknown = client.delete("/api/events/99", headers=auth_headers(admin))

    assert as_user.status_code == 403
    assert first.status_code == 200
    assert second.status_code == 409
    assert unknown.status_code == 404
