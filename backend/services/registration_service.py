"""Business logic for registrations: register, cancel, and list.

Used by the registration REST endpoints and by the agent's registration tools, so
the rules are written once. Functions raise the errors in ``services.exceptions``.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from database.types import utc_now
from models import Event, EventStatus, Registration, RegistrationStatus, TicketType, User
from observability.logger import get_logger
from services.event_service import count_confirmed_registrations, get_event
from services.exceptions import ConflictError, InvalidInputError, NotFoundError

logger = get_logger("services.registrations")

TICKET_TYPES = {ticket.value for ticket in TicketType}


def _find_active_registration(session: Session, user_id: int, event_id: int) -> Registration | None:
    """Return the user's confirmed registration for the event, if there is one."""
    return session.scalars(
        select(Registration).where(
            Registration.user_id == user_id,
            Registration.event_id == event_id,
            Registration.status == RegistrationStatus.CONFIRMED.value,
        )
    ).first()


def register_user_for_event(
    session: Session,
    user: User,
    event_id: int,
    ticket_type: str = TicketType.STANDARD.value,
) -> Registration:
    """Register a user for a scheduled event that still has a free seat.

    The event row is locked until the transaction ends, so two people cannot take
    the last seat at the same moment.

    Raises:
        NotFoundError: the event does not exist.
        InvalidInputError: the ticket type is not one of the allowed values.
        ConflictError: the event is not scheduled, is full, or the user is already registered.
    """
    if ticket_type not in TICKET_TYPES:
        raise InvalidInputError(
            f"Unknown ticket type '{ticket_type}'. Choose one of: {', '.join(sorted(TICKET_TYPES))}."
        )

    event = session.scalars(select(Event).where(Event.id == event_id).with_for_update()).first()
    if event is None:
        raise NotFoundError(f"Event {event_id} not found.")
    if event.status != EventStatus.SCHEDULED.value:
        raise ConflictError(
            f"Cannot register for event {event_id} because its status is '{event.status}'."
        )

    existing = _find_active_registration(session, user.id, event.id)
    if existing is not None:
        raise ConflictError(
            f"{user.email} is already registered for event {event_id} "
            f"(registration_id={existing.id})."
        )

    if count_confirmed_registrations(session, event.id) >= event.capacity:
        raise ConflictError(
            f"Event '{event.title}' is at full capacity ({event.capacity}/{event.capacity})."
        )

    registration = Registration(user_id=user.id, event_id=event.id, ticket_type=ticket_type)
    session.add(registration)
    try:
        session.commit()
    except IntegrityError as exc:
        # The same user registered from two requests at the same moment.
        session.rollback()
        raise ConflictError(f"{user.email} is already registered for event {event_id}.") from exc

    session.expire(event, ["registrations"])
    logger.info("Registered user %s for event %s", user.id, event.id)
    return registration


def _mark_cancelled(session: Session, registration: Registration) -> Registration:
    """Set a registration to cancelled and free its seat."""
    registration.status = RegistrationStatus.CANCELLED.value
    registration.cancelled_at = utc_now()
    session.commit()
    session.expire(registration.event, ["registrations"])
    logger.info("Cancelled registration %s", registration.id)
    return registration


def cancel_registration(session: Session, user: User, event_id: int) -> Registration:
    """Cancel the user's confirmed registration for an event.

    Raises:
        NotFoundError: the event does not exist, or the user is not registered for it.
    """
    get_event(session, event_id)
    registration = _find_active_registration(session, user.id, event_id)
    if registration is None:
        raise NotFoundError(f"{user.email} has no active registration for event {event_id}.")
    return _mark_cancelled(session, registration)


def cancel_registration_by_id(
    session: Session, registration_id: int, owner_id: int | None = None
) -> Registration:
    """Cancel a registration by its id.

    Pass ``owner_id`` to allow it only when the registration belongs to that user.
    Someone else's registration is reported as not found, so ids cannot be probed.

    Raises:
        NotFoundError: no registration has this id, or it belongs to another user.
        ConflictError: the registration is already cancelled.
    """
    registration = session.get(Registration, registration_id)
    if registration is not None and owner_id is not None and registration.user_id != owner_id:
        registration = None
    if registration is None:
        raise NotFoundError(f"Registration {registration_id} not found.")
    if registration.status == RegistrationStatus.CANCELLED.value:
        raise ConflictError(f"Registration {registration_id} is already cancelled.")
    return _mark_cancelled(session, registration)


def list_event_registrations(
    session: Session, event_id: int, include_cancelled: bool = False
) -> list[Registration]:
    """Return the registrations of one event in the order people signed up.

    Raises:
        NotFoundError: the event does not exist.
    """
    get_event(session, event_id)
    statement = (
        select(Registration)
        .options(joinedload(Registration.user))
        .where(Registration.event_id == event_id)
        .order_by(Registration.registered_at, Registration.id)
    )
    if not include_cancelled:
        statement = statement.where(Registration.status == RegistrationStatus.CONFIRMED.value)
    return list(session.scalars(statement).all())


def list_user_registrations(session: Session, user_id: int) -> list[Registration]:
    """Return every registration of one user, newest first, including cancelled ones."""
    statement = (
        select(Registration)
        .options(joinedload(Registration.event).joinedload(Event.venue))
        .where(Registration.user_id == user_id)
        .order_by(Registration.registered_at.desc(), Registration.id.desc())
    )
    return list(session.scalars(statement).all())
