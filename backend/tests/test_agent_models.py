"""Tests for the agent observability, audit log, and knowledge base models."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import (
    AgentRun,
    AgentRunStatus,
    AgentSession,
    AuditLog,
    KnowledgeChunk,
    KnowledgeDocument,
    ToolCall,
)
from tests.factories import make_user


def make_agent_run(session: Session, **overrides: Any) -> AgentRun:
    """Insert a chat session with one agent run in it."""
    chat = AgentSession(session_key=f"session-{uuid.uuid4()}")
    session.add(chat)
    session.flush()
    values: dict[str, Any] = {"session_id": chat.id, "user_request": "Find an AI workshop"}
    values.update(overrides)
    run = AgentRun(**values)
    session.add(run)
    session.flush()
    return run


def test_agent_run_gets_a_unique_run_id_and_defaults(db_session: Session) -> None:
    first = make_agent_run(db_session)
    second = make_agent_run(db_session)
    db_session.commit()

    assert uuid.UUID(first.run_id)
    assert first.run_id != second.run_id
    assert first.status == AgentRunStatus.SUCCESS.value
    assert first.intent is None
    assert first.tool_calls == []
    assert first.created_at.tzinfo is not None


def test_run_records_everything_the_roadmap_asks_to_log(db_session: Session) -> None:
    user = make_user(db_session)
    run = make_agent_run(
        db_session,
        user_id=user.id,
        intent="registration",
        final_response="You are registered for the LangGraph workshop.",
        latency_ms=1840.5,
    )
    db_session.add(
        ToolCall(
            run_id=run.id,
            sequence=1,
            tool_name="register_participant",
            tool_input={"event_id": 2},
            tool_output={"success": True, "data": {"registration_id": 7}},
            latency_ms=28.4,
        )
    )
    db_session.commit()
    db_session.expire_all()

    loaded = db_session.scalars(select(AgentRun).where(AgentRun.run_id == run.run_id)).one()
    assert loaded.user is not None and loaded.user.email == "user@example.com"
    assert loaded.user_request == "Find an AI workshop"
    assert loaded.intent == "registration"
    assert loaded.latency_ms == 1840.5
    assert loaded.session.runs == [loaded]

    call = loaded.tool_calls[0]
    assert call.tool_name == "register_participant"
    assert call.tool_input == {"event_id": 2}
    assert call.tool_output == {"success": True, "data": {"registration_id": 7}}
    assert call.success is True


def test_tool_calls_come_back_in_the_order_they_ran(db_session: Session) -> None:
    run = make_agent_run(db_session)
    for sequence, name in [(3, "register_participant"), (1, "search_events"), (2, "check_venue_availability")]:
        db_session.add(ToolCall(run_id=run.id, sequence=sequence, tool_name=name))
    db_session.commit()
    db_session.expire_all()

    loaded = db_session.get(AgentRun, run.id)
    assert loaded is not None
    assert [call.tool_name for call in loaded.tool_calls] == [
        "search_events",
        "check_venue_availability",
        "register_participant",
    ]


def test_failed_run_stores_the_error(db_session: Session) -> None:
    run = make_agent_run(
        db_session,
        status=AgentRunStatus.ERROR.value,
        error="GROQ_API_KEY is not configured.",
    )
    db_session.add(
        ToolCall(
            run_id=run.id,
            tool_name="search_events",
            success=False,
            error="Database error searching events",
        )
    )
    db_session.commit()

    assert run.status == "error"
    assert run.final_response is None
    assert run.tool_calls[0].success is False


def test_run_status_must_be_success_or_error(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        make_agent_run(db_session, status="running")


def test_latency_cannot_be_negative(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        make_agent_run(db_session, latency_ms=-1.0)


def test_session_key_must_be_unique(db_session: Session) -> None:
    db_session.add(AgentSession(session_key="demo-session"))
    db_session.commit()

    db_session.add(AgentSession(session_key="demo-session"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_deleting_a_session_removes_its_runs_and_tool_calls(db_session: Session) -> None:
    run = make_agent_run(db_session)
    db_session.add(ToolCall(run_id=run.id, tool_name="search_events"))
    db_session.commit()

    db_session.delete(run.session)
    db_session.commit()

    assert db_session.scalars(select(AgentRun)).all() == []
    assert db_session.scalars(select(ToolCall)).all() == []


def test_deleting_a_user_keeps_their_runs_and_audit_logs(db_session: Session) -> None:
    user = make_user(db_session)
    run = make_agent_run(db_session, user_id=user.id)
    log = AuditLog(user_id=user.id, action="event.cancel", entity_type="event", entity_id=3)
    db_session.add(log)
    db_session.commit()

    db_session.delete(user)
    db_session.commit()
    db_session.expire_all()

    assert db_session.get(AgentRun, run.id).user_id is None
    assert db_session.get(AuditLog, log.id).user_id is None


def test_audit_log_stores_details_and_finds_history_of_one_row(db_session: Session) -> None:
    admin = make_user(db_session)
    db_session.add_all(
        [
            AuditLog(
                user_id=admin.id,
                action="event.update",
                entity_type="event",
                entity_id=3,
                details={"capacity": {"old": 40, "new": 60}},
            ),
            AuditLog(user_id=admin.id, action="event.cancel", entity_type="event", entity_id=3),
            AuditLog(user_id=admin.id, action="venue.create", entity_type="venue", entity_id=1),
        ]
    )
    db_session.commit()

    history = db_session.scalars(
        select(AuditLog)
        .where(AuditLog.entity_type == "event", AuditLog.entity_id == 3)
        .order_by(AuditLog.id)
    ).all()

    assert [log.action for log in history] == ["event.update", "event.cancel"]
    assert history[0].details == {"capacity": {"old": 40, "new": 60}}
    assert history[1].details == {}


def make_document(session: Session, source: str = "cancellation_policy.pdf") -> KnowledgeDocument:
    """Insert a knowledge document with no chunks."""
    document = KnowledgeDocument(title="Cancellation Policy", source=source, category="policy")
    session.add(document)
    session.flush()
    return document


def test_document_chunks_come_back_in_reading_order(db_session: Session) -> None:
    document = make_document(db_session)
    for index, content in [(1, "Refunds are 50%..."), (0, "Cancel 7 days before...")]:
        db_session.add(KnowledgeChunk(document_id=document.id, chunk_index=index, content=content))
    db_session.commit()
    db_session.expire_all()

    loaded = db_session.get(KnowledgeDocument, document.id)
    assert loaded is not None
    assert [chunk.content for chunk in loaded.chunks] == [
        "Cancel 7 days before...",
        "Refunds are 50%...",
    ]


def test_same_file_cannot_be_ingested_twice(db_session: Session) -> None:
    make_document(db_session)
    db_session.commit()

    with pytest.raises(IntegrityError):
        make_document(db_session)


def test_chunk_position_is_unique_within_a_document(db_session: Session) -> None:
    document = make_document(db_session)
    db_session.add(KnowledgeChunk(document_id=document.id, chunk_index=0, content="first"))
    db_session.commit()

    db_session.add(KnowledgeChunk(document_id=document.id, chunk_index=0, content="duplicate"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_deleting_a_document_removes_its_chunks(db_session: Session) -> None:
    document = make_document(db_session)
    db_session.add(KnowledgeChunk(document_id=document.id, chunk_index=0, content="first"))
    db_session.commit()

    db_session.delete(document)
    db_session.commit()

    assert db_session.scalars(select(KnowledgeChunk)).all() == []
