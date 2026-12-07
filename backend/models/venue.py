"""Venue model: the rooms and halls that host events."""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import JSON, Boolean, CheckConstraint, Float, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base

if TYPE_CHECKING:
    from models.event import Event


class Venue(Base):
    """A bookable space with a fixed maximum capacity."""

    __tablename__ = "venues"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint("hourly_rate >= 0", name="hourly_rate_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    location: Mapped[str] = mapped_column(String(255))
    capacity: Mapped[int] = mapped_column()
    amenities: Mapped[list[str]] = mapped_column(JSON, default=list)
    hourly_rate: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Where the venue is on the map. Looked up from the address when the venue is
    # created or its address changes; empty when the lookup found nothing.
    latitude: Mapped[float | None] = mapped_column(Float, default=None)
    longitude: Mapped[float | None] = mapped_column(Float, default=None)

    events: Mapped[list[Event]] = relationship(back_populates="venue")

    def __repr__(self) -> str:
        return f"<Venue id={self.id} name={self.name!r} capacity={self.capacity}>"
