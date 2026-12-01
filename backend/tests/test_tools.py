"""Unit and integration tests for database, event/venue/registration tools, RAG, and API."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from agent.state import AgentResponse
from database.db import init_db
from rag.knowledge import initialize_knowledge_base, query_knowledge_base
from tools.event_tools import (
    cancel_event,
    create_event,
    get_event_details,
    search_events,
    update_event,
)
from tools.registration_tools import cancel_registration, register_participant
from tools.venue_tools import check_venue_availability


class DeterministicEmbeddingFunction(EmbeddingFunction[Documents]):
    """Offline deterministic 16-d embedding function for testing ChromaDB retrieval."""

    def __call__(self, input: Documents) -> Embeddings:  # noqa: A002
        vectors: Embeddings = []
        for text in input:
            digest = hashlib.sha256(text.lower().encode("utf-8")).digest()
            vectors.append([digest[i] / 255.0 for i in range(16)])
        return vectors


@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Provide an isolated seeded SQLite database for each test."""
    db_file = tmp_path / "test_events.db"
    log_file = tmp_path / "test.log"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("LOG_FILE", str(log_file))
    init_db(seed=True)
    return db_file


def test_create_and_get_event_details(isolated_db: Path) -> None:
    res = create_event.invoke(
        {
            "title": "Python AI Workshop",
            "venue_id": 2,
            "start_time": "2027-01-15T10:00:00Z",
            "end_time": "2027-01-15T14:00:00Z",
            "capacity": 40,
            "description": "Hands-on backend AI session.",
            "category": "workshop",
            "organizer": "Eng Team",
        }
    )
    assert res["success"] is True
    event = res["data"]["event"]
    assert event["title"] == "Python AI Workshop"
    assert event["available_seats"] == 40

    details = get_event_details.invoke({"event_id": event["id"]})
    assert details["success"] is True
    assert details["data"]["event"]["venue_name"] == "Innovation Hub"
    assert details["data"]["participants"] == []


def test_create_event_validations_and_conflicts(isolated_db: Path) -> None:
    bad_time = create_event.invoke(
        {
            "title": "Invalid Time Event",
            "venue_id": 2,
            "start_time": "2027-01-15T14:00:00Z",
            "end_time": "2027-01-15T10:00:00Z",
            "capacity": 20,
        }
    )
    assert bad_time["success"] is False

    over_cap = create_event.invoke(
        {
            "title": "Too Big Event",
            "venue_id": 3,  # Executive Boardroom capacity is 25
            "start_time": "2027-01-16T09:00:00Z",
            "end_time": "2027-01-16T12:00:00Z",
            "capacity": 50,
        }
    )
    assert over_cap["success"] is False

    first = create_event.invoke(
        {
            "title": "Morning Summit",
            "venue_id": 3,
            "start_time": "2027-01-20T09:00:00Z",
            "end_time": "2027-01-20T12:00:00Z",
            "capacity": 20,
        }
    )
    assert first["success"] is True

    overlap = create_event.invoke(
        {
            "title": "Overlapping Sync",
            "venue_id": 3,
            "start_time": "2027-01-20T11:00:00Z",
            "end_time": "2027-01-20T13:00:00Z",
            "capacity": 10,
        }
    )
    assert overlap["success"] is False
    assert len(overlap["data"]["conflicts"]) == 1


def test_search_events_filters(isolated_db: Path) -> None:
    all_res = search_events.invoke({"status": "scheduled"})
    assert all_res["success"] is True
    assert all_res["data"]["count"] >= 3

    filtered = search_events.invoke({"query": "LangGraph", "category": "workshop"})
    assert filtered["success"] is True
    assert filtered["data"]["count"] == 1
    assert "LangGraph" in filtered["data"]["events"][0]["title"]


def test_check_venue_availability(isolated_db: Path) -> None:
    create_res = create_event.invoke(
        {
            "title": "Board Strategy",
            "venue_id": 3,
            "start_time": "2027-02-01T10:00:00Z",
            "end_time": "2027-02-01T12:00:00Z",
            "capacity": 15,
        }
    )
    assert create_res["success"] is True

    specific_busy = check_venue_availability.invoke(
        {
            "start_time": "2027-02-01T11:00:00Z",
            "end_time": "2027-02-01T13:00:00Z",
            "venue_id": 3,
        }
    )
    assert specific_busy["success"] is True
    assert specific_busy["data"]["available"] is False
    assert len(specific_busy["data"]["conflicts"]) == 1

    all_free = check_venue_availability.invoke(
        {
            "start_time": "2027-02-01T11:00:00Z",
            "end_time": "2027-02-01T13:00:00Z",
            "min_capacity": 80,
        }
    )
    assert all_free["success"] is True
    available_names = {v["name"] for v in all_free["data"]["available_venues"]}
    assert "Grand Ballroom" in available_names
    assert "Executive Boardroom" not in available_names


def test_register_and_cancel_participant(isolated_db: Path) -> None:
    ev = create_event.invoke(
        {
            "title": "Small Roundtable",
            "venue_id": 3,
            "start_time": "2027-03-01T15:00:00Z",
            "end_time": "2027-03-01T17:00:00Z",
            "capacity": 1,
        }
    )["data"]["event"]

    reg1 = register_participant.invoke(
        {
            "event_id": ev["id"],
            "participant_name": "Alice Smith",
            "participant_email": "Alice@Example.com",
            "ticket_type": "vip",
        }
    )
    assert reg1["success"] is True
    assert reg1["data"]["remaining_seats"] == 0
    reg_id = reg1["data"]["registration"]["id"]

    dup = register_participant.invoke(
        {
            "event_id": ev["id"],
            "participant_name": "Alice Duplicate",
            "participant_email": "alice@example.com",
        }
    )
    assert dup["success"] is False

    full = register_participant.invoke(
        {
            "event_id": ev["id"],
            "participant_name": "Bob Jones",
            "participant_email": "bob@example.com",
        }
    )
    assert full["success"] is False

    shrink_fail = update_event.invoke({"event_id": ev["id"], "capacity": 1})
    assert shrink_fail["success"] is True

    cancel_res = cancel_registration.invoke({"registration_id": reg_id})
    assert cancel_res["success"] is True
    assert cancel_res["data"]["remaining_seats"] == 1

    re_reg = register_participant.invoke(
        {
            "event_id": ev["id"],
            "participant_name": "Bob Jones",
            "participant_email": "bob@example.com",
        }
    )
    assert re_reg["success"] is True


def test_update_and_cancel_event_cascade(isolated_db: Path) -> None:
    ev = create_event.invoke(
        {
            "title": "Cloud Meetup",
            "venue_id": 2,
            "start_time": "2027-04-10T17:00:00Z",
            "end_time": "2027-04-10T19:00:00Z",
            "capacity": 30,
        }
    )["data"]["event"]

    register_participant.invoke(
        {
            "event_id": ev["id"],
            "participant_name": "Charlie",
            "participant_email": "charlie@example.com",
        }
    )
    register_participant.invoke(
        {
            "event_id": ev["id"],
            "participant_name": "Dana",
            "participant_email": "dana@example.com",
        }
    )

    cannot_shrink = update_event.invoke({"event_id": ev["id"], "capacity": 1})
    assert cannot_shrink["success"] is False

    updated = update_event.invoke(
        {
            "event_id": ev["id"],
            "title": "Cloud & AI Meetup",
            "capacity": 50,
        }
    )
    assert updated["success"] is True
    assert updated["data"]["event"]["title"] == "Cloud & AI Meetup"

    cancelled = cancel_event.invoke({"event_id": ev["id"], "reason": "Speaker rescheduled"})
    assert cancelled["success"] is True
    assert cancelled["data"]["cancelled_registrations_count"] == 2

    details = get_event_details.invoke({"event_id": ev["id"]})
    assert details["data"]["event"]["status"] == "cancelled"
    assert details["data"]["participants"] == []

    register_after_cancel = register_participant.invoke(
        {
            "event_id": ev["id"],
            "participant_name": "Eve",
            "participant_email": "eve@example.com",
        }
    )
    assert register_after_cancel["success"] is False


def test_rag_knowledge_base_roundtrip(tmp_path: Path) -> None:
    chroma_dir = str(tmp_path / "chroma_test")
    embed_fn = DeterministicEmbeddingFunction()

    seeded_count = initialize_knowledge_base(
        persist_dir=chroma_dir,
        embedding_function=embed_fn,
    )
    assert seeded_count == 5

    matches = query_knowledge_base(
        query="What is the participant refund policy?",
        top_k=3,
        persist_dir=chroma_dir,
        embedding_function=embed_fn,
    )
    assert len(matches) == 3
    assert all("content" in m and "source" in m for m in matches)


def _run_coroutine_sync(coro: Any) -> Any:
    """Drive a non-blocking coroutine to completion without creating a socket-backed event loop."""
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    raise AssertionError("Expected coroutine to complete without suspending on I/O.")


def test_api_health_and_chat_endpoint(
    isolated_db: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import api.chat as chat_module

    def fake_run_agent_turn(session_id: str, user_message: str) -> dict[str, Any]:
        return {
            "response": AgentResponse(
                answer=f"Echo: {user_message}",
                intent="general",
                actions_taken=["search_events"],
                data={"count": 3},
                sources=[],
                follow_up_questions=[],
            ),
            "execution_logs": [{"node": "agent", "status": "completed", "duration_ms": 1.5}],
        }

    monkeypatch.setattr(chat_module, "run_agent_turn", fake_run_agent_turn)
    monkeypatch.setattr(chat_module, "initialize_knowledge_base", lambda *a, **kw: 0)

    # Verify expected FastAPI routes are registered on the app.
    # Routers added with include_router appear as one entry without a path, so skip those.
    route_methods = {
        (route.path, tuple(sorted(route.methods or [])))
        for route in chat_module.app.routes
        if hasattr(route, "path")
    }
    assert ("/health", ("GET",)) in route_methods
    assert ("/api/chat", ("POST",)) in route_methods

    # Exercise lifespan startup/shutdown cleanly without blocking on network/sockets
    async def _exercise_lifespan() -> None:
        async with chat_module.lifespan(chat_module.app):
            pass

    _run_coroutine_sync(_exercise_lifespan())

    health = chat_module.health_check()
    assert health["status"] == "ok"
    assert health["database"] == "ready"

    req = chat_module.ChatRequest(session_id="sess-123", message="List upcoming events")
    body = chat_module.chat(req).model_dump()
    assert body["session_id"] == "sess-123"
    assert body["response"]["intent"] == "general"
    assert body["response"]["actions_taken"] == ["search_events"]
    assert len(body["execution_logs"]) == 1

    with pytest.raises(ValidationError):
        chat_module.ChatRequest(message="   ")

    validation_exc = RequestValidationError(errors=[{"loc": ("body", "message"), "msg": "blank"}])
    err_resp = _run_coroutine_sync(chat_module.validation_exception_handler(None, validation_exc))
    assert err_resp.status_code == 422


def test_groq_llm_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    from langchain_groq import ChatGroq

    from agent.nodes import get_llm

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    llm = get_llm()
    assert isinstance(llm, ChatGroq)
    assert llm.model_name == "llama-3.3-70b-versatile"

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        get_llm()
