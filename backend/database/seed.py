"""Seed the database with starter venues, sample events, and an optional admin user.

Run from the backend/ directory after applying migrations:
    uv run python -m database.seed
    uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"

The admin password is read from the SEED_ADMIN_PASSWORD environment variable, or
asked for at the prompt, so it never ends up in the shell history. Seeding is safe
to run more than once: rows that already exist are left as they are.
"""

from __future__ import annotations

import argparse
import getpass
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from core.security import hash_password
from database.session import session_scope
from database.types import utc_now
from models import Event, User, UserRole, Venue
from observability.logger import get_logger

logger = get_logger("database.seed")

MIN_ADMIN_PASSWORD_LENGTH = 8

SEED_VENUES: list[dict[str, Any]] = [
    {
        "name": "Grand Ballroom",
        "location": "Building A, Level 1",
        "capacity": 300,
        "amenities": ["stage", "4k_projector", "sound_system", "catering_kitchen"],
        "hourly_rate": 450.0,
    },
    {
        "name": "Innovation Hub",
        "location": "Building B, Level 3",
        "capacity": 80,
        "amenities": ["whiteboards", "dual_screens", "high_speed_wifi", "video_conferencing"],
        "hourly_rate": 180.0,
    },
    {
        "name": "Executive Boardroom",
        "location": "Building A, Level 5",
        "capacity": 25,
        "amenities": ["conference_phone", "4k_display", "espresso_bar"],
        "hourly_rate": 120.0,
    },
    {
        "name": "Rooftop Pavilion",
        "location": "Building C, Rooftop",
        "capacity": 150,
        "amenities": ["outdoor_lighting", "acoustic_pa", "lounge_seating"],
        "hourly_rate": 320.0,
    },
]

# Sample events are placed a few days after the seed date so they are always upcoming.
SEED_EVENTS: list[dict[str, Any]] = [
    {
        "title": "Annual AI Builders Summit",
        "description": (
            "Full-day conference covering agentic workflows, RAG architectures, "
            "and production AI systems."
        ),
        "venue_name": "Grand Ballroom",
        "days_from_now": 3,
        "start_hour": 9,
        "end_hour": 17,
        "capacity": 250,
        "category": "conference",
        "organizer": "AI Platform Team",
    },
    {
        "title": "LangGraph Hands-On Workshop",
        "description": "Interactive engineering workshop on stateful multi-agent orchestration.",
        "venue_name": "Innovation Hub",
        "days_from_now": 5,
        "start_hour": 13,
        "end_hour": 16,
        "capacity": 60,
        "category": "workshop",
        "organizer": "Developer Relations",
    },
    {
        "title": "Founders & Tech Networking Mixer",
        "description": "Evening networking reception with lightning talks and refreshments.",
        "venue_name": "Rooftop Pavilion",
        "days_from_now": 7,
        "start_hour": 18,
        "end_hour": 21,
        "capacity": 120,
        "category": "networking",
        "organizer": "Community Ops",
    },
]


@dataclass(frozen=True)
class SeedSummary:
    """How many rows one seeding run added."""

    venues_created: int
    events_created: int
    admin_created: bool


def seed_venues(session: Session) -> int:
    """Insert the starter venues that are not in the database yet. Returns how many were added."""
    existing_names = set(session.scalars(select(Venue.name)).all())
    new_venues = [Venue(**data) for data in SEED_VENUES if data["name"] not in existing_names]
    session.add_all(new_venues)
    session.flush()
    return len(new_venues)


def seed_events(session: Session, now: datetime | None = None) -> int:
    """Insert the sample events, but only into an empty events table. Returns how many were added."""
    if session.scalar(select(func.count()).select_from(Event)):
        return 0

    today = (now or utc_now()).replace(minute=0, second=0, microsecond=0)
    venue_ids = dict(session.execute(select(Venue.name, Venue.id)).all())
    created = 0
    for data in SEED_EVENTS:
        venue_id = venue_ids.get(data["venue_name"])
        if venue_id is None:
            logger.warning("Skipping '%s': venue '%s' not found", data["title"], data["venue_name"])
            continue
        day = today + timedelta(days=data["days_from_now"])
        session.add(
            Event(
                title=data["title"],
                description=data["description"],
                venue_id=venue_id,
                start_time=day.replace(hour=data["start_hour"]),
                end_time=day.replace(hour=data["end_hour"]),
                capacity=data["capacity"],
                category=data["category"],
                organizer=data["organizer"],
            )
        )
        created += 1
    session.flush()
    return created


def seed_admin(session: Session, email: str, password: str, name: str = "Admin") -> bool:
    """Create an ADMIN user unless that email is already registered. Returns True if created.

    An existing account is never changed, so re-running the seed cannot reset a password.
    """
    if len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Admin password must be at least {MIN_ADMIN_PASSWORD_LENGTH} characters long."
        )
    normalized_email = email.strip().lower()
    if session.scalar(select(User.id).where(User.email == normalized_email)) is not None:
        return False

    session.add(
        User(
            name=name.strip(),
            email=normalized_email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
        )
    )
    session.flush()
    return True


def seed_database(
    session: Session,
    admin_email: str | None = None,
    admin_password: str | None = None,
    admin_name: str = "Admin",
    now: datetime | None = None,
) -> SeedSummary:
    """Seed venues, sample events, and (when an email is given) an admin user."""
    if admin_email and not admin_password:
        raise ValueError("An admin password is required when an admin email is given.")

    venues_created = seed_venues(session)
    events_created = seed_events(session, now=now)
    admin_created = False
    if admin_email and admin_password:
        admin_created = seed_admin(session, admin_email, admin_password, admin_name)
    return SeedSummary(venues_created, events_created, admin_created)


def main() -> None:
    """Command-line entry point: ``uv run python -m database.seed``."""
    parser = argparse.ArgumentParser(description="Seed the event management database.")
    parser.add_argument("--admin-email", help="Create an ADMIN user with this email.")
    parser.add_argument("--admin-name", default="Admin", help="Display name for the admin user.")
    args = parser.parse_args()

    admin_password: str | None = None
    if args.admin_email:
        admin_password = os.getenv("SEED_ADMIN_PASSWORD") or getpass.getpass("Admin password: ")

    with session_scope() as session:
        summary = seed_database(
            session,
            admin_email=args.admin_email,
            admin_password=admin_password,
            admin_name=args.admin_name,
        )
    logger.info(
        "Seed complete: %d venues, %d events, admin created: %s",
        summary.venues_created,
        summary.events_created,
        summary.admin_created,
    )


if __name__ == "__main__":
    main()
