"""Helpers that build valid model rows for tests, so each test sets only what it cares about."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from core.security import create_access_token
from models import Event, Registration, User, Venue

DEFAULT_EVENT_START = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)


def make_user(session: Session, **overrides: Any) -> User:
    """Insert a user. Pass a unique ``email`` when a test needs more than one."""
    values: dict[str, Any] = {
        "name": "Test User",
        "email": "user@example.com",
        "password_hash": "not-a-real-hash",
    }
    values.update(overrides)
    user = User(**values)
    session.add(user)
    session.flush()
    return user


def make_venue(session: Session, **overrides: Any) -> Venue:
    """Insert a venue. Pass a unique ``name`` when a test needs more than one."""
    values: dict[str, Any] = {
        "name": "Innovation Hub",
        "location": "Building B, Level 3",
        "capacity": 80,
    }
    values.update(overrides)
    venue = Venue(**values)
    session.add(venue)
    session.flush()
    return venue


def make_event(session: Session, venue: Venue, **overrides: Any) -> Event:
    """Insert a four-hour scheduled event at the given venue."""
    values: dict[str, Any] = {
        "title": "Python AI Workshop",
        "venue_id": venue.id,
        "start_time": DEFAULT_EVENT_START,
        "end_time": DEFAULT_EVENT_START + timedelta(hours=4),
        "capacity": 40,
    }
    values.update(overrides)
    event = Event(**values)
    session.add(event)
    session.flush()
    return event


def make_registration(session: Session, user: User, event: Event, **overrides: Any) -> Registration:
    """Insert a confirmed registration linking the user to the event."""
    values: dict[str, Any] = {"user_id": user.id, "event_id": event.id}
    values.update(overrides)
    registration = Registration(**values)
    session.add(registration)
    session.flush()
    return registration


def auth_headers(user: User) -> dict[str, str]:
    """Return the Authorization header that logs the test client in as this user."""
    token = create_access_token(user_id=user.id, role=user.role)
    return {"Authorization": f"Bearer {token}"}
