"""Tests for the registration business logic in services/registration_service.py."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from models import EventStatus, RegistrationStatus
from services.event_service import get_event
from services.exceptions import ConflictError, InvalidInputError, NotFoundError
from services.registration_service import (
    cancel_registration,
    cancel_registration_by_id,
    list_event_registrations,
    list_user_registrations,
    register_user_for_event,
)
from tests.factories import make_event, make_user, make_venue


def test_register_confirms_a_seat_and_reduces_availability(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session), capacity=40)
    db_session.commit()

    registration = register_user_for_event(db_session, user, event.id)

    assert registration.status == RegistrationStatus.CONFIRMED.value
    assert registration.ticket_type == "standard"
    assert registration.ticket_price is None
    assert registration.participant_email == "user@example.com"
    assert registration.event_title == "Python AI Workshop"
    assert get_event(db_session, event.id).available_seats == 39


def test_user_cannot_register_twice_for_the_same_event(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()
    first = register_user_for_event(db_session, user, event.id)

    with pytest.raises(ConflictError, match=f"registration_id={first.id}"):
        register_user_for_event(db_session, user, event.id)


def test_full_event_rejects_new_registrations(db_session: Session) -> None:
    alice = make_user(db_session, email="alice@example.com")
    bob = make_user(db_session, email="bob@example.com")
    event = make_event(db_session, make_venue(db_session), capacity=1)
    db_session.commit()
    register_user_for_event(db_session, alice, event.id)

    with pytest.raises(ConflictError, match=r"full capacity \(1/1\)"):
        register_user_for_event(db_session, bob, event.id)


def test_cancelling_frees_the_seat_for_someone_else(db_session: Session) -> None:
    alice = make_user(db_session, email="alice@example.com")
    bob = make_user(db_session, email="bob@example.com")
    event = make_event(db_session, make_venue(db_session), capacity=1)
    db_session.commit()
    register_user_for_event(db_session, alice, event.id)

    cancelled = cancel_registration(db_session, alice, event.id)
    bobs = register_user_for_event(db_session, bob, event.id)

    assert cancelled.status == RegistrationStatus.CANCELLED.value
    assert cancelled.cancelled_at is not None
    assert bobs.status == RegistrationStatus.CONFIRMED.value
    assert get_event(db_session, event.id).available_seats == 0


def test_user_can_register_again_after_cancelling(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()
    first = register_user_for_event(db_session, user, event.id)
    cancel_registration(db_session, user, event.id)

    second = register_user_for_event(db_session, user, event.id)

    assert second.id != first.id
    assert [r.status for r in list_user_registrations(db_session, user.id)] == [
        "confirmed",
        "cancelled",
    ]


@pytest.mark.parametrize("status", [EventStatus.CANCELLED.value, EventStatus.COMPLETED.value])
def test_only_scheduled_events_accept_registrations(db_session: Session, status: str) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session), status=status)
    db_session.commit()

    with pytest.raises(ConflictError, match=f"status is '{status}'"):
        register_user_for_event(db_session, user, event.id)


def test_register_rejects_an_unknown_event_or_ticket_type(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()

    with pytest.raises(NotFoundError, match="Event 99 not found"):
        register_user_for_event(db_session, user, 99)
    with pytest.raises(InvalidInputError, match="has no ticket types"):
        register_user_for_event(db_session, user, event.id, ticket_type="platinum")


def test_cancel_needs_an_active_registration(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()

    with pytest.raises(NotFoundError, match="no active registration for event"):
        cancel_registration(db_session, user, event.id)
    with pytest.raises(NotFoundError, match="Event 99 not found"):
        cancel_registration(db_session, user, 99)


def test_cancel_by_id_works_once(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()
    registration = register_user_for_event(db_session, user, event.id)

    cancelled = cancel_registration_by_id(db_session, registration.id)

    assert cancelled.status == RegistrationStatus.CANCELLED.value
    with pytest.raises(ConflictError, match="already cancelled"):
        cancel_registration_by_id(db_session, registration.id)
    with pytest.raises(NotFoundError, match="Registration 99 not found"):
        cancel_registration_by_id(db_session, 99)


def test_event_participant_list_hides_cancelled_unless_asked(db_session: Session) -> None:
    alice = make_user(db_session, name="Alice", email="alice@example.com")
    bob = make_user(db_session, name="Bob", email="bob@example.com")
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()
    register_user_for_event(db_session, alice, event.id)
    register_user_for_event(db_session, bob, event.id)
    cancel_registration(db_session, alice, event.id)

    confirmed = list_event_registrations(db_session, event.id)
    everyone = list_event_registrations(db_session, event.id, include_cancelled=True)

    assert [r.participant_name for r in confirmed] == ["Bob"]
    assert [r.participant_name for r in everyone] == ["Alice", "Bob"]
    with pytest.raises(NotFoundError):
        list_event_registrations(db_session, 99)


def test_my_registrations_only_shows_my_own(db_session: Session) -> None:
    alice = make_user(db_session, email="alice@example.com")
    bob = make_user(db_session, email="bob@example.com")
    venue = make_venue(db_session)
    workshop = make_event(db_session, venue, title="Workshop")
    db_session.commit()
    register_user_for_event(db_session, alice, workshop.id)
    register_user_for_event(db_session, bob, workshop.id)

    mine = list_user_registrations(db_session, alice.id)

    assert [(r.event_title, r.venue_name, r.status) for r in mine] == [
        ("Workshop", "Innovation Hub", "confirmed")
    ]
    assert list_user_registrations(db_session, 999) == []
