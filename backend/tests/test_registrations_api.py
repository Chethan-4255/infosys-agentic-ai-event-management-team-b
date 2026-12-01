"""API tests for registering, cancelling, and listing registrations."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from models import Event, User, UserRole
from tests.factories import auth_headers, make_event, make_user, make_venue


@pytest.fixture()
def admin(db_session: Session) -> User:
    user = make_user(db_session, name="Admin", email="admin@example.com", role=UserRole.ADMIN.value)
    db_session.commit()
    return user


@pytest.fixture()
def alice(db_session: Session) -> User:
    user = make_user(db_session, name="Alice Smith", email="alice@example.com")
    db_session.commit()
    return user


@pytest.fixture()
def bob(db_session: Session) -> User:
    user = make_user(db_session, name="Bob Jones", email="bob@example.com")
    db_session.commit()
    return user


@pytest.fixture()
def event(db_session: Session) -> Event:
    workshop = make_event(db_session, make_venue(db_session), capacity=1)
    db_session.commit()
    return workshop


# --- POST /api/events/{id}/register ---------------------------------------------------


def test_user_can_register_without_sending_a_body(
    client: TestClient, alice: User, event: Event
) -> None:
    response = client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))

    assert response.status_code == 201
    body = response.json()
    assert body["event_id"] == event.id
    assert body["event_title"] == "Python AI Workshop"
    assert body["venue_name"] == "Innovation Hub"
    assert body["status"] == "confirmed"
    assert body["ticket_type"] == "standard"
    assert body["cancelled_at"] is None


def test_user_can_choose_a_ticket_type(client: TestClient, alice: User, event: Event) -> None:
    response = client.post(
        f"/api/events/{event.id}/register",
        json={"ticket_type": "student"},
        headers=auth_headers(alice),
    )

    assert response.status_code == 201
    assert response.json()["ticket_type"] == "student"


def test_register_rejects_duplicates_full_events_and_bad_input(
    client: TestClient, alice: User, bob: User, event: Event
) -> None:
    client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))

    duplicate = client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))
    full = client.post(f"/api/events/{event.id}/register", headers=auth_headers(bob))
    unknown = client.post("/api/events/99/register", headers=auth_headers(bob))
    bad_ticket = client.post(
        f"/api/events/{event.id}/register",
        json={"ticket_type": "platinum"},
        headers=auth_headers(bob),
    )
    logged_out = client.post(f"/api/events/{event.id}/register")

    assert duplicate.status_code == 409
    assert "already registered" in duplicate.json()["detail"]
    assert full.status_code == 409
    assert "full capacity" in full.json()["detail"]
    assert unknown.status_code == 404
    assert bad_ticket.status_code == 422
    assert logged_out.status_code == 401


# --- DELETE /api/events/{id}/register -------------------------------------------------


def test_user_can_cancel_and_the_seat_becomes_free(
    client: TestClient, alice: User, bob: User, event: Event
) -> None:
    client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))

    cancelled = client.delete(f"/api/events/{event.id}/register", headers=auth_headers(alice))
    bobs = client.post(f"/api/events/{event.id}/register", headers=auth_headers(bob))

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancelled_at"] is not None
    assert bobs.status_code == 201


def test_cancel_without_a_registration_is_not_found(
    client: TestClient, alice: User, bob: User, event: Event
) -> None:
    client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))

    someone_else = client.delete(f"/api/events/{event.id}/register", headers=auth_headers(bob))
    unknown_event = client.delete("/api/events/99/register", headers=auth_headers(alice))

    assert someone_else.status_code == 404
    assert unknown_event.status_code == 404
    still_there = client.get("/api/registrations/me", headers=auth_headers(alice)).json()
    assert still_there[0]["status"] == "confirmed"


# --- GET /api/events/{id}/registrations -----------------------------------------------


def test_admin_sees_the_participant_list(
    client: TestClient, admin: User, alice: User, event: Event
) -> None:
    client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))

    response = client.get(f"/api/events/{event.id}/registrations", headers=auth_headers(admin))

    assert response.status_code == 200
    assert [(row["participant_name"], row["participant_email"]) for row in response.json()] == [
        ("Alice Smith", "alice@example.com")
    ]


def test_participant_list_can_include_cancelled(
    client: TestClient, admin: User, alice: User, event: Event
) -> None:
    client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))
    client.delete(f"/api/events/{event.id}/register", headers=auth_headers(alice))
    url = f"/api/events/{event.id}/registrations"

    active_only = client.get(url, headers=auth_headers(admin))
    everyone = client.get(url, params={"include_cancelled": True}, headers=auth_headers(admin))

    assert active_only.json() == []
    assert [row["status"] for row in everyone.json()] == ["cancelled"]


def test_participant_list_is_for_admins_only(
    client: TestClient, admin: User, alice: User, event: Event
) -> None:
    as_user = client.get(f"/api/events/{event.id}/registrations", headers=auth_headers(alice))
    unknown = client.get("/api/events/99/registrations", headers=auth_headers(admin))

    assert as_user.status_code == 403
    assert unknown.status_code == 404


# --- GET /api/registrations/me --------------------------------------------------------


def test_my_registrations_lists_only_my_own(
    client: TestClient, alice: User, bob: User, db_session: Session
) -> None:
    venue = make_venue(db_session)
    workshop = make_event(db_session, venue, title="Workshop")
    db_session.commit()
    client.post(f"/api/events/{workshop.id}/register", headers=auth_headers(alice))
    client.post(f"/api/events/{workshop.id}/register", headers=auth_headers(bob))

    response = client.get("/api/registrations/me", headers=auth_headers(alice))

    assert response.status_code == 200
    assert [(row["event_title"], row["status"]) for row in response.json()] == [
        ("Workshop", "confirmed")
    ]


def test_my_registrations_shows_when_the_event_was_cancelled(
    client: TestClient, admin: User, alice: User, event: Event
) -> None:
    client.post(f"/api/events/{event.id}/register", headers=auth_headers(alice))
    client.delete(f"/api/events/{event.id}", headers=auth_headers(admin))

    mine = client.get("/api/registrations/me", headers=auth_headers(alice)).json()

    assert mine[0]["status"] == "cancelled"
    assert mine[0]["event_status"] == "cancelled"


def test_my_registrations_is_empty_for_a_new_user_and_requires_login(
    client: TestClient, alice: User
) -> None:
    assert client.get("/api/registrations/me", headers=auth_headers(alice)).json() == []
    assert client.get("/api/registrations/me").status_code == 401
