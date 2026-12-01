"""Audit log model: a permanent record of who changed what."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.types import UTCDateTime, utc_now

if TYPE_CHECKING:
    from models.user import User


class AuditLog(Base):
    """One recorded action, for example an admin cancelling an event.

    ``action`` is a short dotted name such as ``event.cancel`` or ``user.role_change``.
    ``entity_type`` and ``entity_id`` point at the row that was changed.
    """

    __tablename__ = "audit_logs"
    __table_args__ = (
        # Speeds up "show the history of this event / user / registration".
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, default=None
    )
    action: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[int | None] = mapped_column(default=None)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, index=True)

    user: Mapped[User | None] = relationship()

    def __repr__(self) -> str:
        return (
            f"<AuditLog id={self.id} action={self.action!r} "
            f"entity={self.entity_type}:{self.entity_id}>"
        )
