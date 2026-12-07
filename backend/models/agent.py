"""Agent observability models: chat sessions, agent runs, and the tool calls inside each run.

One chat conversation is an AgentSession. Every user message in it produces one
AgentRun, and every tool the agent calls while answering produces one ToolCall.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, CheckConstraint, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.base import Base
from database.types import UTCDateTime, utc_now

if TYPE_CHECKING:
    from models.user import User


def new_run_id() -> str:
    """Return a random identifier that is safe to show in logs and the admin page."""
    return str(uuid.uuid4())


class AgentRunStatus(str, Enum):
    """Outcome of one agent run."""

    SUCCESS = "success"
    ERROR = "error"


class AgentSession(Base):
    """One chat conversation, identified by who is chatting and the session id they send."""

    __tablename__ = "agent_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_key: Mapped[str] = mapped_column(String(128), unique=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, default=None
    )
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    last_active_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, onupdate=utc_now
    )

    user: Mapped[User | None] = relationship()
    runs: Mapped[list[AgentRun]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AgentRun.id",
    )

    def __repr__(self) -> str:
        return f"<AgentSession id={self.id} session_key={self.session_key!r}>"


class AgentRun(Base):
    """One user message handled by the agent, from request to final response."""

    __tablename__ = "agent_runs"
    __table_args__ = (
        CheckConstraint("status IN ('success', 'error')", name="status_valid"),
        CheckConstraint("latency_ms IS NULL OR latency_ms >= 0", name="latency_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), unique=True, default=new_run_id)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("agent_sessions.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True, default=None
    )
    user_request: Mapped[str] = mapped_column(Text)
    intent: Mapped[str | None] = mapped_column(String(50), default=None)
    final_response: Mapped[str | None] = mapped_column(Text, default=None)
    # What the chat shows next to the answer: event cards, follow-up suggestions and
    # policy sources. Kept so an old conversation can be opened again as it looked.
    response_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)
    status: Mapped[str] = mapped_column(String(20), default=AgentRunStatus.SUCCESS.value)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    latency_ms: Mapped[float | None] = mapped_column(Float, default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, index=True)

    session: Mapped[AgentSession] = relationship(back_populates="runs")
    user: Mapped[User | None] = relationship()
    tool_calls: Mapped[list[ToolCall]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ToolCall.sequence",
    )

    @property
    def session_key(self) -> str:
        """Key of the chat conversation this run belongs to."""
        return self.session.session_key

    @property
    def user_name(self) -> str | None:
        """Name of the user who sent the message, or None for a guest."""
        return self.user.name if self.user else None

    @property
    def user_email(self) -> str | None:
        """Email of the user who sent the message, or None for a guest."""
        return self.user.email if self.user else None

    def __repr__(self) -> str:
        return f"<AgentRun run_id={self.run_id!r} intent={self.intent!r} status={self.status}>"


class ToolCall(Base):
    """One tool the agent executed during a run, with its input, output, and timing."""

    __tablename__ = "tool_calls"
    __table_args__ = (
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        CheckConstraint("latency_ms IS NULL OR latency_ms >= 0", name="latency_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True
    )
    # Position of this call within the run, starting at 1.
    sequence: Mapped[int] = mapped_column(default=1)
    tool_name: Mapped[str] = mapped_column(String(100))
    tool_input: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    tool_output: Mapped[dict[str, Any] | None] = mapped_column(JSON, default=None)
    success: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    latency_ms: Mapped[float | None] = mapped_column(Float, default=None)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    run: Mapped[AgentRun] = relationship(back_populates="tool_calls")

    def __repr__(self) -> str:
        return f"<ToolCall id={self.id} tool_name={self.tool_name!r} success={self.success}>"
