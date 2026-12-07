"""Business logic for events: create, search, view, update, and cancel.

Used by the event REST endpoints and by the agent's event tools, so the rules are
written once. Functions raise the errors in ``services.exceptions``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from database.types import as_utc, utc_now
from models import Event, EventStatus, Registration, RegistrationStatus, Venue
from observability.logger import get_logger
from schemas.event import EventCreate, EventUpdate
from schemas.venue import VenueBooking
from services.exceptions import ConflictError, InvalidInputError, NotFoundError
from services.venue_service import find_venue_conflicts, validate_time_window

logger = get_logger("services.events")

DEFAULT_CANCEL_REASON = "Cancelled by organizer"


@dataclass
class CancelledEvent:
    """Result of cancelling an event."""

    event_id: int
    title: str
    status: str
    reason: str
    cancelled_registrations_count: int
    cancelled_at: datetime


def count_confirmed_registrations(session: Session, event_id: int) -> int:
    """Count the confirmed registrations of an event with a fresh database query."""
    return session.scalar(
        select(func.count())
        .select_from(Registration)
        .where(
            Registration.event_id == event_id,
            Registration.status == RegistrationStatus.CONFIRMED.value,
        )
    ) or 0


def _get_bookable_venue(session: Session, venue_id: int, capacity: int) -> Venue:
    """Return the venue if it can host an event of this size.

    The venue row is locked until the transaction ends, so two requests cannot
    book the same venue for overlapping times at the same moment.
    """
    venue = session.scalars(select(Venue).where(Venue.id == venue_id).with_for_update()).first()
    if venue is None:
        raise NotFoundError(f"Venue {venue_id} does not exist.")
    if not venue.is_active:
        raise InvalidInputError(f"Venue '{venue.name}' is inactive.")
    if capacity > venue.capacity:
        raise InvalidInputError(
            f"Requested capacity ({capacity}) exceeds venue '{venue.name}' "
            f"capacity ({venue.capacity})."
        )
    return venue


def _ensure_venue_is_free(
    session: Session,
    venue: Venue,
    start_time: datetime,
    end_time: datetime,
    exclude_event_id: int | None = None,
) -> None:
    """Raise ConflictError listing the bookings that overlap the requested time."""
    conflicts = find_venue_conflicts(session, venue.id, start_time, end_time, exclude_event_id)
    if conflicts:
        raise ConflictError(
            f"Venue '{venue.name}' is already booked during the requested time.",
            details={
                "conflicts": [
                    VenueBooking.model_validate(conflict).model_dump(mode="json")
                    for conflict in conflicts
                ]
            },
        )


def create_event(session: Session, data: EventCreate, created_by: int | None = None) -> Event:
    """Create a scheduled event.

    Raises:
        NotFoundError: the venue does not exist.
        InvalidInputError: the venue is inactive, too small, or the times are invalid.
        ConflictError: the venue is already booked during the requested time.
    """
    start, end = validate_time_window(data.start_time, data.end_time)
    venue = _get_bookable_venue(session, data.venue_id, data.capacity)
    _ensure_venue_is_free(session, venue, start, end)

    event = Event(
        title=data.title,
        description=data.description,
        venue_id=venue.id,
        start_time=start,
        end_time=end,
        capacity=data.capacity,
        category=data.category,
        organizer=data.organizer,
        image_url=data.image_url,
        created_by=created_by,
    )
    session.add(event)
    session.commit()
    logger.info("Created event %s ('%s') at venue %s", event.id, event.title, venue.id)
    return event


def search_events(
    session: Session,
    query: str | None = None,
    category: str | None = None,
    status: str | None = None,
    venue_id: int | None = None,
    from_time: datetime | None = None,
    to_time: datetime | None = None,
    limit: int = 20,
    location: str | None = None,
) -> list[Event]:
    """Return events that match every filter that is given, earliest first.

    ``query`` is matched against the title and description. ``location`` is matched
    against the venue's name and location, so a city name finds the events held there.
    ``from_time`` and ``to_time`` select events that take place at any point inside
    that period.
    """
    statement = (
        select(Event)
        .options(joinedload(Event.venue), selectinload(Event.registrations))
        .order_by(Event.start_time, Event.id)
        .limit(limit)
    )
    if query and query.strip():
        keyword = query.strip().lower()
        statement = statement.where(
            or_(
                func.lower(Event.title).contains(keyword, autoescape=True),
                func.lower(Event.description).contains(keyword, autoescape=True),
            )
        )
    if category and category.strip():
        statement = statement.where(func.lower(Event.category) == category.strip().lower())
    if status:
        statement = statement.where(Event.status == status)
    if venue_id is not None:
        statement = statement.where(Event.venue_id == venue_id)
    if location and location.strip():
        place = location.strip().lower()
        statement = statement.where(
            Event.venue.has(
                or_(
                    func.lower(Venue.name).contains(place, autoescape=True),
                    func.lower(Venue.location).contains(place, autoescape=True),
                )
            )
        )
    if from_time is not None:
        statement = statement.where(Event.end_time >= as_utc(from_time))
    if to_time is not None:
        statement = statement.where(Event.start_time <= as_utc(to_time))
    return list(session.scalars(statement).all())


def get_event(session: Session, event_id: int) -> Event:
    """Return one event.

    Raises:
        NotFoundError: no event has this id.
    """
    event = session.get(Event, event_id)
    if event is None:
        raise NotFoundError(f"Event {event_id} not found.")
    return event


def update_event(session: Session, event_id: int, data: EventUpdate) -> Event:
    """Change the given fields of an event, re-checking every booking rule.

    Raises:
        NotFoundError: the event or the new venue does not exist.
        InvalidInputError: the venue is inactive, too small, or the times are invalid.
        ConflictError: the event is cancelled, the new capacity is below the number of
            people already registered, or the venue is booked at the new time.
    """
    event = get_event(session, event_id)
    if event.status == EventStatus.CANCELLED.value:
        raise ConflictError(f"Event {event_id} is cancelled and cannot be updated.")

    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    if "image_url" in data.model_fields_set:
        # Unlike the other fields, a null image is a real change: it removes the image.
        changes["image_url"] = data.image_url
    new_capacity = changes.get("capacity", event.capacity)
    start, end = validate_time_window(
        changes.get("start_time", event.start_time),
        changes.get("end_time", event.end_time),
    )
    venue = _get_bookable_venue(session, changes.get("venue_id", event.venue_id), new_capacity)

    confirmed = count_confirmed_registrations(session, event.id)
    if new_capacity < confirmed:
        raise ConflictError(
            f"Cannot reduce capacity to {new_capacity}; "
            f"{confirmed} participants are already registered."
        )
    _ensure_venue_is_free(session, venue, start, end, exclude_event_id=event.id)

    for field_name, value in changes.items():
        setattr(event, field_name, value)
    event.start_time = start
    event.end_time = end
    session.commit()
    logger.info("Updated event %s (%s)", event.id, ", ".join(sorted(changes)) or "no changes")
    return event


def cancel_event(session: Session, event_id: int, reason: str | None = None) -> CancelledEvent:
    """Cancel an event and every confirmed registration for it.

    Events are never deleted, so their history stays available.

    Raises:
        NotFoundError: no event has this id.
        ConflictError: the event is already cancelled.
    """
    event = get_event(session, event_id)
    if event.status == EventStatus.CANCELLED.value:
        raise ConflictError(f"Event {event_id} ('{event.title}') is already cancelled.")

    now = utc_now()
    event.status = EventStatus.CANCELLED.value
    result = session.execute(
        update(Registration)
        .where(
            Registration.event_id == event.id,
            Registration.status == RegistrationStatus.CONFIRMED.value,
        )
        .values(status=RegistrationStatus.CANCELLED.value, cancelled_at=now)
    )
    session.commit()
    session.expire(event, ["registrations"])
    logger.info("Cancelled event %s and %d registrations", event.id, result.rowcount)
    return CancelledEvent(
        event_id=event.id,
        title=event.title,
        status=event.status,
        reason=(reason or "").strip() or DEFAULT_CANCEL_REASON,
        cancelled_registrations_count=result.rowcount,
        cancelled_at=now,
    )
