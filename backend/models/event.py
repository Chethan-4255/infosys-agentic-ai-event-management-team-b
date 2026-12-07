"""Event model: scheduled events held at a venue."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.types import UTCDateTime, utc_now

if TYPE_CHECKING:
    from models.registration import Registration
    from models.ticket_type import EventTicketType
    from models.user import User
    from models.venue import Venue


class EventStatus(str, Enum):
    """Lifecycle of an event. Events are cancelled, never deleted."""

    SCHEDULED = "scheduled"
    CANCELLED = "cancelled"
    COMPLETED = "completed"


class Event(Base):
    """An event with a time window, a venue, and a participant limit."""

    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint("end_time > start_time", name="time_window_valid"),
        CheckConstraint(
            "status IN ('scheduled', 'cancelled', 'completed')",
            name="status_valid",
        ),
        # Speeds up the venue double-booking check, which filters by venue and time.
        Index("ix_events_venue_time", "venue_id", "start_time", "end_time"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    venue_id: Mapped[int] = mapped_column(ForeignKey("venues.id"))
    start_time: Mapped[datetime] = mapped_column(UTCDateTime)
    end_time: Mapped[datetime] = mapped_column(UTCDateTime)
    capacity: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(
        String(20), default=EventStatus.SCHEDULED.value, index=True
    )
    category: Mapped[str] = mapped_column(String(50), default="general")
    organizer: Mapped[str] = mapped_column(String(150), default="Event Team")
    # Address of the event's cover image, as returned by POST /api/uploads/images.
    image_url: Mapped[str | None] = mapped_column(String(500), default=None)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), default=None
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now)

    venue: Mapped[Venue] = relationship(back_populates="events")
    creator: Mapped[User | None] = relationship()
    registrations: Mapped[list[Registration]] = relationship(back_populates="event")
    ticket_types: Mapped[list[EventTicketType]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        order_by="(EventTicketType.price, EventTicketType.id)",
    )

    @property
    def venue_name(self) -> str:
        """Name of the venue hosting the event."""
        return self.venue.name

    @property
    def venue_location(self) -> str:
        """Location of the venue hosting the event."""
        return self.venue.location

    @property
    def confirmed_registrations(self) -> int:
        """Number of participants currently registered (cancelled ones are not counted)."""
        return sum(1 for registration in self.registrations if registration.status == "confirmed")

    @property
    def available_seats(self) -> int:
        """Seats still free, never below zero."""
        return max(0, self.capacity - self.confirmed_registrations)

    def __repr__(self) -> str:
        return f"<Event id={self.id} title={self.title!r} status={self.status}>"
