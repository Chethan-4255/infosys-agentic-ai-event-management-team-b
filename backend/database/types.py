"""Custom column types and time helpers used by the ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """Return the current UTC time as text, for example ``2027-01-15T10:00:00Z``."""
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def as_utc(value: datetime) -> datetime:
    """Convert a datetime to UTC. A datetime without a timezone is treated as UTC already."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class UTCDateTime(TypeDecorator[datetime]):
    """Datetime column that always stores and returns timezone-aware UTC values.

    PostgreSQL keeps the timezone but SQLite drops it, so without this type the
    same query could return aware datetimes on one database and naive ones on
    the other. A naive datetime passed in is treated as already being in UTC.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        """Convert a value to UTC before it is written to the database."""
        return None if value is None else as_utc(value)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        """Attach UTC to a value read from the database."""
        return None if value is None else as_utc(value)
