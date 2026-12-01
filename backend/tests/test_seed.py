"""Tests for the database seed script."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import security
from core.security import verify_password
from database.seed import SeedSummary, seed_admin, seed_database
from models import Event, User, UserRole, Venue
from tests.factories import make_event, make_venue

SEED_TIME = datetime(2027, 1, 10, 14, 37, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use a low bcrypt cost so the tests run fast."""
    monkeypatch.setattr(security, "BCRYPT_ROUNDS", 4)


def test_seed_adds_venues_and_events(db_session: Session) -> None:
    summary = seed_database(db_session, now=SEED_TIME)

    assert summary == SeedSummary(venues_created=4, events_created=3, admin_created=False)
    assert db_session.scalars(select(Venue.name).order_by(Venue.id)).all() == [
        "Grand Ballroom",
        "Innovation Hub",
        "Executive Boardroom",
        "Rooftop Pavilion",
    ]
    assert db_session.scalars(select(User)).all() == []


def test_seed_is_safe_to_run_twice(db_session: Session) -> None:
    seed_database(db_session, admin_email="admin@example.com", admin_password="Adm1n!pass")

    second = seed_database(db_session, admin_email="admin@example.com", admin_password="Adm1n!pass")

    assert second == SeedSummary(venues_created=0, events_created=0, admin_created=False)
    assert len(db_session.scalars(select(Venue)).all()) == 4
    assert len(db_session.scalars(select(Event)).all()) == 3
    assert len(db_session.scalars(select(User)).all()) == 1


def test_seeded_events_are_upcoming_and_fit_their_venue(db_session: Session) -> None:
    seed_database(db_session, now=SEED_TIME)

    events = db_session.scalars(select(Event).order_by(Event.start_time)).all()

    assert [event.title for event in events] == [
        "Annual AI Builders Summit",
        "LangGraph Hands-On Workshop",
        "Founders & Tech Networking Mixer",
    ]
    assert events[0].start_time == datetime(2027, 1, 13, 9, 0, tzinfo=timezone.utc)
    assert events[0].end_time == datetime(2027, 1, 13, 17, 0, tzinfo=timezone.utc)
    for event in events:
        assert event.start_time > SEED_TIME
        assert event.status == "scheduled"
        assert event.capacity <= event.venue.capacity


def test_only_missing_venues_are_added(db_session: Session) -> None:
    make_venue(db_session, name="Grand Ballroom", capacity=999)

    summary = seed_database(db_session, now=SEED_TIME)

    assert summary.venues_created == 3
    ballroom = db_session.scalars(select(Venue).where(Venue.name == "Grand Ballroom")).one()
    assert ballroom.capacity == 999


def test_sample_events_are_not_added_when_events_already_exist(db_session: Session) -> None:
    make_event(db_session, make_venue(db_session, name="Community Hall"))

    summary = seed_database(db_session, now=SEED_TIME)

    assert summary.events_created == 0
    assert db_session.scalars(select(Event.title)).all() == ["Python AI Workshop"]


def test_seed_creates_an_admin_who_can_log_in_with_the_password(db_session: Session) -> None:
    summary = seed_database(
        db_session,
        admin_email="  Admin@Example.com ",
        admin_password="Adm1n!pass",
        admin_name="Team Admin",
    )

    admin = db_session.scalars(select(User)).one()
    assert summary.admin_created is True
    assert admin.email == "admin@example.com"
    assert admin.name == "Team Admin"
    assert admin.role == UserRole.ADMIN.value
    assert admin.password_hash != "Adm1n!pass"
    assert verify_password("Adm1n!pass", admin.password_hash) is True


def test_existing_admin_password_is_not_reset(db_session: Session) -> None:
    seed_admin(db_session, "admin@example.com", "Original!1")

    created = seed_admin(db_session, "admin@example.com", "Different!2")

    admin = db_session.scalars(select(User)).one()
    assert created is False
    assert verify_password("Original!1", admin.password_hash) is True


def test_admin_password_must_be_long_enough(db_session: Session) -> None:
    with pytest.raises(ValueError, match="at least 8 characters"):
        seed_admin(db_session, "admin@example.com", "short")


def test_admin_email_without_a_password_is_rejected(db_session: Session) -> None:
    with pytest.raises(ValueError, match="password is required"):
        seed_database(db_session, admin_email="admin@example.com")

    assert db_session.scalars(select(Venue)).all() == []
