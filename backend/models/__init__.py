"""AI Event Management Agent - SQLAlchemy ORM models.

Import models from this package so every table is registered on ``Base.metadata``:
    from models import Event, Registration, User, Venue
"""

from models.agent import AgentRun, AgentRunStatus, AgentSession, ToolCall
from models.audit import AuditLog
from models.event import Event, EventStatus
from models.knowledge import KnowledgeChunk, KnowledgeDocument
from models.registration import DEFAULT_TICKET_TYPE, Registration, RegistrationStatus
from models.ticket_type import EventTicketType
from models.user import User, UserRole
from models.venue import Venue

__all__ = [
    "AgentRun",
    "AgentRunStatus",
    "AgentSession",
    "AuditLog",
    "DEFAULT_TICKET_TYPE",
    "Event",
    "EventStatus",
    "EventTicketType",
    "KnowledgeChunk",
    "KnowledgeDocument",
    "Registration",
    "RegistrationStatus",
    "ToolCall",
    "User",
    "UserRole",
    "Venue",
]
