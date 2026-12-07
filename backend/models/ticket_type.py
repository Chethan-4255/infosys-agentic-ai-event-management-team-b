"""Ticket type model: the kinds of ticket an event offers, each with its own price."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.types import UTCDateTime, utc_now

if TYPE_CHECKING:
    from models.event import Event


class EventTicketType(Base):
    """One ticket type of an event, such as "Standard" for ₹0 or "VIP" for ₹999.

    Prices are whole rupees. The app records registrations only and takes no
    payments, so the price is information for the attendee.
    """

    __tablename__ = "event_ticket_types"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_not_negative"),
        CheckConstraint("seats IS NULL OR seats > 0", name="seats_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(60))
    price: Mapped[int] = mapped_column(default=0)
    # Seats kept for this type. None means it shares the event's seats with the others.
    seats: Mapped[int | None] = mapped_column(default=None)
    description: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    event: Mapped[Event] = relationship(back_populates="ticket_types")

    @property
    def registered(self) -> int:
        """Confirmed registrations with this ticket type."""
        return sum(
            1
            for registration in self.event.registrations
            if registration.status == "confirmed" and registration.ticket_type_id == self.id
        )

    @property
    def seats_left(self) -> int:
        """Tickets of this type that can still be taken, never below zero.

        Limited by the type's own seats, if it has any, and by the event's free seats.
        """
        left = self.event.available_seats
        if self.seats is not None:
            left = min(left, self.seats - self.registered)
        return max(0, left)

    def __repr__(self) -> str:
        return f"<EventTicketType id={self.id} event_id={self.event_id} name={self.name!r}>"
