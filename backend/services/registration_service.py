"""Business logic for registrations: register, cancel, and list.

Used by the registration REST endpoints and by the agent's registration tools, so
the rules are written once. Functions raise the errors in ``services.exceptions``.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from database.types import utc_now
from models import (
    DEFAULT_TICKET_TYPE,
    Event,
    EventStatus,
    EventTicketType,
    Registration,
    RegistrationStatus,
    User,
)
from observability.logger import get_logger
from services.event_service import (
    count_confirmed_registrations,
    count_ticket_type_registrations,
    get_event,
)
from services.exceptions import ConflictError, InvalidInputError, NotFoundError

logger = get_logger("services.registrations")



def _ticket_choices(event: Event) -> str:
    """"Standard (free), VIP (₹999)" for an error message."""
    return ", ".join(
        f"{ticket.name} ({'free' if ticket.price == 0 else f'₹{ticket.price:,}'})"
        for ticket in event.ticket_types
    )


def _choose_ticket_type(
    event: Event, ticket_type_id: int | None, ticket_type: str | None
) -> EventTicketType | None:
    """Return the ticket type the person asked for, or None on an event without any.

    An event with one ticket type uses it when none is named.

    Raises:
        InvalidInputError: the ticket type is not one of the event's, or the event has
            several and none was named.
    """
    name = (ticket_type or "").strip()
    if not event.ticket_types:
        if ticket_type_id is not None or (name and name.lower() != DEFAULT_TICKET_TYPE):
            raise InvalidInputError(
                f"Event '{event.title}' has no ticket types; register without choosing one."
            )
        return None
    if ticket_type_id is not None:
        for ticket in event.ticket_types:
            if ticket.id == ticket_type_id:
                return ticket
        raise InvalidInputError(
            f"Unknown ticket type {ticket_type_id} for event '{event.title}'. "
            f"Choose one of: {_ticket_choices(event)}."
        )
    if name:
        for ticket in event.ticket_types:
            if ticket.name.lower() == name.lower():
                return ticket
        raise InvalidInputError(
            f"Unknown ticket type '{name}' for event '{event.title}'. "
            f"Choose one of: {_ticket_choices(event)}."
        )
    if len(event.ticket_types) == 1:
        return event.ticket_types[0]
    raise InvalidInputError(
        f"Event '{event.title}' has several ticket types. Choose one of: {_ticket_choices(event)}."
    )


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
    ticket_type: str | None = None,
    ticket_type_id: int | None = None,
) -> Registration:
    """Register a user for a scheduled event that still has a free seat.

    When the event has ticket types, the person takes one of them, chosen by id or
    by name. The event row is locked until the transaction ends, so two people
    cannot take the last seat, or the last ticket of a type, at the same moment.

    Raises:
        NotFoundError: the event does not exist.
        InvalidInputError: the ticket type is not one of the event's, or none was chosen
            on an event with several.
        ConflictError: the event is not scheduled, is full, the ticket type is sold out,
            or the user is already registered.
    """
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

    ticket = _choose_ticket_type(event, ticket_type_id, ticket_type)

    if count_confirmed_registrations(session, event.id) >= event.capacity:
        raise ConflictError(
            f"Event '{event.title}' is at full capacity ({event.capacity}/{event.capacity})."
        )
    if ticket is not None and ticket.seats is not None:
        held = count_ticket_type_registrations(session, event.id).get(ticket.id, 0)
        if held >= ticket.seats:
            raise ConflictError(
                f"'{ticket.name}' tickets for '{event.title}' are sold out "
                f"({ticket.seats}/{ticket.seats})."
            )

    registration = Registration(
        user_id=user.id,
        event_id=event.id,
        ticket_type=ticket.name if ticket else DEFAULT_TICKET_TYPE,
        ticket_type_id=ticket.id if ticket else None,
        ticket_price=ticket.price if ticket else None,
    )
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
