"""Response schemas for a user's saved conversations with the assistant."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ChatSessionSummary(BaseModel):
    """One conversation in the user's list of chats."""

    session_id: str
    title: str
    message_count: int
    started_at: datetime
    last_active_at: datetime


class ChatTurnToolCall(BaseModel):
    """One tool the assistant ran while answering, as the chat shows it."""

    id: str
    name: str
    arguments: dict[str, Any]
    success: bool
    error: str | None
    result: dict[str, Any] | list[Any] | None
    duration_ms: float | None


class ChatTurn(BaseModel):
    """One message of the user and the assistant's answer to it."""

    run_id: str
    message: str
    answer: str
    failed: bool
    created_at: datetime
    tool_calls: list[ChatTurnToolCall]
    sources: list[str]
    follow_up_questions: list[str]
    events: list[dict[str, Any]]


class ChatSessionDetail(BaseModel):
    """A whole saved conversation, oldest message first."""

    session_id: str
    title: str
    turns: list[ChatTurn]
