"""Tests for the venue business logic in services/venue_service.py."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from database.types import utc_now
from models import EventStatus
from schemas.venue import VenueAvailabilityRead, VenueCreate, VenueRead, VenueUpdate
from services.exceptions import ConflictError, InvalidInputError, NotFoundError
from services.venue_service import (
    check_venue_availability,
    create_venue,
    find_available_venues,
    find_venue_conflicts,
    get_venue,
    list_venues,
    update_venue,
)
from tests.factories import make_event, make_venue

TEN_AM = datetime(2027, 1, 15, 10, 0, tzinfo=timezone.utc)


def hours(count: int) -> timedelta:
    return timedelta(hours=count)


def new_venue(**overrides: object) -> VenueCreate:
    """Build a valid create request, changing only the given fields."""
    values: dict[str, object] = {
        "name": "Innovation Hub",
        "location": "Building B, Level 3",
        "capacity": 80,
    }
    values.update(overrides)
    return VenueCreate(**values)


# --- create ---------------------------------------------------------------------------


def test_create_venue_saves_cleaned_values(db_session: Session) -> None:
    venue = create_venue(
        db_session,
        new_venue(
            name="  Innovation Hub ",
            amenities=["whiteboards", " wifi ", "", "whiteboards"],
            hourly_rate=180,
        ),
    )

    stored = get_venue(db_session, venue.id)
    assert stored.name == "Innovation Hub"
    assert stored.amenities == ["whiteboards", "wifi"]
    assert stored.hourly_rate == 180.0
    assert stored.is_active is True
    assert VenueRead.model_validate(stored).capacity == 80


def test_create_venue_rejects_a_name_that_is_taken_in_any_case(db_session: Session) -> None:
    create_venue(db_session, new_venue())

    with pytest.raises(ConflictError, match="already exists"):
        create_venue(db_session, new_venue(name="INNOVATION hub"))


@pytest.mark.parametrize(
    "changes",
    [{"name": "   "}, {"location": ""}, {"capacity": 0}, {"capacity": -3}, {"hourly_rate": -1}],
)
def test_create_request_rejects_invalid_values(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        new_venue(**changes)


# --- list and get ---------------------------------------------------------------------


def test_list_venues_is_sorted_and_hides_inactive_by_default(db_session: Session) -> None:
    make_venue(db_session, name="Rooftop Pavilion")
    make_venue(db_session, name="Grand Ballroom")
    make_venue(db_session, name="Closed Hall", is_active=False)
    db_session.commit()

    assert [v.name for v in list_venues(db_session)] == ["Grand Ballroom", "Rooftop Pavilion"]
    assert [v.name for v in list_venues(db_session, include_inactive=True)] == [
        "Closed Hall",
        "Grand Ballroom",
        "Rooftop Pavilion",
    ]


def test_list_venues_filters_by_place_and_capacity(db_session: Session) -> None:
    make_venue(
        db_session, name="HITEX Exhibition Centre", location="Izzat Nagar, Hyderabad, Telangana",
        capacity=2000,
    )
    make_venue(
        db_session, name="T-Hub Innovation Hall", location="Raidurg, Hyderabad, Telangana",
        capacity=400,
    )
    make_venue(
        db_session, name="Nehru Centre Hall", location="Worli, Mumbai, Maharashtra", capacity=700
    )
    make_venue(
        db_session, name="Old Hyderabad Hall", location="Abids, Hyderabad, Telangana",
        is_active=False,
    )
    db_session.commit()

    def names(**filters: object) -> list[str]:
        return [venue.name for venue in list_venues(db_session, **filters)]

    assert names(location="hyderabad") == ["HITEX Exhibition Centre", "T-Hub Innovation Hall"]
    assert names(location="Hyderabad", min_capacity=500) == ["HITEX Exhibition Centre"]
    assert names(location="nehru") == ["Nehru Centre Hall"]
    assert names(min_capacity=700) == ["HITEX Exhibition Centre", "Nehru Centre Hall"]
    assert names(location="Hyderabad", include_inactive=True) == [
        "HITEX Exhibition Centre",
        "Old Hyderabad Hall",
        "T-Hub Innovation Hall",
    ]
    assert names(location="Jaipur") == []


def test_get_venue_raises_when_it_does_not_exist(db_session: Session) -> None:
    with pytest.raises(NotFoundError, match="Venue 99 does not exist"):
        get_venue(db_session, 99)


# --- update ---------------------------------------------------------------------------


def test_update_changes_only_the_fields_that_are_sent(db_session: Session) -> None:
    venue = make_venue(db_session, hourly_rate=180.0)
    db_session.commit()

    updated = update_venue(db_session, venue.id, VenueUpdate(capacity=120, is_active=False))

    assert updated.capacity == 120
    assert updated.is_active is False
    assert updated.name == "Innovation Hub"
    assert updated.hourly_rate == 180.0


def test_update_rejects_a_name_used_by_another_venue(db_session: Session) -> None:
    make_venue(db_session, name="Grand Ballroom")
    venue = make_venue(db_session, name="Innovation Hub")
    db_session.commit()

    with pytest.raises(ConflictError):
        update_venue(db_session, venue.id, VenueUpdate(name="grand ballroom"))


def test_update_allows_keeping_its_own_name(db_session: Session) -> None:
    venue = make_venue(db_session, name="Innovation Hub")
    db_session.commit()

    updated = update_venue(db_session, venue.id, VenueUpdate(name="Innovation Hub", capacity=90))

    assert updated.capacity == 90


def test_update_cannot_shrink_a_venue_below_an_upcoming_event(db_session: Session) -> None:
    venue = make_venue(db_session, capacity=80)
    tomorrow = utc_now() + timedelta(days=1)
    make_event(db_session, venue, capacity=60, start_time=tomorrow, end_time=tomorrow + hours(2))
    db_session.commit()

    with pytest.raises(ConflictError, match="booked for 60 people"):
        update_venue(db_session, venue.id, VenueUpdate(capacity=50))

    assert update_venue(db_session, venue.id, VenueUpdate(capacity=60)).capacity == 60


def test_update_ignores_past_and_cancelled_events_when_shrinking(db_session: Session) -> None:
    venue = make_venue(db_session, capacity=80)
    last_week = utc_now() - timedelta(days=7)
    tomorrow = utc_now() + timedelta(days=1)
    make_event(db_session, venue, capacity=70, start_time=last_week, end_time=last_week + hours(2))
    make_event(
        db_session,
        venue,
        capacity=75,
        start_time=tomorrow,
        end_time=tomorrow + hours(2),
        status=EventStatus.CANCELLED.value,
    )
    db_session.commit()

    assert update_venue(db_session, venue.id, VenueUpdate(capacity=20)).capacity == 20


def test_update_raises_when_the_venue_does_not_exist(db_session: Session) -> None:
    with pytest.raises(NotFoundError):
        update_venue(db_session, 99, VenueUpdate(capacity=10))


# --- availability ---------------------------------------------------------------------


def test_venue_with_no_bookings_is_available(db_session: Session) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    result = check_venue_availability(db_session, venue.id, TEN_AM, TEN_AM + hours(2))

    assert result.available is True
    assert result.reason is None
    assert result.conflicts == []


def test_overlapping_event_makes_the_venue_unavailable(db_session: Session) -> None:
    venue = make_venue(db_session)
    booked = make_event(db_session, venue, start_time=TEN_AM, end_time=TEN_AM + hours(4))
    db_session.commit()

    result = check_venue_availability(db_session, venue.id, TEN_AM + hours(3), TEN_AM + hours(5))

    assert result.available is False
    assert "already booked" in (result.reason or "")
    assert result.conflicts == [booked]
    as_json = VenueAvailabilityRead.model_validate(result).model_dump(mode="json")
    assert as_json["conflicts"][0]["title"] == "Python AI Workshop"
    assert as_json["venue"]["name"] == "Innovation Hub"


def test_back_to_back_bookings_do_not_conflict(db_session: Session) -> None:
    venue = make_venue(db_session)
    make_event(db_session, venue, start_time=TEN_AM, end_time=TEN_AM + hours(2))
    db_session.commit()

    after = check_venue_availability(db_session, venue.id, TEN_AM + hours(2), TEN_AM + hours(4))
    before = check_venue_availability(db_session, venue.id, TEN_AM - hours(2), TEN_AM)

    assert after.available is True
    assert before.available is True


def test_cancelled_events_do_not_block_a_venue(db_session: Session) -> None:
    venue = make_venue(db_session)
    make_event(
        db_session,
        venue,
        start_time=TEN_AM,
        end_time=TEN_AM + hours(4),
        status=EventStatus.CANCELLED.value,
    )
    db_session.commit()

    assert check_venue_availability(db_session, venue.id, TEN_AM, TEN_AM + hours(1)).available


def test_inactive_or_too_small_venue_is_unavailable_with_a_reason(db_session: Session) -> None:
    closed = make_venue(db_session, name="Closed Hall", is_active=False)
    small = make_venue(db_session, name="Boardroom", capacity=25)
    db_session.commit()

    closed_result = check_venue_availability(db_session, closed.id, TEN_AM, TEN_AM + hours(1))
    small_result = check_venue_availability(
        db_session, small.id, TEN_AM, TEN_AM + hours(1), min_capacity=40
    )

    assert closed_result.available is False
    assert "inactive" in (closed_result.reason or "")
    assert small_result.available is False
    assert "below the required capacity (40)" in (small_result.reason or "")


def test_availability_rejects_a_window_that_ends_before_it_starts(db_session: Session) -> None:
    venue = make_venue(db_session)
    db_session.commit()

    with pytest.raises(InvalidInputError, match="end_time must be after start_time"):
        check_venue_availability(db_session, venue.id, TEN_AM, TEN_AM - hours(1))
    with pytest.raises(InvalidInputError):
        check_venue_availability(db_session, venue.id, TEN_AM, TEN_AM)


def test_availability_raises_when_the_venue_does_not_exist(db_session: Session) -> None:
    with pytest.raises(NotFoundError):
        check_venue_availability(db_session, 99, TEN_AM, TEN_AM + hours(1))


def test_times_without_a_timezone_are_treated_as_utc(db_session: Session) -> None:
    venue = make_venue(db_session)
    make_event(db_session, venue, start_time=TEN_AM, end_time=TEN_AM + hours(2))
    db_session.commit()

    naive_start = datetime(2027, 1, 15, 11, 0)
    result = check_venue_availability(db_session, venue.id, naive_start, naive_start + hours(1))

    assert result.available is False


def test_times_in_another_timezone_are_compared_correctly(db_session: Session) -> None:
    venue = make_venue(db_session)
    make_event(db_session, venue, start_time=TEN_AM, end_time=TEN_AM + hours(2))
    db_session.commit()
    india = timezone(timedelta(hours=5, minutes=30))

    # 16:00 in India is 10:30 UTC, inside the booked 10:00-12:00 UTC window.
    clash = datetime(2027, 1, 15, 16, 0, tzinfo=india)
    # 18:00 in India is 12:30 UTC, after the booking has ended.
    free = datetime(2027, 1, 15, 18, 0, tzinfo=india)

    assert not check_venue_availability(db_session, venue.id, clash, clash + hours(1)).available
    assert check_venue_availability(db_session, venue.id, free, free + hours(1)).available


def test_conflict_search_can_skip_the_event_being_moved(db_session: Session) -> None:
    venue = make_venue(db_session)
    event = make_event(db_session, venue, start_time=TEN_AM, end_time=TEN_AM + hours(2))
    db_session.commit()

    assert find_venue_conflicts(db_session, venue.id, TEN_AM, TEN_AM + hours(1)) == [event]
    assert (
        find_venue_conflicts(
            db_session, venue.id, TEN_AM, TEN_AM + hours(1), exclude_event_id=event.id
        )
        == []
    )


def test_find_available_venues_checks_every_suitable_venue(db_session: Session) -> None:
    boardroom = make_venue(db_session, name="Boardroom", capacity=25)
    hub = make_venue(db_session, name="Innovation Hub", capacity=80)
    ballroom = make_venue(db_session, name="Grand Ballroom", capacity=300)
    make_venue(db_session, name="Closed Hall", capacity=200, is_active=False)
    make_event(db_session, hub, start_time=TEN_AM, end_time=TEN_AM + hours(2))
    db_session.commit()

    results = find_available_venues(db_session, TEN_AM, TEN_AM + hours(1), min_capacity=50)

    assert [(r.venue.name, r.available) for r in results] == [
        ("Innovation Hub", False),
        ("Grand Ballroom", True),
    ]
    assert boardroom.name not in [r.venue.name for r in results]
    assert results[1].venue == ballroom
    assert len(results[0].conflicts) == 1
