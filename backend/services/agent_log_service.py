"""Records what the agent did on each chat turn, and lists the records for the admin page.

One conversation is an ``AgentSession``, each user message in it an ``AgentRun``,
and each tool the agent called while answering a ``ToolCall``.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from agent.state import AgentResponse, ToolCallRecord
from database.types import utc_now
from models import AgentRun, AgentRunStatus, AgentSession, ToolCall
from observability.logger import get_logger

logger = get_logger("services.agent_log")

# Column sizes in models/agent.py.
MAX_SESSION_KEY_LENGTH = 128
MAX_TOOL_NAME_LENGTH = 100

# A tool result larger than this (as JSON text) is not stored, only a note about it.
MAX_STORED_RESULT_CHARS = 4000


def _fit_session_key(session_key: str) -> str:
    """Return the key, shortened if it is too long for the column.

    A shortened key ends with a hash of the full key, so two long keys stay different.
    """
    if len(session_key) <= MAX_SESSION_KEY_LENGTH:
        return session_key
    digest = hashlib.sha256(session_key.encode("utf-8")).hexdigest()[:32]
    return f"{session_key[: MAX_SESSION_KEY_LENGTH - len(digest) - 1]}:{digest}"


def _get_or_create_session(session: Session, session_key: str, user_id: int | None) -> AgentSession:
    """Return the conversation row for this key, creating it on the first message."""
    find = select(AgentSession).where(AgentSession.session_key == session_key)
    chat = session.scalars(find).first()
    if chat is None:
        try:
            with session.begin_nested():
                chat = AgentSession(session_key=session_key, user_id=user_id)
                session.add(chat)
        except IntegrityError:
            # Another request created the same conversation at the same moment.
            chat = session.scalars(find).one()
    chat.last_active_at = utc_now()
    return chat


def _stored_output(record: ToolCallRecord) -> dict[str, Any]:
    """Return what is kept of a tool result: its outcome, and its data if that is small."""
    output: dict[str, Any] = {"success": record.success, "error": record.error}
    if record.result is None:
        return output
    size = len(json.dumps(record.result, default=str))
    if size <= MAX_STORED_RESULT_CHARS:
        output["data"] = record.result
    else:
        output["note"] = (
            f"Result not stored: {size} characters is over the "
            f"{MAX_STORED_RESULT_CHARS} character limit."
        )
    return output


def _display_data(response: AgentResponse | None) -> dict[str, Any] | None:
    """Return what the chat shows next to an answer, to keep with the run."""
    if response is None:
        return None
    return {
        "sources": response.sources,
        "follow_up_questions": response.follow_up_questions,
        "events": response.events,
    }


def record_run(
    session: Session,
    session_key: str,
    user_id: int | None,
    user_request: str,
    response: AgentResponse | None,
    latency_ms: float | None,
    error: str | None = None,
) -> AgentRun:
    """Save one chat turn: the message, the agent's answer, and every tool it called.

    Args:
        session_key: identifies the conversation, for example ``user-5:chat-1``.
        user_id: the logged-in user, or None for a guest.
        response: what the agent returned, or None when it crashed before answering.
        latency_ms: how long the whole turn took.
        error: the failure message when the agent crashed.
    """
    chat = _get_or_create_session(session, _fit_session_key(session_key), user_id)

    failed = response is None or response.intent == "error"
    run = AgentRun(
        session=chat,
        user_id=user_id,
        user_request=user_request,
        intent=response.intent if response else None,
        final_response=response.answer if response else None,
        response_data=_display_data(response),
        status=(AgentRunStatus.ERROR if failed else AgentRunStatus.SUCCESS).value,
        error=error or (response.answer if response and failed else None),
        latency_ms=latency_ms,
    )
    for position, record in enumerate(response.tool_calls if response else [], start=1):
        run.tool_calls.append(
            ToolCall(
                sequence=position,
                tool_name=record.name[:MAX_TOOL_NAME_LENGTH],
                tool_input=record.arguments,
                tool_output=_stored_output(record),
                success=record.success,
                error=record.error,
                latency_ms=record.duration_ms,
            )
        )
    session.add(run)
    session.commit()
    logger.info("Recorded agent run %s with %d tool calls", run.run_id, len(run.tool_calls))
    return run


def list_recent_runs(session: Session, limit: int = 50) -> list[AgentRun]:
    """Return the most recent agent runs, newest first, with their tool calls in order."""
    statement = (
        select(AgentRun)
        .options(
            joinedload(AgentRun.session),
            joinedload(AgentRun.user),
            selectinload(AgentRun.tool_calls),
        )
        .order_by(AgentRun.created_at.desc(), AgentRun.id.desc())
        .limit(limit)
    )
    return list(session.scalars(statement).all())


def count_runs_since(session: Session, since: datetime, user_id: int | None) -> tuple[int, datetime | None]:
    """Count the chat turns sent since ``since``, by one user or by all guests together.

    Returns the count and the time of the oldest of those turns, which says when
    the first one stops counting. ``user_id=None`` counts guest turns.
    """
    owner = AgentRun.user_id.is_(None) if user_id is None else AgentRun.user_id == user_id
    count, oldest = session.execute(
        select(func.count(AgentRun.id), func.min(AgentRun.created_at)).where(
            owner, AgentRun.created_at >= since
        )
    ).one()
    return int(count or 0), oldest


def recent_turns(session: Session, session_key: str, limit: int = 10) -> list[AgentRun]:
    """Return the last answered turns of one conversation, oldest first.

    Used to give the agent back its memory of a conversation after the server
    restarted, since the agent's own memory lives only in the server process.
    """
    statement = (
        select(AgentRun)
        .options(selectinload(AgentRun.tool_calls))
        .join(AgentRun.session)
        .where(
            AgentSession.session_key == _fit_session_key(session_key),
            AgentRun.status == AgentRunStatus.SUCCESS.value,
            AgentRun.final_response.is_not(None),
        )
        .order_by(AgentRun.id.desc())
        .limit(limit)
    )
    return list(reversed(session.scalars(statement).all()))


def _user_prefix(user_id: int) -> str:
    """Start of the session key of every conversation of one user (see api/chat.py)."""
    return f"user-{user_id}:"


def list_user_sessions(session: Session, user_id: int, limit: int = 30) -> list[dict[str, Any]]:
    """Return one user's conversations, most recently used first, with a title for each.

    The title is the first message of the conversation.
    """
    first_message = (
        select(AgentRun.user_request)
        .where(AgentRun.session_id == AgentSession.id)
        .order_by(AgentRun.id)
        .limit(1)
        .correlate(AgentSession)
        .scalar_subquery()
    )
    message_count = (
        select(func.count(AgentRun.id))
        .where(AgentRun.session_id == AgentSession.id)
        .correlate(AgentSession)
        .scalar_subquery()
    )
    prefix = _user_prefix(user_id)
    rows = session.execute(
        select(AgentSession, first_message, message_count)
        .where(AgentSession.user_id == user_id, AgentSession.session_key.startswith(prefix))
        .order_by(AgentSession.last_active_at.desc(), AgentSession.id.desc())
        .limit(limit)
    ).all()
    return [
        {
            "session_id": chat.session_key[len(prefix):],
            "title": (title or "Conversation").strip()[:120],
            "message_count": int(count or 0),
            "started_at": chat.started_at,
            "last_active_at": chat.last_active_at,
        }
        for chat, title, count in rows
        if count
    ]


def get_user_session(session: Session, user_id: int, session_id: str) -> AgentSession | None:
    """Return one of the user's own conversations with its turns, or None."""
    key = _fit_session_key(f"{_user_prefix(user_id)}{session_id}")
    statement = (
        select(AgentSession)
        .options(selectinload(AgentSession.runs).selectinload(AgentRun.tool_calls))
        .where(AgentSession.session_key == key, AgentSession.user_id == user_id)
    )
    return session.scalars(statement).first()
