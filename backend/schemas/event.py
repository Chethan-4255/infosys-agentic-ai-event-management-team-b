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

    @field_validator("title", "organizer")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        return _clean_required_text(value)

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

    @field_validator("title", "organizer")
    @classmethod
    def text_must_not_be_blank(cls, value: str | None) -> str | None:
        return None if value is None else _clean_required_text(value)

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
    created_by: int | None
    confirmed_registrations: int
    available_seats: int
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
