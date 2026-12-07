"""Request and response schemas for venues and venue availability."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_AMENITIES = 30


def _clean_text(value: str) -> str:
    """Trim a required text field and reject it if nothing is left."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Value must not be blank.")
    return cleaned


def _clean_amenities(values: list[str]) -> list[str]:
    """Trim amenity names, drop empty ones, and remove duplicates while keeping the order."""
    cleaned: list[str] = []
    for value in values:
        item = value.strip()
        if item and item not in cleaned:
            cleaned.append(item)
    return cleaned


class VenueCreate(BaseModel):
    """Body of POST /api/venues."""

    name: str = Field(..., min_length=1, max_length=150, description="Unique venue name.")
    location: str = Field(..., min_length=1, max_length=255, description="Where the venue is.")
    capacity: int = Field(..., ge=1, description="Maximum number of people the venue holds.")
    amenities: list[str] = Field(
        default_factory=list,
        max_length=MAX_AMENITIES,
        description="Facilities such as 'projector' or 'whiteboards'.",
    )
    hourly_rate: float = Field(default=0.0, ge=0, description="Booking price per hour.")
    is_active: bool = Field(default=True, description="Inactive venues cannot host new events.")
    latitude: float | None = Field(
        default=None, ge=-90, le=90, description="Map position. Looked up from the address when left out."
    )
    longitude: float | None = Field(
        default=None, ge=-180, le=180, description="Map position. Looked up from the address when left out."
    )

    @field_validator("name", "location")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        return _clean_text(value)

    @field_validator("amenities")
    @classmethod
    def amenities_must_be_clean(cls, value: list[str]) -> list[str]:
        return _clean_amenities(value)


class VenueUpdate(BaseModel):
    """Body of PUT /api/venues/{id}. Only the fields that are sent are changed."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    location: str | None = Field(default=None, min_length=1, max_length=255)
    capacity: int | None = Field(default=None, ge=1)
    amenities: list[str] | None = Field(default=None, max_length=MAX_AMENITIES)
    hourly_rate: float | None = Field(default=None, ge=0)
    is_active: bool | None = Field(default=None)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("name", "location")
    @classmethod
    def text_must_not_be_blank(cls, value: str | None) -> str | None:
        return None if value is None else _clean_text(value)

    @field_validator("amenities")
    @classmethod
    def amenities_must_be_clean(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _clean_amenities(value)


class VenueRead(BaseModel):
    """A venue as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str
    capacity: int
    amenities: list[str]
    hourly_rate: float
    is_active: bool
    latitude: float | None = None
    longitude: float | None = None


class VenueBooking(BaseModel):
    """An event that occupies a venue during a requested time window."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    start_time: datetime
    end_time: datetime
    status: str


class VenueAvailabilityRead(BaseModel):
    """Whether one venue is free for a requested time window, and why not if it is taken."""

    model_config = ConfigDict(from_attributes=True)

    venue: VenueRead
    available: bool
    reason: str | None = Field(
        default=None, description="Why the venue is not available. Empty when it is."
    )
    conflicts: list[VenueBooking] = Field(
        default_factory=list, description="Events already booked in the requested window."
    )
