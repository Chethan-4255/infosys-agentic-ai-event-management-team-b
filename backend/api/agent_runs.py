"""Agent run endpoint: what the AI assistant was asked and which tools it called. ADMIN only."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from api.deps import AdminUser, DbSession
from models import AgentRun
from schemas.agent_run import AgentRunRead
from services import agent_log_service

router = APIRouter(prefix="/api/agent", tags=["Agent"])


@router.get("/runs", response_model=list[AgentRunRead])
def list_agent_runs(
    _admin: AdminUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200, description="How many runs to return.")] = 50,
) -> list[AgentRun]:
    """List the most recent chat turns, newest first, each with its tool calls in order."""
    return agent_log_service.list_recent_runs(db, limit)
