"""A logged-in user's saved conversations with the assistant, to list them and open one again.

Every chat turn is already recorded for the admin's agent activity page. These
endpoints show a user their own conversations from those records. Guests have no
saved chats: their conversation stays in their browser.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, Query, status

from api.deps import CurrentUser, DbSession
from models import AgentRun, AgentRunStatus
from schemas.chat_session import ChatSessionDetail, ChatSessionSummary, ChatTurn, ChatTurnToolCall
from services import agent_log_service

router = APIRouter(prefix="/api/chat/sessions", tags=["Chat"])


def _turn(run: AgentRun) -> ChatTurn:
    """Rebuild one turn as the chat showed it."""
    shown: dict[str, Any] = run.response_data or {}
    failed = run.status == AgentRunStatus.ERROR.value
    tool_calls = []
    for call in run.tool_calls:
        output = call.tool_output or {}
        data = output.get("data")
        tool_calls.append(
            ChatTurnToolCall(
                id=f"{run.run_id}-{call.sequence}",
                name=call.tool_name,
                arguments=call.tool_input or {},
                success=call.success,
                error=call.error,
                result=data if isinstance(data, (dict, list)) else None,
                duration_ms=call.latency_ms,
            )
        )
    return ChatTurn(
        run_id=run.run_id,
        message=run.user_request,
        answer=run.final_response or ("I could not answer that." if failed else ""),
        failed=failed,
        created_at=run.created_at,
        tool_calls=tool_calls,
        sources=list(shown.get("sources") or []),
        follow_up_questions=list(shown.get("follow_up_questions") or []),
        events=list(shown.get("events") or []),
    )


@router.get("", response_model=list[ChatSessionSummary])
def list_my_chats(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100, description="How many conversations to return.")] = 30,
) -> list[dict[str, Any]]:
    """List the logged-in user's conversations, most recently used first."""
    return agent_log_service.list_user_sessions(db, user.id, limit)


@router.get("/{session_id}", response_model=ChatSessionDetail)
def get_my_chat(
    user: CurrentUser,
    db: DbSession,
    session_id: Annotated[str, Path(max_length=128)],
) -> ChatSessionDetail:
    """Return one of the logged-in user's conversations with every turn, oldest first."""
    chat = agent_log_service.get_user_session(db, user.id, session_id)
    if chat is None or not chat.runs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return ChatSessionDetail(
        session_id=session_id,
        title=chat.runs[0].user_request.strip()[:120],
        turns=[_turn(run) for run in chat.runs],
    )
