"""Tests for the database seed script."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from itertools import combinations
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import security
from core.security import verify_password
from database.seed import (
    SEED_EVENTS,
    SEED_IMAGE_BASE_URL,
    SEED_TICKET_TYPES,
    SeedSummary,
    seed_admin,
    seed_database,
)
from models import Event, User, UserRole, Venue
from tests.factories import make_event, make_venue

SEED_TIME = datetime(2027, 1, 10, 14, 37, tzinfo=timezone.utc)
FRONTEND_PUBLIC = Path(__file__).resolve().parents[2] / "frontend" / "public"

# The frontend's map of India knows these city names.
SEED_CITIES = {
    "Ahmedabad",
    "Bengaluru",
    "Chennai",
    "Coimbatore",
    "Delhi",
    "Hyderabad",
    "Kochi",
    "Kolkata",
    "Mumbai",
    "Mysuru",
    "Pune",
    "Thiruvananthapuram",
}
SEED_CATEGORIES = {"hackathon", "ai-ml", "ideathon", "competition", "workshop", "conference"}


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use a low bcrypt cost so the tests run fast."""
    monkeypatch.setattr(security, "BCRYPT_ROUNDS", 4)


def test_seed_adds_venues_and_events(db_session: Session) -> None:
    summary = seed_database(db_session, now=SEED_TIME)

    assert summary == SeedSummary(venues_created=15, events_created=18, admin_created=False)
    assert db_session.scalars(select(Venue.name).order_by(Venue.id)).all()[:3] == [
        "Chennai Trade Centre",
        "IIT Madras Research Park Auditorium",
        "CODISSIA Trade Fair Complex",
    ]
    assert db_session.scalars(select(User)).all() == []


def test_seeded_venue_locations_end_with_city_and_state(db_session: Session) -> None:
    seed_database(db_session, now=SEED_TIME)

    venues = db_session.scalars(select(Venue)).all()

    cities = set()
    for venue in venues:
        parts = venue.location.split(", ")
        assert len(parts) >= 3, f"{venue.name} needs 'area, City, State'"
        cities.add(parts[-2])
        assert venue.is_active is True
        assert venue.amenities
    assert cities == SEED_CITIES
    chennai = db_session.scalars(select(Venue).where(Venue.name == "Chennai Trade Centre")).one()
    assert chennai.location == "Mount Poonamallee Rd, Nandambakkam, Chennai, Tamil Nadu"
    assert chennai.capacity == 1500


def test_seed_is_safe_to_run_twice(db_session: Session) -> None:
    seed_database(db_session, admin_email="admin@example.com", admin_password="Adm1n!pass")

    second = seed_database(db_session, admin_email="admin@example.com", admin_password="Adm1n!pass")

    assert second == SeedSummary(venues_created=0, events_created=0, admin_created=False)
    assert len(db_session.scalars(select(Venue)).all()) == 15
    assert len(db_session.scalars(select(Event)).all()) == 18
    assert len(db_session.scalars(select(User)).all()) == 1


def test_seeded_events_are_upcoming_and_fit_their_venue(db_session: Session) -> None:
    seed_database(db_session, now=SEED_TIME)

    events = db_session.scalars(select(Event).order_by(Event.start_time)).all()

    assert [event.title for event in events[:3]] == [
        "GenAI Build Night",
        "Protothon — National Prototyping Challenge",
        "Operation Blackout — Cybersecurity Sprint",
    ]
    assert events[0].start_time == datetime(2027, 1, 13, 11, 0, tzinfo=timezone.utc)
    assert events[0].end_time == datetime(2027, 1, 13, 16, 0, tzinfo=timezone.utc)
    # A hackathon runs overnight: it ends the day after it starts.
    assert events[1].start_time == datetime(2027, 1, 15, 4, 0, tzinfo=timezone.utc)
    assert events[1].end_time == datetime(2027, 1, 16, 12, 0, tzinfo=timezone.utc)
    for event in events:
        assert SEED_TIME < event.start_time < event.end_time
        assert event.end_time < SEED_TIME + timedelta(weeks=6, days=1)
        assert event.status == "scheduled"
        assert event.capacity <= event.venue.capacity


def test_no_two_seeded_events_overlap_at_the_same_venue(db_session: Session) -> None:
    seed_database(db_session, now=SEED_TIME)

    events = db_session.scalars(select(Event)).all()

    for first, second in combinations(events, 2):
        if first.venue_id == second.venue_id:
            overlap = first.start_time < second.end_time and second.start_time < first.end_time
            assert not overlap, f"'{first.title}' and '{second.title}' share a venue and a time"


def test_seeded_events_cover_the_categories_the_site_shows(db_session: Session) -> None:
    seed_database(db_session, now=SEED_TIME)

    events = db_session.scalars(select(Event)).all()

    assert {event.category for event in events} == SEED_CATEGORIES
    in_bengaluru = [event.category for event in events if "Bengaluru" in event.venue_location]
    assert in_bengaluru.count("hackathon") >= 2
    assert in_bengaluru.count("ai-ml") >= 1


def test_seeded_events_mention_no_prices() -> None:
    money_words = {"price", "prices", "cost", "fee", "fees", "ticket", "tickets", "paid", "buy"}

    for event in SEED_EVENTS:
        text = f"{event['title']} {event['description']}".lower()
        assert not money_words & set(re.findall(r"[a-z]+", text)), event["title"]
        assert "₹" not in text


def test_some_seeded_events_have_ticket_types_and_the_rest_are_free(db_session: Session) -> None:
    seed_database(db_session, now=SEED_TIME)

    events = db_session.scalars(select(Event)).all()
    with_tickets = {event.title: event for event in events if event.ticket_types}

    assert set(with_tickets) == set(SEED_TICKET_TYPES)
    assert len(events) - len(with_tickets) >= 10
    for event in with_tickets.values():
        for ticket in event.ticket_types:
            assert ticket.price >= 0
            assert ticket.seats is None or ticket.seats <= event.capacity
    summit = [(t.name, t.price) for t in with_tickets["AI Builders Summit"].ticket_types]
    assert summit == [("Student", 499), ("Delegate", 1499), ("VIP", 4999)]


def test_seeded_events_have_a_picture_in_the_r2_bucket(db_session: Session) -> None:
    seed_database(db_session, now=SEED_TIME)

    events = db_session.scalars(select(Event)).all()

    assert len({event.image_url for event in events}) == len(events) == 18
    for event in events:
        assert event.image_url is not None
        assert event.image_url.startswith(f"{SEED_IMAGE_BASE_URL}/")
        assert event.image_url.endswith(".webp")
        # The bucket holds copies of the files in frontend/public/images/events. The
        # frontend folder is not there when only backend/ is checked out or built.
        picture = FRONTEND_PUBLIC / "images" / "events" / event.image_url.rsplit("/", 1)[-1]
        if FRONTEND_PUBLIC.is_dir():
            assert picture.is_file(), f"{picture.name} is missing from frontend/public/images/events"


def test_only_missing_venues_are_added(db_session: Session) -> None:
    make_venue(db_session, name="Chennai Trade Centre", capacity=9999)

    summary = seed_database(db_session, now=SEED_TIME)

    assert summary.venues_created == 14
    centre = db_session.scalars(select(Venue).where(Venue.name == "Chennai Trade Centre")).one()
    assert centre.capacity == 9999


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
