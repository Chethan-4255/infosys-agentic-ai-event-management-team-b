"""Response schemas for the recorded agent runs shown to an admin."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ToolCallRead(BaseModel):
    """One tool the agent ran while answering a message."""

    model_config = ConfigDict(from_attributes=True)

    sequence: int
    tool_name: str
    tool_input: dict[str, Any]
    success: bool
    error: str | None
    latency_ms: float | None


class AgentRunRead(BaseModel):
    """One chat message handled by the agent, with the tools it called in order."""

    model_config = ConfigDict(from_attributes=True)

    run_id: str
    session_key: str
    user_id: int | None
    user_name: str | None
    user_email: str | None
    user_request: str
    intent: str | None
    final_response: str | None
    status: str
    error: str | None
    latency_ms: float | None
    created_at: datetime
    tool_calls: list[ToolCallRead]
