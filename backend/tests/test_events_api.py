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


def test_list_rejects_invalid_filters_and_requires_login(client: TestClient, user: User) -> None:
    headers = auth_headers(user)

    assert client.get("/api/events?status=postponed", headers=headers).status_code == 422
    assert client.get("/api/events?limit=0", headers=headers).status_code == 422
    assert client.get("/api/events").status_code == 401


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
