"""Request and response schemas for event registrations."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TicketTypeName = Literal["standard", "vip", "speaker", "student"]


class RegistrationCreate(BaseModel):
    """Optional body of POST /api/events/{id}/register."""

    ticket_type: TicketTypeName = Field(default="standard", description="Ticket tier.")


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
    status: str
    registered_at: datetime
    cancelled_at: datetime | None
