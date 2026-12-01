"""Registration model: a user's seat at an event."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.types import UTCDateTime, utc_now

if TYPE_CHECKING:
    from models.event import Event
    from models.user import User


class RegistrationStatus(str, Enum):
    """A registration is cancelled, never deleted, so its history is kept."""

    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class TicketType(str, Enum):
    """Ticket tiers described in the registration policy."""

    STANDARD = "standard"
    VIP = "vip"
    SPEAKER = "speaker"
    STUDENT = "student"


ACTIVE_REGISTRATION = text("status = 'confirmed'")


class Registration(Base):
    """Links one user to one event."""

    __tablename__ = "registrations"
    __table_args__ = (
        CheckConstraint("status IN ('confirmed', 'cancelled')", name="status_valid"),
        CheckConstraint(
            "ticket_type IN ('standard', 'vip', 'speaker', 'student')",
            name="ticket_type_valid",
        ),
        # A user can hold only one confirmed registration per event. Cancelled rows
        # are ignored, so the same user can register again after cancelling.
        Index(
            "uq_registrations_active_user_event",
            "event_id",
            "user_id",
            unique=True,
            postgresql_where=ACTIVE_REGISTRATION,
            sqlite_where=ACTIVE_REGISTRATION,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"))
    ticket_type: Mapped[str] = mapped_column(String(20), default=TicketType.STANDARD.value)
    status: Mapped[str] = mapped_column(String(20), default=RegistrationStatus.CONFIRMED.value)
    registered_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, default=None)

    user: Mapped[User] = relationship(back_populates="registrations")
    event: Mapped[Event] = relationship(back_populates="registrations")

    def __repr__(self) -> str:
        return (
            f"<Registration id={self.id} user_id={self.user_id} "
            f"event_id={self.event_id} status={self.status}>"
        )
