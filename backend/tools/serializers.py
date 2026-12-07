"""Helpers shared by the agent tools: parse the LLM's text inputs and build tool results.

The tools talk to the LLM in plain JSON. These helpers turn its date strings into
datetimes and turn database rows and service errors into JSON-ready dictionaries.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import ValidationError

from database.types import as_utc
from models import Event, Registration, Venue
from schemas.event import EventRead
from schemas.registration import RegistrationRead
from schemas.venue import VenueBooking, VenueRead
from services.exceptions import ServiceError


def parse_iso_datetime(value: str) -> datetime:
    """Parse an ISO-8601 string such as ``2027-01-15T10:00:00Z`` into a UTC datetime.

    Raises:
        ValueError: the text is not a valid ISO-8601 date and time.
    """
    cleaned = value.strip()
    if cleaned.endswith(("Z", "z")):
        cleaned = f"{cleaned[:-1]}+00:00"
    return as_utc(datetime.fromisoformat(cleaned))


def parse_filter_date(value: str, is_end: bool = False) -> datetime:
    """Parse a search boundary that may be a plain date (``2027-01-15``) or a full datetime.

    A plain date means the start of that day, or the end of it when ``is_end`` is True.
    """
    cleaned = value.strip()
    if len(cleaned) == 10 and cleaned[4] == "-" and cleaned[7] == "-":
        cleaned = f"{cleaned}{'T23:59:59Z' if is_end else 'T00:00:00Z'}"
    return parse_iso_datetime(cleaned)


def event_to_dict(event: Event) -> dict[str, Any]:
    """Return an event with its venue name and seat counts as a JSON-ready dictionary."""
    return EventRead.model_validate(event).model_dump(mode="json")


def venue_to_dict(venue: Venue) -> dict[str, Any]:
    """Return a venue as a JSON-ready dictionary."""
    return VenueRead.model_validate(venue).model_dump(mode="json")


def booking_to_dict(event: Event) -> dict[str, Any]:
    """Return the short form of an event used to describe a venue conflict."""
    return VenueBooking.model_validate(event).model_dump(mode="json")


def registration_to_dict(registration: Registration) -> dict[str, Any]:
    """Return a registration with the participant's name and email."""
    cancelled_at = registration.cancelled_at
    return {
        "id": registration.id,
        "event_id": registration.event_id,
        "user_id": registration.user_id,
        "participant_name": registration.participant_name,
        "participant_email": registration.participant_email,
        "ticket_type": registration.ticket_type,
        "ticket_price": registration.ticket_price,
        "status": registration.status,
        "registered_at": _format(registration.registered_at),
        "cancelled_at": _format(cancelled_at) if cancelled_at else None,
    }


def my_registration_to_dict(registration: Registration) -> dict[str, Any]:
    """Return a user's own registration with the event's title, times, and venue name."""
    return RegistrationRead.model_validate(registration).model_dump(mode="json")


def _format(value: datetime) -> str:
    """Format a datetime the way every tool result does: ``2027-01-15T10:00:00Z``."""
    return as_utc(value).strftime("%Y-%m-%dT%H:%M:%SZ")


def error_result(exc: Exception) -> dict[str, Any]:
    """Turn an expected error into the ``{"success": False, ...}`` shape the agent reads.

    Handles business errors from the services, invalid values rejected by a schema,
    and badly formatted dates.
    """
    if isinstance(exc, ServiceError):
        result: dict[str, Any] = {"success": False, "error": exc.message}
        if exc.details:
            result["data"] = exc.details
        return result
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        message = str(first["msg"]).removeprefix("Value error, ")
        return {"success": False, "error": message}
    return {"success": False, "error": f"Invalid date or time format: {exc}"}
