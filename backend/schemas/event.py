"""Request and response schemas for events."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from database.types import as_utc

EventStatusName = Literal["scheduled", "cancelled", "completed"]


def _clean_required_text(value: str) -> str:
    """Trim a required text field and reject it if nothing is left."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Value must not be blank.")
    return cleaned


def _clean_image_url(value: str | None) -> str | None:
    """Trim an image address; blank means the event has no image.

    The value is normally the ``url`` returned by POST /api/uploads/images. A path
    on the same site, such as ``/images/workshop.webp``, is accepted as well.
    """
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    is_web_address = cleaned.startswith(("https://", "http://"))
    is_site_path = cleaned.startswith("/") and not cleaned.startswith("//")
    if not (is_web_address or is_site_path) or any(character.isspace() for character in cleaned):
        raise ValueError("image_url must be an http(s) address or a path starting with '/'.")
    return cleaned


MAX_TICKET_TYPES = 10
MAX_TICKET_PRICE = 1_000_000


class TicketTypeInput(BaseModel):
    """One ticket type sent with an event. Send ``id`` to change an existing one."""

    id: int | None = Field(default=None, ge=1, description="Existing ticket type to change.")
    name: str = Field(..., min_length=1, max_length=60, description="For example 'VIP'.")
    price: int = Field(
        default=0, ge=0, le=MAX_TICKET_PRICE, description="Price in whole rupees; 0 is free."
    )
    seats: int | None = Field(
        default=None,
        ge=1,
        description="Seats kept for this type. Leave out to share the event's seats.",
    )
    description: str = Field(default="", max_length=300, description="What the ticket includes.")

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        return " ".join(_clean_required_text(value).split())

    @field_validator("description")
    @classmethod
    def trim_description(cls, value: str) -> str:
        return value.strip()


def _check_ticket_types(ticket_types: list[TicketTypeInput] | None) -> None:
    """Reject a list with too many ticket types or two with the same name."""
    if not ticket_types:
        return
    if len(ticket_types) > MAX_TICKET_TYPES:
        raise ValueError(f"An event can have at most {MAX_TICKET_TYPES} ticket types.")
    names = [ticket.name.lower() for ticket in ticket_types]
    duplicates = sorted({name for name in names if names.count(name) > 1})
    if duplicates:
        raise ValueError(f"Two ticket types share the name '{duplicates[0]}'.")
    ids = [ticket.id for ticket in ticket_types if ticket.id is not None]
    if len(ids) != len(set(ids)):
        raise ValueError("The same ticket type id is sent twice.")


class EventCreate(BaseModel):
    """Body of POST /api/events."""

    title: str = Field(..., min_length=1, max_length=200, description="Event title.")
    venue_id: int = Field(..., ge=1, description="ID of the venue hosting the event.")
    start_time: datetime = Field(..., description="Start, ISO-8601, e.g. 2027-01-15T10:00:00Z.")
    end_time: datetime = Field(..., description="End, ISO-8601. Must be after start_time.")
    capacity: int = Field(..., ge=1, description="Maximum number of participants.")
    description: str = Field(default="", max_length=5000, description="What the event is about.")
    category: str = Field(default="general", max_length=50, description="For example 'workshop'.")
    organizer: str = Field(default="Event Team", max_length=150, description="Who runs the event.")
    image_url: str | None = Field(
        default=None,
        max_length=500,
        description="Cover image address, as returned by POST /api/uploads/images.",
    )
    ticket_types: list[TicketTypeInput] = Field(
        default_factory=list,
        description="Ticket types with their prices. Leave empty for a free event.",
    )

    @field_validator("title", "organizer")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        return _clean_required_text(value)

    @field_validator("image_url")
    @classmethod
    def image_url_is_an_address(cls, value: str | None) -> str | None:
        return _clean_image_url(value)

    @field_validator("description")
    @classmethod
    def trim_description(cls, value: str) -> str:
        return value.strip()

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        return value.strip().lower() or "general"


    @field_validator("start_time", "end_time")
    @classmethod
    def times_are_utc(cls, value: datetime) -> datetime:
        return as_utc(value)

    @model_validator(mode="after")
    def end_must_be_after_start(self) -> "EventCreate":
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time.")
        if any(ticket.id is not None for ticket in self.ticket_types):
            raise ValueError("A new event's ticket types cannot have an id.")
        _check_ticket_types(self.ticket_types)
        return self


class EventUpdate(BaseModel):
    """Body of PUT /api/events/{id}. Only the fields that are sent are changed."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    venue_id: int | None = Field(default=None, ge=1)
    start_time: datetime | None = Field(default=None)
    end_time: datetime | None = Field(default=None)
    capacity: int | None = Field(default=None, ge=1)
    description: str | None = Field(default=None, max_length=5000)
    category: str | None = Field(default=None, max_length=50)
    organizer: str | None = Field(default=None, max_length=150)
    image_url: str | None = Field(
        default=None,
        max_length=500,
        description="New cover image address. Send null or an empty string to remove the image.",
    )
    ticket_types: list[TicketTypeInput] | None = Field(
        default=None,
        description=(
            "The event's full list of ticket types. Items with an id are changed, items "
            "without one are added, and ticket types left out are removed. Leave the field "
            "out to keep the ticket types as they are."
        ),
    )

    @field_validator("title", "organizer")
    @classmethod
    def text_must_not_be_blank(cls, value: str | None) -> str | None:
        return None if value is None else _clean_required_text(value)

    @field_validator("image_url")
    @classmethod
    def image_url_is_an_address(cls, value: str | None) -> str | None:
        return _clean_image_url(value)

    @field_validator("description")
    @classmethod
    def trim_description(cls, value: str | None) -> str | None:
        return None if value is None else value.strip()

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str | None) -> str | None:
        return None if value is None else (value.strip().lower() or "general")

    @field_validator("start_time", "end_time")
    @classmethod
    def times_are_utc(cls, value: datetime | None) -> datetime | None:
        return None if value is None else as_utc(value)

    @model_validator(mode="after")
    def ticket_types_are_valid(self) -> "EventUpdate":
        _check_ticket_types(self.ticket_types)
        return self


class TicketTypeRead(BaseModel):
    """A ticket type as returned with its event."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: int = Field(..., description="Whole rupees; 0 is free.")
    seats: int | None = Field(..., description="Seats kept for this type; null shares the event's.")
    description: str
    registered: int = Field(..., description="Confirmed registrations with this ticket type.")
    seats_left: int = Field(..., description="Tickets of this type that can still be taken.")


class EventRead(BaseModel):
    """An event as returned by the API, with its venue and seat counts."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    venue_id: int
    venue_name: str
    venue_location: str
    start_time: datetime
    end_time: datetime
    capacity: int
    status: str
    category: str
    organizer: str
    image_url: str | None
    created_by: int | None
    confirmed_registrations: int
    available_seats: int
    ticket_types: list[TicketTypeRead]
    created_at: datetime
    updated_at: datetime


class EventList(BaseModel):
    """Response of GET /api/events."""

    count: int
    events: list[EventRead]


class EventCancelled(BaseModel):
    """Response of DELETE /api/events/{id}."""

    model_config = ConfigDict(from_attributes=True)

    event_id: int
    title: str
    status: str
    reason: str
    cancelled_registrations_count: int
    cancelled_at: datetime
