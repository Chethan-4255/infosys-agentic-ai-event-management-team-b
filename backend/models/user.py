"""User model: accounts, password hashes, and roles."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from database.base import Base
from database.types import UTCDateTime, utc_now

if TYPE_CHECKING:
    from models.registration import Registration


class UserRole(str, Enum):
    """Roles from the project roadmap. ADMIN manages events and venues; USER participates."""

    ADMIN = "ADMIN"
    USER = "USER"


class User(Base):
    """A person who can log in to the application."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('ADMIN', 'USER')", name="role_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=UserRole.USER.value)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now)

    registrations: Mapped[list[Registration]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @validates("email")
    def normalize_email(self, _key: str, value: str) -> str:
        """Store emails trimmed and in lower case so they are unique regardless of case."""
        return value.strip().lower()

    @property
    def is_admin(self) -> bool:
        """Return True when the user has the ADMIN role."""
        return self.role == UserRole.ADMIN.value

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r} role={self.role}>"
