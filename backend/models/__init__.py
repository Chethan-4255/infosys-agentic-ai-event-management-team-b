"""AI Event Management Agent - SQLAlchemy ORM models.

Import models from this package so every table is registered on ``Base.metadata``:
    from models import Event, Registration, User, Venue
"""

from models.event import Event, EventStatus
from models.registration import Registration, RegistrationStatus, TicketType
from models.user import User, UserRole
from models.venue import Venue

__all__ = [
    "Event",
    "EventStatus",
    "Registration",
    "RegistrationStatus",
    "TicketType",
    "User",
    "UserRole",
    "Venue",
]
