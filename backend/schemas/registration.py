"""Request and response schemas for event registrations."""

from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class RegistrationCreate(BaseModel):
    """Optional body of POST /api/events/{id}/register.

    Needed only when the event has more than one ticket type. Send the ticket type's
    id, or its name.
    """

    ticket_type_id: int | None = Field(default=None, ge=1, description="Ticket type to take.")
    ticket_type: str | None = Field(
        default=None, max_length=60, description="Ticket type name, such as 'VIP'."
    )


class RegistrationRead(BaseModel):
    """A user's own registration, with enough event details to show it in a list."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: int
    event_title: str
    event_start_time: datetime
    event_end_time: datetime
    event_status: str
    venue_name: str
    ticket_type: str
    ticket_type_id: int | None
    ticket_price: int | None = Field(..., description="Price in rupees; null on a free event.")
    status: str
    registered_at: datetime
    cancelled_at: datetime | None


class ParticipantRead(BaseModel):
    """One row of an event's participant list, as shown to an admin."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Registration ID.")
    user_id: int
    participant_name: str
    participant_email: str
    ticket_type: str
    ticket_price: int | None
    status: str
    registered_at: datetime
    cancelled_at: datetime | None
