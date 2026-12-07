"""Tests for recording chat turns (agent_log_service) and for GET /api/agent/runs."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from agent.state import AgentResponse, ToolCallRecord
from database.types import utc_now
from models import AgentRun, AgentSession, ToolCall, User, UserRole
from services.agent_log_service import MAX_STORED_RESULT_CHARS, list_recent_runs, record_run
from tests.factories import auth_headers, make_user


def make_response(*tool_calls: ToolCallRecord, **overrides: Any) -> AgentResponse:
    """Build the agent's answer for one turn."""
    values: dict[str, Any] = {
        "answer": "You are registered.",
        "intent": "registration",
        "actions_taken": [record.name for record in tool_calls],
        "tool_calls": list(tool_calls),
    }
    values.update(overrides)
    return AgentResponse(**values)


def make_tool_call(name: str = "search_events", **overrides: Any) -> ToolCallRecord:
    """Build the record of one successful tool call."""
    values: dict[str, Any] = {
        "id": f"call-{name}",
        "name": name,
        "arguments": {"category": "workshop"},
        "success": True,
        "result": {"count": 0, "events": []},
        "duration_ms": 12.5,
    }
    values.update(overrides)
    return ToolCallRecord(**values)


@pytest.fixture()
def admin(db_session: Session) -> User:
    user = make_user(db_session, email="admin@example.com", role=UserRole.ADMIN.value)
    db_session.commit()
    return user


@pytest.fixture()
def alice(db_session: Session) -> User:
    user = make_user(db_session, name="Alice Smith", email="alice@example.com")
    db_session.commit()
    return user


# --- record_run -----------------------------------------------------------------------


def test_record_run_saves_the_turn_and_its_tool_calls_in_order(
    db_session: Session, alice: User
) -> None:
    response = make_response(
        make_tool_call("search_events"),
        make_tool_call(
            "register_participant",
            arguments={"event_id": 999},
            success=False,
            error="Event 999 not found.",
            result=None,
            duration_ms=3.0,
        ),
    )

    saved = record_run(db_session, "user-1:chat-1", alice.id, "Register me", response, 840.5)

    run = db_session.scalars(select(AgentRun)).one()
    assert run.id == saved.id
    assert run.session_key == "user-1:chat-1"
    assert run.session.user_id == alice.id
    assert run.user_id == alice.id
    assert run.user_request == "Register me"
    assert run.intent == "registration"
    assert run.final_response == "You are registered."
    assert run.status == "success"
    assert run.error is None
    assert run.latency_ms == 840.5

    searched, refused = run.tool_calls
    assert (searched.sequence, searched.tool_name) == (1, "search_events")
    assert searched.tool_input == {"category": "workshop"}
    assert searched.tool_output == {
        "success": True,
        "error": None,
        "data": {"count": 0, "events": []},
    }
    assert searched.latency_ms == 12.5
    assert (refused.sequence, refused.tool_name) == (2, "register_participant")
    assert refused.success is False
    assert refused.error == "Event 999 not found."
    assert refused.tool_output == {"success": False, "error": "Event 999 not found."}


def test_turns_of_one_conversation_share_a_session(db_session: Session, alice: User) -> None:
    record_run(db_session, "user-1:chat-1", alice.id, "Hi", make_response(), 10.0)
    record_run(db_session, "user-1:chat-1", alice.id, "And then?", make_response(), 10.0)
    record_run(db_session, "guest:chat-1", None, "Hi", make_response(), 10.0)

    sessions = db_session.scalars(select(AgentSession).order_by(AgentSession.id)).all()
    assert [(chat.session_key, chat.user_id, len(chat.runs)) for chat in sessions] == [
        ("user-1:chat-1", alice.id, 2),
        ("guest:chat-1", None, 1),
    ]


def test_a_big_tool_result_is_replaced_by_a_note(db_session: Session) -> None:
    big = {"events": [{"title": "x" * 100} for _ in range(100)]}
    small = {"events": [{"title": "x" * 100}]}
    response = make_response(
        make_tool_call(result=big), make_tool_call(id="call-2", result=small)
    )

    record_run(db_session, "guest:chat-1", None, "List everything", response, 10.0)

    stored_big, stored_small = db_session.scalars(select(ToolCall).order_by(ToolCall.sequence))
    assert "data" not in stored_big.tool_output
    assert stored_big.tool_output["success"] is True
    assert f"over the {MAX_STORED_RESULT_CHARS} character limit" in stored_big.tool_output["note"]
    assert stored_small.tool_output["data"] == small


def test_an_error_answer_or_a_crash_is_saved_as_an_error_run(db_session: Session) -> None:
    failed = make_response(answer="Unable to complete your request.", intent="error")

    record_run(db_session, "guest:chat-1", None, "Hi", failed, 5.0)
    record_run(db_session, "guest:chat-1", None, "Hi again", None, 5.0, error="LLM is down")

    first, second = db_session.scalars(select(AgentRun).order_by(AgentRun.id)).all()
    assert (first.status, first.error) == ("error", "Unable to complete your request.")
    assert (second.status, second.error) == ("error", "LLM is down")
    assert second.intent is None
    assert second.final_response is None
    assert second.tool_calls == []


def test_a_session_key_that_is_too_long_is_shortened_but_stays_unique(db_session: Session) -> None:
    long_key = "guest:" + "a" * 128

    record_run(db_session, long_key, None, "Hi", make_response(), 5.0)
    record_run(db_session, long_key, None, "Hi again", make_response(), 5.0)
    record_run(db_session, long_key + "b", None, "Hi", make_response(), 5.0)

    keys = db_session.scalars(select(AgentSession.session_key).order_by(AgentSession.id)).all()
    assert len(keys) == 2
    assert all(len(key) == 128 for key in keys)
    assert keys[0] != keys[1]


def test_list_recent_runs_is_newest_first_and_limited(db_session: Session) -> None:
    now = utc_now()
    for minutes_ago, request in ((30, "oldest"), (20, "middle"), (10, "newest")):
        run = record_run(db_session, "guest:chat-1", None, request, make_response(), 5.0)
        run.created_at = now - timedelta(minutes=minutes_ago)
    db_session.commit()

    assert [run.user_request for run in list_recent_runs(db_session)] == [
        "newest",
        "middle",
        "oldest",
    ]
    assert [run.user_request for run in list_recent_runs(db_session, limit=2)] == [
        "newest",
        "middle",
    ]


# --- GET /api/agent/runs --------------------------------------------------------------


def test_admin_sees_recorded_runs_with_user_and_tool_calls(
    client: TestClient, db_session: Session, admin: User, alice: User
) -> None:
    record_run(db_session, "guest:visitor-1", None, "What is on?", make_response(), 20.0)
    record_run(
        db_session,
        f"user-{alice.id}:chat-1",
        alice.id,
        "Find a workshop",
        make_response(make_tool_call(), answer="There are none.", intent="event_management"),
        120.0,
    )

    response = client.get("/api/agent/runs", headers=auth_headers(admin))

    assert response.status_code == 200
    by_alice, by_guest = response.json()
    assert set(by_alice) == {
        "run_id",
        "session_key",
        "user_id",
        "user_name",
        "user_email",
        "user_request",
        "intent",
        "final_response",
        "status",
        "error",
        "latency_ms",
        "created_at",
        "tool_calls",
    }
    assert by_alice["session_key"] == f"user-{alice.id}:chat-1"
    assert by_alice["user_id"] == alice.id
    assert by_alice["user_name"] == "Alice Smith"
    assert by_alice["user_email"] == "alice@example.com"
    assert by_alice["intent"] == "event_management"
    assert by_alice["final_response"] == "There are none."
    assert by_alice["latency_ms"] == 120.0
    assert by_alice["tool_calls"] == [
        {
            "sequence": 1,
            "tool_name": "search_events",
            "tool_input": {"category": "workshop"},
            "success": True,
            "error": None,
            "latency_ms": 12.5,
        }
    ]
    assert by_guest["session_key"] == "guest:visitor-1"
    assert by_guest["user_id"] is None
    assert by_guest["user_name"] is None
    assert by_guest["user_email"] is None
    assert by_guest["tool_calls"] == []


def test_runs_are_for_admins_only(client: TestClient, alice: User) -> None:
    as_user = client.get("/api/agent/runs", headers=auth_headers(alice))
    logged_out = client.get("/api/agent/runs")

    assert as_user.status_code == 403
    assert logged_out.status_code == 401


def test_runs_limit_is_between_1_and_200(
    client: TestClient, db_session: Session, admin: User
) -> None:
    for number in range(3):
        record_run(db_session, "guest:chat-1", None, f"Message {number}", make_response(), 5.0)
    headers = auth_headers(admin)

    limited = client.get("/api/agent/runs?limit=2", headers=headers)

    assert [run["user_request"] for run in limited.json()] == ["Message 2", "Message 1"]
    assert client.get("/api/agent/runs?limit=200", headers=headers).status_code == 200
    assert client.get("/api/agent/runs?limit=0", headers=headers).status_code == 422
    assert client.get("/api/agent/runs?limit=201", headers=headers).status_code == 422
