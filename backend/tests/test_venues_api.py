"""API tests for the /api/venues endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from models import User, UserRole
from tests.factories import auth_headers, make_event, make_user, make_venue

TEN_AM = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)
NEW_VENUE = {"name": "Innovation Hub", "location": "Building B, Level 3", "capacity": 80}


def iso(value: datetime) -> str:
    """Format a UTC datetime the way the frontend sends it, e.g. 2027-01-15T10:00:00Z."""
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def window(start: datetime, hours: int) -> dict[str, str]:
    """Build the start_time and end_time query parameters for an availability check."""
    return {"start_time": iso(start), "end_time": iso(start + timedelta(hours=hours))}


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


# --- POST /api/venues -----------------------------------------------------------------


def test_admin_can_create_a_venue(client: TestClient, admin: User) -> None:
    response = client.post(
        "/api/venues",
        json={**NEW_VENUE, "amenities": ["whiteboards", "wifi"], "hourly_rate": 180},
        headers=auth_headers(admin),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "Innovation Hub"
    assert body["amenities"] == ["whiteboards", "wifi"]
    assert body["is_active"] is True


def test_normal_user_cannot_create_a_venue(client: TestClient, user: User) -> None:
    response = client.post("/api/venues", json=NEW_VENUE, headers=auth_headers(user))

    assert response.status_code == 403


def test_create_requires_login(client: TestClient) -> None:
    assert client.post("/api/venues", json=NEW_VENUE).status_code == 401


def test_create_rejects_a_duplicate_name(client: TestClient, admin: User) -> None:
    client.post("/api/venues", json=NEW_VENUE, headers=auth_headers(admin))

    response = client.post(
        "/api/venues", json={**NEW_VENUE, "name": "innovation hub"}, headers=auth_headers(admin)
    )

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


@pytest.mark.parametrize("changes", [{"capacity": 0}, {"name": "  "}, {"hourly_rate": -5}])
def test_create_rejects_invalid_values(
    client: TestClient, admin: User, changes: dict[str, object]
) -> None:
    response = client.post(
        "/api/venues", json={**NEW_VENUE, **changes}, headers=auth_headers(admin)
    )

    assert response.status_code == 422


# --- GET /api/venues and /api/venues/{id} ---------------------------------------------


def test_list_returns_active_venues_sorted_by_name(
    client: TestClient, user: User, db_session: Session
) -> None:
    make_venue(db_session, name="Rooftop Pavilion")
    make_venue(db_session, name="Grand Ballroom")
    make_venue(db_session, name="Closed Hall", is_active=False)
    db_session.commit()

    response = client.get("/api/venues", headers=auth_headers(user))

    assert response.status_code == 200
    assert [venue["name"] for venue in response.json()] == ["Grand Ballroom", "Rooftop Pavilion"]


def test_only_an_admin_can_list_inactive_venues(
    client: TestClient, user: User, admin: User, db_session: Session
) -> None:
    make_venue(db_session, name="Closed Hall", is_active=False)
    db_session.commit()

    as_user = client.get("/api/venues?include_inactive=true", headers=auth_headers(user))
    as_admin = client.get("/api/venues?include_inactive=true", headers=auth_headers(admin))

    assert as_user.json() == []
    assert [venue["name"] for venue in as_admin.json()] == ["Closed Hall"]


def test_venues_can_be_read_without_logging_in(client: TestClient, db_session: Session) -> None:
    venue = make_venue(db_session)
    make_venue(db_session, name="Closed Hall", is_active=False)
    db_session.commit()

    listed = client.get("/api/venues")
    with_inactive = client.get("/api/venues?include_inactive=true")
    fetched = client.get(f"/api/venues/{venue.id}")

    assert listed.status_code == 200
    assert [item["name"] for item in listed.json()] == ["Innovation Hub"]
    # Inactive venues are shown to admins only, so a visitor gets the same list.
    assert [item["name"] for item in with_inactive.json()] == ["Innovation Hub"]
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Innovation Hub"


def test_list_rejects_a_bad_token_and_a_suspended_account(
    client: TestClient, db_session: Session
) -> None:
    suspended = make_user(db_session, email="gone@example.com", is_active=False)
    db_session.commit()

    bad_token = client.get("/api/venues", headers={"Authorization": "Bearer not-a-real-token"})
    as_suspended = client.get("/api/venues", headers=auth_headers(suspended))

    assert bad_token.status_code == 401
    assert as_suspended.status_code == 403


def test_changing_a_venue_still_needs_a_login(client: TestClient, db_session: Session) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    assert client.post("/api/venues", json={**NEW_VENUE, "name": "Other"}).status_code == 401
    assert client.put(f"/api/venues/{venue.id}", json={"capacity": 10}).status_code == 401


def test_get_returns_one_venue(client: TestClient, user: User, db_session: Session) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    response = client.get(f"/api/venues/{venue.id}", headers=auth_headers(user))

    assert response.status_code == 200
    assert response.json()["location"] == "Building B, Level 3"


def test_get_returns_404_for_an_unknown_venue(client: TestClient, user: User) -> None:
    response = client.get("/api/venues/99", headers=auth_headers(user))

    assert response.status_code == 404
    assert response.json()["detail"] == "Venue 99 does not exist."


# --- PUT /api/venues/{id} -------------------------------------------------------------


def test_admin_can_update_some_fields(
    client: TestClient, admin: User, db_session: Session
) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    response = client.put(
        f"/api/venues/{venue.id}", json={"capacity": 120}, headers=auth_headers(admin)
    )

    assert response.status_code == 200
    assert response.json()["capacity"] == 120
    assert response.json()["name"] == "Innovation Hub"


def test_normal_user_cannot_update_a_venue(
    client: TestClient, user: User, db_session: Session
) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    response = client.put(
        f"/api/venues/{venue.id}", json={"capacity": 120}, headers=auth_headers(user)
    )

    assert response.status_code == 403


def test_update_returns_404_for_an_unknown_venue(client: TestClient, admin: User) -> None:
    response = client.put("/api/venues/99", json={"capacity": 10}, headers=auth_headers(admin))

    assert response.status_code == 404


def test_update_rejects_a_name_used_by_another_venue(
    client: TestClient, admin: User, db_session: Session
) -> None:
    make_venue(db_session, name="Grand Ballroom")
    venue = make_venue(db_session, name="Innovation Hub")
    db_session.commit()

    response = client.put(
        f"/api/venues/{venue.id}", json={"name": "Grand Ballroom"}, headers=auth_headers(admin)
    )

    assert response.status_code == 409


# --- availability ---------------------------------------------------------------------


def test_free_venue_is_reported_as_available(
    client: TestClient, user: User, db_session: Session
) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    response = client.get(
        f"/api/venues/{venue.id}/availability", params=window(TEN_AM, 2), headers=auth_headers(user)
    )

    assert response.status_code == 200
    assert response.json() == {
        "venue": {
            "id": venue.id,
            "name": "Innovation Hub",
            "location": "Building B, Level 3",
            "capacity": 80,
            "amenities": [],
            "hourly_rate": 0.0,
            "is_active": True,
            "latitude": None,
            "longitude": None,
        },
        "available": True,
        "reason": None,
        "conflicts": [],
    }


def test_booked_venue_lists_the_conflicting_event(
    client: TestClient, user: User, db_session: Session
) -> None:
    venue = make_venue(db_session)
    make_event(db_session, venue, start_time=TEN_AM, end_time=TEN_AM + timedelta(hours=4))
    db_session.commit()

    response = client.get(
        f"/api/venues/{venue.id}/availability",
        params=window(TEN_AM + timedelta(hours=1), 1),
        headers=auth_headers(user),
    )

    body = response.json()
    assert body["available"] is False
    assert "already booked" in body["reason"]
    assert body["conflicts"][0]["title"] == "Python AI Workshop"
    assert body["conflicts"][0]["start_time"].startswith("2027-01-15T10:00:00")


def test_availability_needs_a_big_enough_venue(
    client: TestClient, user: User, db_session: Session
) -> None:
    venue = make_venue(db_session, capacity=25)
    db_session.commit()

    response = client.get(
        f"/api/venues/{venue.id}/availability",
        params={**window(TEN_AM, 2), "min_capacity": 40},
        headers=auth_headers(user),
    )

    assert response.json()["available"] is False


def test_availability_rejects_a_window_that_ends_before_it_starts(
    client: TestClient, user: User, db_session: Session
) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    response = client.get(
        f"/api/venues/{venue.id}/availability",
        params={"start_time": iso(TEN_AM), "end_time": iso(TEN_AM - timedelta(hours=1))},
        headers=auth_headers(user),
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "end_time must be after start_time."


def test_availability_requires_both_times(
    client: TestClient, user: User, db_session: Session
) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    response = client.get(
        f"/api/venues/{venue.id}/availability",
        params={"start_time": iso(TEN_AM)},
        headers=auth_headers(user),
    )

    assert response.status_code == 422


def test_availability_returns_404_for_an_unknown_venue(client: TestClient, user: User) -> None:
    response = client.get(
        "/api/venues/99/availability", params=window(TEN_AM, 2), headers=auth_headers(user)
    )

    assert response.status_code == 404


def test_availability_for_all_venues_shows_free_and_taken(
    client: TestClient, user: User, db_session: Session
) -> None:
    make_venue(db_session, name="Boardroom", capacity=25)
    hub = make_venue(db_session, name="Innovation Hub", capacity=80)
    make_venue(db_session, name="Grand Ballroom", capacity=300)
    make_event(db_session, hub, start_time=TEN_AM, end_time=TEN_AM + timedelta(hours=2))
    db_session.commit()

    response = client.get(
        "/api/venues/availability",
        params={**window(TEN_AM, 1), "min_capacity": 50},
        headers=auth_headers(user),
    )

    assert response.status_code == 200
    assert [(item["venue"]["name"], item["available"]) for item in response.json()] == [
        ("Innovation Hub", False),
        ("Grand Ballroom", True),
    ]


def test_availability_can_be_checked_without_logging_in(
    client: TestClient, db_session: Session
) -> None:
    hub = make_venue(db_session, name="Innovation Hub", capacity=80)
    make_event(db_session, hub, start_time=TEN_AM, end_time=TEN_AM + timedelta(hours=2))
    db_session.commit()

    for_all = client.get("/api/venues/availability", params=window(TEN_AM, 1))
    for_one = client.get(f"/api/venues/{hub.id}/availability", params=window(TEN_AM, 1))
    later = client.get(
        f"/api/venues/{hub.id}/availability", params=window(TEN_AM + timedelta(hours=2), 1)
    )

    assert for_all.status_code == 200
    assert [(item["venue"]["name"], item["available"]) for item in for_all.json()] == [
        ("Innovation Hub", False)
    ]
    assert for_one.status_code == 200
    assert for_one.json()["available"] is False
    assert later.json()["available"] is True
