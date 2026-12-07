"""Business logic for venues: create, list, update, and check availability.

Used by the venue REST endpoints and by the agent's venue tools, so the rules are
written once. Functions raise the errors in ``services.exceptions``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from database.types import as_utc, utc_now
from models import Event, EventStatus, Venue
from observability.logger import get_logger
from schemas.venue import VenueCreate, VenueUpdate
from services import geocoding
from services.exceptions import ConflictError, InvalidInputError, NotFoundError

logger = get_logger("services.venues")


@dataclass
class VenueAvailability:
    """Result of an availability check for one venue."""

    venue: Venue
    available: bool
    reason: str | None = None
    conflicts: list[Event] = field(default_factory=list)


def validate_time_window(start_time: datetime, end_time: datetime) -> tuple[datetime, datetime]:
    """Return the window in UTC, or raise if it does not end after it starts.

    A datetime without a timezone is treated as already being in UTC.
    """
    start = as_utc(start_time)
    end = as_utc(end_time)
    if end <= start:
        raise InvalidInputError("end_time must be after start_time.")
    return start, end



def _ensure_name_is_free(session: Session, name: str, exclude_venue_id: int | None = None) -> None:
    """Raise ConflictError if another venue already uses this name (ignoring case)."""
    query = select(Venue.id).where(func.lower(Venue.name) == name.lower())
    if exclude_venue_id is not None:
        query = query.where(Venue.id != exclude_venue_id)
    if session.scalar(query) is not None:
        raise ConflictError(f"A venue named '{name}' already exists.")


def create_venue(session: Session, data: VenueCreate) -> Venue:
    """Create a venue.

    Raises:
        ConflictError: another venue already has this name.
    """
    _ensure_name_is_free(session, data.name)
    venue = Venue(**data.model_dump())
    if venue.latitude is None or venue.longitude is None:
        found = geocoding.find_coordinates(venue.name, venue.location)
        venue.latitude, venue.longitude = found if found else (None, None)
    session.add(venue)
    session.commit()
    logger.info("Created venue %s ('%s')", venue.id, venue.name)
    return venue


def list_venues(
    session: Session,
    include_inactive: bool = False,
    location: str | None = None,
    min_capacity: int | None = None,
) -> list[Venue]:
    """Return venues ordered by name. Inactive venues are left out unless asked for.

    ``location`` is matched against the venue's name and location, ignoring case, so
    a city name finds the venues in that city. ``min_capacity`` leaves out venues
    that hold fewer people.
    """
    query = select(Venue).order_by(Venue.name)
    if not include_inactive:
        query = query.where(Venue.is_active.is_(True))
    if location and location.strip():
        place = location.strip().lower()
        query = query.where(
            or_(
                func.lower(Venue.name).contains(place, autoescape=True),
                func.lower(Venue.location).contains(place, autoescape=True),
            )
        )
    if min_capacity is not None:
        query = query.where(Venue.capacity >= min_capacity)
    return list(session.scalars(query).all())


def get_venue(session: Session, venue_id: int) -> Venue:
    """Return one venue.

    Raises:
        NotFoundError: no venue has this id.
    """
    venue = session.get(Venue, venue_id)
    if venue is None:
        raise NotFoundError(f"Venue {venue_id} does not exist.")
    return venue


def update_venue(session: Session, venue_id: int, data: VenueUpdate) -> Venue:
    """Change the given fields of a venue.

    Raises:
        NotFoundError: no venue has this id.
        ConflictError: the new name is taken, or the new capacity is smaller than
            an upcoming event that is already booked there.
    """
    venue = get_venue(session, venue_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)

    if "name" in changes:
        _ensure_name_is_free(session, changes["name"], exclude_venue_id=venue.id)

    if "capacity" in changes and changes["capacity"] < venue.capacity:
        largest_upcoming = session.scalar(
            select(func.max(Event.capacity)).where(
                Event.venue_id == venue.id,
                Event.status == EventStatus.SCHEDULED.value,
                Event.end_time > utc_now(),
            )
        )
        if largest_upcoming is not None and changes["capacity"] < largest_upcoming:
            raise ConflictError(
                f"Cannot reduce capacity to {changes['capacity']}: an upcoming event "
                f"at '{venue.name}' is booked for {largest_upcoming} people."
            )

    moved = ("name" in changes and changes["name"] != venue.name) or (
        "location" in changes and changes["location"] != venue.location
    )
    for field_name, value in changes.items():
        setattr(venue, field_name, value)
    # A new name or address means a new map position, unless one was sent with it.
    if moved and not ("latitude" in changes and "longitude" in changes):
        found = geocoding.find_coordinates(venue.name, venue.location)
        venue.latitude, venue.longitude = found if found else (None, None)
    session.commit()
    logger.info("Updated venue %s (%s)", venue.id, ", ".join(sorted(changes)) or "no changes")
    return venue


def find_venue_conflicts(
    session: Session,
    venue_id: int,
    start_time: datetime,
    end_time: datetime,
    exclude_event_id: int | None = None,
) -> list[Event]:
    """Return the events that already occupy a venue during ``[start_time, end_time)``.

    Cancelled events do not block a venue. An event that ends exactly when the
    window starts does not count as a conflict, so back-to-back bookings are allowed.
    ``exclude_event_id`` skips one event, used when that event itself is being moved.
    """
    start, end = validate_time_window(start_time, end_time)
    query = (
        select(Event)
        .where(
            Event.venue_id == venue_id,
            Event.status != EventStatus.CANCELLED.value,
            Event.start_time < end,
            Event.end_time > start,
        )
        .order_by(Event.start_time)
    )
    if exclude_event_id is not None:
        query = query.where(Event.id != exclude_event_id)
    return list(session.scalars(query).all())


def _availability_for(
    session: Session,
    venue: Venue,
    start_time: datetime,
    end_time: datetime,
    min_capacity: int,
) -> VenueAvailability:
    """Work out whether one venue can host ``min_capacity`` people in the window."""
    if not venue.is_active:
        return VenueAvailability(venue, False, f"Venue '{venue.name}' is currently inactive.")
    if venue.capacity < min_capacity:
        return VenueAvailability(
            venue,
            False,
            f"Venue capacity ({venue.capacity}) is below the required capacity ({min_capacity}).",
        )
    conflicts = find_venue_conflicts(session, venue.id, start_time, end_time)
    if conflicts:
        return VenueAvailability(
            venue,
            False,
            f"Venue '{venue.name}' is already booked during the requested time.",
            conflicts,
        )
    return VenueAvailability(venue, True)


def check_venue_availability(
    session: Session,
    venue_id: int,
    start_time: datetime,
    end_time: datetime,
    min_capacity: int = 1,
) -> VenueAvailability:
    """Check whether one venue is free for a time window.

    Raises:
        NotFoundError: no venue has this id.
        InvalidInputError: the window does not end after it starts.
    """
    start, end = validate_time_window(start_time, end_time)
    venue = get_venue(session, venue_id)
    return _availability_for(session, venue, start, end, min_capacity)


def find_available_venues(
    session: Session,
    start_time: datetime,
    end_time: datetime,
    min_capacity: int = 1,
) -> list[VenueAvailability]:
    """Check every active venue that is large enough, smallest venue first.

    The result includes venues that are taken, with ``available=False`` and their
    conflicts, so the caller can explain why a venue is not offered.

    Raises:
        InvalidInputError: the window does not end after it starts.
    """
    start, end = validate_time_window(start_time, end_time)
    venues = session.scalars(
        select(Venue)
        .where(Venue.is_active.is_(True), Venue.capacity >= min_capacity)
        .order_by(Venue.capacity, Venue.name)
    ).all()
    return [_availability_for(session, venue, start, end, min_capacity) for venue in venues]
