"""Tests for the event business logic in services/event_service.py."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from models import EventStatus, Registration, RegistrationStatus
from schemas.event import EventCreate, EventRead, EventUpdate
from services.event_service import (
    cancel_event,
    count_confirmed_registrations,
    create_event,
    get_event,
    search_events,
    update_event,
)
from services.exceptions import ConflictError, InvalidInputError, NotFoundError
from tests.factories import make_event, make_registration, make_user, make_venue

TEN_AM = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)


def hours(count: int) -> timedelta:
    return timedelta(hours=count)


def new_event(venue_id: int, **overrides: object) -> EventCreate:
    """Build a valid create request, changing only the given fields."""
    values: dict[str, object] = {
        "title": "Python AI Workshop",
        "venue_id": venue_id,
        "start_time": TEN_AM,
        "end_time": TEN_AM + hours(4),
        "capacity": 40,
    }
    values.update(overrides)
    return EventCreate(**values)


# --- create ---------------------------------------------------------------------------


def test_create_event_saves_it_as_scheduled_with_all_seats_free(db_session: Session) -> None:
    venue = make_venue(db_session)
    admin = make_user(db_session)
    db_session.commit()

    event = create_event(
        db_session,
        new_event(venue.id, title="  Python AI Workshop ", category=" Workshop "),
        created_by=admin.id,
    )

    stored = EventRead.model_validate(get_event(db_session, event.id))
    assert stored.title == "Python AI Workshop"
    assert stored.category == "workshop"
    assert stored.status == EventStatus.SCHEDULED.value
    assert stored.venue_name == "Innovation Hub"
    assert stored.created_by == admin.id
    assert stored.confirmed_registrations == 0
    assert stored.available_seats == 40


def test_create_event_needs_an_existing_active_venue(db_session: Session) -> None:
    closed = make_venue(db_session, name="Closed Hall", is_active=False)
    db_session.commit()

    with pytest.raises(NotFoundError, match="Venue 99 does not exist"):
        create_event(db_session, new_event(99))
    with pytest.raises(InvalidInputError, match="inactive"):
        create_event(db_session, new_event(closed.id))


def test_create_event_cannot_exceed_the_venue_capacity(db_session: Session) -> None:
    venue = make_venue(db_session, capacity=25)
    db_session.commit()

    with pytest.raises(InvalidInputError, match=r"capacity \(50\) exceeds"):
        create_event(db_session, new_event(venue.id, capacity=50))


def test_create_event_rejects_a_double_booking_and_lists_the_conflict(
    db_session: Session,
) -> None:
    venue = make_venue(db_session)
    db_session.commit()
    create_event(db_session, new_event(venue.id, title="Morning Summit"))

    with pytest.raises(ConflictError, match="already booked") as error:
        create_event(
            db_session,
            new_event(venue.id, start_time=TEN_AM + hours(3), end_time=TEN_AM + hours(5)),
        )

    conflicts = error.value.details["conflicts"]
    assert [conflict["title"] for conflict in conflicts] == ["Morning Summit"]


def test_create_event_allows_back_to_back_and_other_venues(db_session: Session) -> None:
    hub = make_venue(db_session, name="Innovation Hub")
    ballroom = make_venue(db_session, name="Grand Ballroom")
    db_session.commit()
    create_event(db_session, new_event(hub.id))

    right_after = create_event(
        db_session, new_event(hub.id, start_time=TEN_AM + hours(4), end_time=TEN_AM + hours(6))
    )
    same_time_elsewhere = create_event(db_session, new_event(ballroom.id))

    assert right_after.id and same_time_elsewhere.id


def test_create_request_rejects_an_end_before_the_start() -> None:
    with pytest.raises(ValidationError, match="end_time must be after start_time"):
        new_event(1, start_time=TEN_AM, end_time=TEN_AM - hours(1))


# --- search and get -------------------------------------------------------------------


def test_search_filters_by_keyword_category_status_and_venue(db_session: Session) -> None:
    hub = make_venue(db_session, name="Innovation Hub")
    ballroom = make_venue(db_session, name="Grand Ballroom")
    make_event(db_session, hub, title="LangGraph Workshop", category="workshop")
    make_event(
        db_session,
        ballroom,
        title="AI Summit",
        description="Talks on LangGraph and RAG",
        category="conference",
    )
    make_event(
        db_session,
        ballroom,
        title="Old Mixer",
        category="networking",
        status=EventStatus.CANCELLED.value,
        start_time=TEN_AM + hours(24),
        end_time=TEN_AM + hours(26),
    )
    db_session.commit()

    def titles(**filters: object) -> list[str]:
        return [event.title for event in search_events(db_session, **filters)]

    assert titles(query="langgraph") == ["LangGraph Workshop", "AI Summit"]
    assert titles(query="langgraph", category="Workshop") == ["LangGraph Workshop"]
    assert titles(status="cancelled") == ["Old Mixer"]
    assert titles(venue_id=hub.id) == ["LangGraph Workshop"]
    assert titles(query="100%") == []
    assert len(titles()) == 3
    assert len(titles(limit=2)) == 2


def test_search_by_location_matches_the_venue_name_or_location(db_session: Session) -> None:
    hitex = make_venue(
        db_session, name="HITEX Exhibition Centre", location="Izzat Nagar, Hyderabad, Telangana"
    )
    nimhans = make_venue(
        db_session, name="NIMHANS Convention Centre", location="Hosur Rd, Bengaluru, Karnataka"
    )
    make_event(db_session, hitex, title="Cloud Native Day", category="conference")
    make_event(db_session, nimhans, title="GenAI Build Night", category="ai-ml")
    make_event(
        db_session,
        nimhans,
        title="Namma Hack",
        category="hackathon",
        start_time=TEN_AM + hours(24),
        end_time=TEN_AM + hours(48),
    )
    db_session.commit()

    def titles(**filters: object) -> list[str]:
        return [event.title for event in search_events(db_session, **filters)]

    assert titles(location="Bengaluru") == ["GenAI Build Night", "Namma Hack"]
    assert titles(location="  bengaluru ") == ["GenAI Build Night", "Namma Hack"]
    assert titles(location="karnataka", category="hackathon") == ["Namma Hack"]
    assert titles(location="hitex") == ["Cloud Native Day"]
    assert titles(location="Hyderabad", query="genai") == []
    assert titles(location="100%") == []
    assert len(titles(location="")) == 3


def test_search_by_period_returns_events_taking_place_inside_it(db_session: Session) -> None:
    venue = make_venue(db_session)
    make_event(db_session, venue, title="Friday", start_time=TEN_AM, end_time=TEN_AM + hours(2))
    make_event(
        db_session,
        venue,
        title="Saturday",
        start_time=TEN_AM + hours(24),
        end_time=TEN_AM + hours(26),
    )
    db_session.commit()
    saturday = datetime(2027, 1, 16, 0, 0, tzinfo=timezone.utc)

    from_saturday = search_events(db_session, from_time=saturday)
    until_friday_night = search_events(db_session, to_time=saturday - timedelta(seconds=1))

    assert [event.title for event in from_saturday] == ["Saturday"]
    assert [event.title for event in until_friday_night] == ["Friday"]


def test_get_event_raises_when_it_does_not_exist(db_session: Session) -> None:
    with pytest.raises(NotFoundError, match="Event 99 not found"):
        get_event(db_session, 99)


# --- update ---------------------------------------------------------------------------


def test_update_changes_only_the_fields_that_are_sent(db_session: Session) -> None:
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()

    updated = update_event(
        db_session, event.id, EventUpdate(title="Cloud & AI Meetup", capacity=50)
    )

    assert updated.title == "Cloud & AI Meetup"
    assert updated.capacity == 50
    assert updated.start_time == TEN_AM
    assert updated.category == "general"


def test_update_can_move_an_event_without_conflicting_with_itself(db_session: Session) -> None:
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()

    moved = update_event(db_session, event.id, EventUpdate(start_time=TEN_AM + hours(1)))

    assert moved.start_time == TEN_AM + hours(1)
    assert moved.end_time == TEN_AM + hours(4)


def test_update_rejects_moving_onto_another_booking(db_session: Session) -> None:
    venue = make_venue(db_session)
    make_event(db_session, venue, title="Morning")
    evening = make_event(
        db_session, venue, title="Evening", start_time=TEN_AM + hours(8), end_time=TEN_AM + hours(10)
    )
    db_session.commit()

    with pytest.raises(ConflictError, match="already booked"):
        update_event(db_session, evening.id, EventUpdate(start_time=TEN_AM + hours(2)))


def test_update_rejects_an_end_before_the_start(db_session: Session) -> None:
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()

    with pytest.raises(InvalidInputError, match="end_time must be after start_time"):
        update_event(db_session, event.id, EventUpdate(end_time=TEN_AM - hours(1)))


def test_update_cannot_shrink_below_registered_or_above_the_venue(db_session: Session) -> None:
    venue = make_venue(db_session, capacity=80)
    event = make_event(db_session, venue, capacity=40)
    for number in range(2):
        user = make_user(db_session, email=f"user{number}@example.com")
        make_registration(db_session, user, event)
    db_session.commit()

    with pytest.raises(ConflictError, match="2 participants are already registered"):
        update_event(db_session, event.id, EventUpdate(capacity=1))
    with pytest.raises(InvalidInputError, match="exceeds venue"):
        update_event(db_session, event.id, EventUpdate(capacity=81))
    assert update_event(db_session, event.id, EventUpdate(capacity=2)).capacity == 2


def test_cancelled_event_cannot_be_updated(db_session: Session) -> None:
    event = make_event(
        db_session, make_venue(db_session), status=EventStatus.CANCELLED.value
    )
    db_session.commit()

    with pytest.raises(ConflictError, match="cancelled and cannot be updated"):
        update_event(db_session, event.id, EventUpdate(title="New title"))


# --- image ----------------------------------------------------------------------------

IMAGE_URL = "https://img.example.com/events/2027/01/0123456789abcdef0123456789abcdef.webp"


def test_create_event_saves_the_image_url(db_session: Session) -> None:
    venue = make_venue(db_session)

    with_image = create_event(db_session, new_event(venue.id, image_url=IMAGE_URL))
    without = create_event(
        db_session, new_event(venue.id, start_time=TEN_AM + hours(24), end_time=TEN_AM + hours(26))
    )

    assert with_image.image_url == IMAGE_URL
    assert EventRead.model_validate(with_image).image_url == IMAGE_URL
    assert without.image_url is None


def test_update_keeps_the_image_unless_it_is_sent(db_session: Session) -> None:
    event = make_event(db_session, make_venue(db_session), image_url=IMAGE_URL)
    db_session.commit()

    renamed = update_event(db_session, event.id, EventUpdate(title="Renamed"))
    assert renamed.image_url == IMAGE_URL

    cleared = update_event(db_session, event.id, EventUpdate(image_url=None))
    assert cleared.image_url is None
    assert cleared.title == "Renamed"


# --- cancel ---------------------------------------------------------------------------


def test_cancel_event_also_cancels_its_confirmed_registrations(db_session: Session) -> None:
    event = make_event(db_session, make_venue(db_session))
    alice = make_user(db_session, email="alice@example.com")
    bob = make_user(db_session, email="bob@example.com")
    make_registration(db_session, alice, event)
    already = make_registration(
        db_session, bob, event, status=RegistrationStatus.CANCELLED.value
    )
    db_session.commit()

    result = cancel_event(db_session, event.id, reason="Speaker rescheduled")

    assert result.status == EventStatus.CANCELLED.value
    assert result.reason == "Speaker rescheduled"
    assert result.cancelled_registrations_count == 1
    assert count_confirmed_registrations(db_session, event.id) == 0
    assert get_event(db_session, event.id).available_seats == 40
    assert db_session.get(Registration, already.id).cancelled_at is None


def test_cancel_event_uses_a_default_reason_and_frees_the_venue(db_session: Session) -> None:
    venue = make_venue(db_session)
    event = make_event(db_session, venue)
    db_session.commit()

    result = cancel_event(db_session, event.id)
    replacement = create_event(db_session, new_event(venue.id, title="Replacement"))

    assert result.reason == "Cancelled by organizer"
    assert replacement.id != event.id


def test_cancel_event_twice_or_unknown_event_is_an_error(db_session: Session) -> None:
    event = make_event(db_session, make_venue(db_session))
    db_session.commit()
    cancel_event(db_session, event.id)

    with pytest.raises(ConflictError, match="already cancelled"):
        cancel_event(db_session, event.id)
    with pytest.raises(NotFoundError):
        cancel_event(db_session, 99)
