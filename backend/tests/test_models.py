"""Tests for the SQLAlchemy models, their constraints, and session helpers."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import Engine, inspect, select
from sqlalchemy import event as sa_event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database.session import create_db_engine, get_db, session_scope
from models import (
    DEFAULT_TICKET_TYPE,
    Event,
    EventStatus,
    Registration,
    RegistrationStatus,
    User,
    UserRole,
    Venue,
)
from tests.factories import make_event, make_registration, make_user, make_venue


def test_all_core_tables_are_created(db_engine: Engine) -> None:
    table_names = set(inspect(db_engine).get_table_names())

    assert {"users", "venues", "events", "registrations"} <= table_names


def test_defaults_are_applied_on_insert(db_session: Session) -> None:
    user = make_user(db_session)
    venue = make_venue(db_session)
    event = make_event(db_session, venue)
    registration = make_registration(db_session, user, event)
    db_session.commit()

    assert user.role == UserRole.USER.value
    assert user.is_active is True
    assert user.is_admin is False
    assert venue.amenities == []
    assert venue.is_active is True
    assert event.status == EventStatus.SCHEDULED.value
    assert event.category == "general"
    assert event.created_by is None
    assert registration.status == RegistrationStatus.CONFIRMED.value
    assert registration.ticket_type == DEFAULT_TICKET_TYPE
    assert registration.ticket_type_id is None
    assert registration.ticket_price is None
    assert registration.cancelled_at is None


def test_relationships_link_users_events_and_venues(db_session: Session) -> None:
    admin = make_user(db_session, email="admin@example.com", role=UserRole.ADMIN.value)
    attendee = make_user(db_session, email="attendee@example.com")
    venue = make_venue(db_session)
    event = make_event(db_session, venue, created_by=admin.id)
    make_registration(db_session, attendee, event)
    db_session.commit()
    db_session.expire_all()

    loaded = db_session.get(Event, event.id)
    assert loaded is not None
    assert loaded.venue.name == "Innovation Hub"
    assert loaded.creator is not None and loaded.creator.is_admin
    assert [r.user.email for r in loaded.registrations] == ["attendee@example.com"]
    assert [e.title for e in venue.events] == ["Python AI Workshop"]


def test_email_is_stored_in_lower_case_and_must_be_unique(db_session: Session) -> None:
    user = make_user(db_session, email="  Alice@Example.COM ")
    db_session.commit()
    assert user.email == "alice@example.com"

    with pytest.raises(IntegrityError):
        make_user(db_session, email="ALICE@example.com")


def test_role_must_be_admin_or_user(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        make_user(db_session, role="organizer")


@pytest.mark.parametrize("capacity", [0, -5])
def test_venue_capacity_must_be_positive(db_session: Session, capacity: int) -> None:
    with pytest.raises(IntegrityError):
        make_venue(db_session, capacity=capacity)


def test_event_must_end_after_it_starts(db_session: Session) -> None:
    venue = make_venue(db_session)
    start = datetime(2027, 1, 15, 14, 0, tzinfo=timezone.utc)

    with pytest.raises(IntegrityError):
        make_event(db_session, venue, start_time=start, end_time=start - timedelta(hours=1))


def test_event_status_must_be_a_known_value(db_session: Session) -> None:
    venue = make_venue(db_session)

    with pytest.raises(IntegrityError):
        make_event(db_session, venue, status="postponed")


def test_event_requires_an_existing_venue(db_session: Session) -> None:
    venue = make_venue(db_session)

    with pytest.raises(IntegrityError):
        make_event(db_session, venue, venue_id=9999)


def test_user_cannot_hold_two_confirmed_registrations_for_one_event(
    db_session: Session,
) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    make_registration(db_session, user, event)
    db_session.commit()

    with pytest.raises(IntegrityError):
        make_registration(db_session, user, event)


def test_user_can_register_again_after_cancelling(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    first = make_registration(db_session, user, event)
    first.status = RegistrationStatus.CANCELLED.value
    first.cancelled_at = datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc)
    db_session.flush()

    second = make_registration(db_session, user, event)
    db_session.commit()

    statuses = db_session.scalars(
        select(Registration.status).where(Registration.event_id == event.id).order_by(Registration.id)
    ).all()
    assert statuses == ["cancelled", "confirmed"]
    assert second.id != first.id


def test_deleting_a_user_removes_their_registrations(db_session: Session) -> None:
    user = make_user(db_session)
    event = make_event(db_session, make_venue(db_session))
    make_registration(db_session, user, event)
    db_session.commit()

    db_session.delete(user)
    db_session.commit()

    assert db_session.scalars(select(Registration)).all() == []
    assert db_session.get(Event, event.id) is not None


def test_datetimes_are_returned_as_utc(db_session: Session) -> None:
    india = timezone(timedelta(hours=5, minutes=30))
    venue = make_venue(db_session)
    event = make_event(
        db_session,
        venue,
        start_time=datetime(2027, 1, 15, 15, 30, tzinfo=india),
        end_time=datetime(2027, 1, 15, 19, 30, tzinfo=india),
    )
    db_session.commit()
    db_session.expire_all()

    loaded = db_session.get(Event, event.id)
    assert loaded is not None
    assert loaded.start_time == datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)
    assert loaded.start_time.utcoffset() == timedelta(0)
    assert loaded.created_at.tzinfo is not None


def test_naive_datetime_is_treated_as_utc(db_session: Session) -> None:
    venue = make_venue(db_session)
    event = make_event(
        db_session,
        venue,
        start_time=datetime(2027, 1, 15, 10, 0),
        end_time=datetime(2027, 1, 15, 12, 0),
    )
    db_session.commit()
    db_session.expire_all()

    loaded = db_session.get(Event, event.id)
    assert loaded is not None
    assert loaded.start_time == datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)


def test_events_can_be_filtered_by_time_window(db_session: Session) -> None:
    venue = make_venue(db_session)
    morning = datetime(2027, 1, 15, 9, 0, tzinfo=timezone.utc)
    make_event(db_session, venue, title="Morning", start_time=morning, end_time=morning + timedelta(hours=2))
    make_event(
        db_session,
        venue,
        title="Evening",
        start_time=morning + timedelta(hours=8),
        end_time=morning + timedelta(hours=10),
    )
    db_session.commit()

    window_start = morning + timedelta(hours=1)
    window_end = morning + timedelta(hours=3)
    overlapping = db_session.scalars(
        select(Event.title).where(Event.start_time < window_end, Event.end_time > window_start)
    ).all()

    assert overlapping == ["Morning"]


def test_postgresql_url_uses_the_psycopg_driver() -> None:
    engine = create_db_engine("postgresql+psycopg://user:secret@localhost:5432/event_management")

    assert engine.dialect.name == "postgresql"
    assert engine.driver == "psycopg"
    engine.dispose()


@pytest.mark.parametrize("scheme", ["postgres://", "postgresql://"])
def test_plain_postgresql_urls_are_given_the_psycopg_driver(scheme: str) -> None:
    engine = create_db_engine(f"{scheme}user:secret@db.example.com:6543/postgres")

    assert engine.driver == "psycopg"
    assert engine.url.host == "db.example.com"
    assert engine.url.port == 6543
    engine.dispose()


def test_postgresql_connections_do_not_use_prepared_statements() -> None:
    """A pooler in transaction mode (Supabase on port 6543) cannot keep them."""
    engine = create_db_engine("postgresql://user:secret@db.example.com:6543/postgres")
    seen: dict[str, object] = {}

    class StopBeforeConnecting(Exception):
        """Raised so the test never opens a real network connection."""

    @sa_event.listens_for(engine, "do_connect")
    def capture(_dialect: object, _record: object, _args: object, options: dict) -> None:
        seen.update(options)
        raise StopBeforeConnecting

    with pytest.raises(StopBeforeConnecting):
        engine.connect()

    assert seen["prepare_threshold"] is None
    assert seen["host"] == "db.example.com"
    engine.dispose()


def test_sqlite_engine_is_not_given_postgresql_options() -> None:
    engine = create_db_engine("sqlite://")

    with engine.connect() as connection:
        assert connection.dialect.name == "sqlite"
    engine.dispose()


def test_session_scope_commits_on_success(
    patched_session_factory: None, db_session: Session
) -> None:
    with session_scope() as session:
        make_venue(session, name="Grand Ballroom", capacity=300)

    assert db_session.scalars(select(Venue.name)).all() == ["Grand Ballroom"]


def test_session_scope_rolls_back_on_error(
    patched_session_factory: None, db_session: Session
) -> None:
    with pytest.raises(RuntimeError):
        with session_scope() as session:
            make_venue(session, name="Grand Ballroom", capacity=300)
            raise RuntimeError("something failed after the insert")

    assert db_session.scalars(select(Venue)).all() == []


def test_get_db_does_not_commit_automatically(
    patched_session_factory: None, db_session: Session
) -> None:
    dependency = get_db()
    session = next(dependency)
    make_user(session)
    dependency.close()

    assert db_session.scalars(select(User)).all() == []
