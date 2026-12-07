"""Unit and integration tests for database, event/venue/registration tools, RAG, and API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterator

import pytest
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from agent.context import AgentUser, agent_user_context
from agent.state import AgentResponse
from database.seed import seed_database
from tools.event_tools import (
    cancel_event,
    create_event,
    get_event_details,
    search_events,
    update_event,
)
from tools.registration_tools import (
    cancel_registration,
    list_my_registrations,
    register_participant,
)
from models import Event, UserRole, Venue
from tests.factories import make_user
from tools.venue_tools import check_venue_availability, create_venue, list_venues, update_venue


PARTICIPANTS = ("alice", "bob", "charlie", "dana", "eve")

# The seed is dated long before the 2027 dates the tests book, so a seeded event
# is never in the way of a booking made by a test.
SEED_TIME = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)

# Seeded rows the tests look up by name.
HALL = "T-Hub Innovation Hall"  # holds 400
BIG_HALL = "HITEX Exhibition Centre"  # holds 2000
SEEDED_EVENT = "GenAI Build Night"


def venue_id(session: Session, name: str) -> int:
    """Return the id of the seeded venue with this name."""
    return session.scalars(select(Venue.id).where(Venue.name == name)).one()


def event_id(session: Session, title: str) -> int:
    """Return the id of the seeded event with this title."""
    return session.scalars(select(Event.id).where(Event.title == title)).one()


@pytest.fixture()
def tools_db(patched_session_factory: None, db_session: Session) -> Iterator[Session]:
    """Provide the database the tools use, with the tools running as a logged-in admin.

    Seeded with venues, events, and user accounts.
    """
    seed_database(db_session, now=SEED_TIME)
    for name in PARTICIPANTS:
        make_user(db_session, name=name.title(), email=f"{name}@example.com")
    admin = make_user(
        db_session, name="Admin", email="admin@example.com", role=UserRole.ADMIN.value
    )
    db_session.commit()
    with agent_user_context(AgentUser(admin.id, admin.name, admin.email, admin.role)):
        yield db_session


def test_create_and_get_event_details(tools_db: Session) -> None:
    res = create_event.invoke(
        {
            "title": "Python AI Workshop",
            "venue_id": venue_id(tools_db, HALL),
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
    assert details["data"]["event"]["venue_name"] == HALL
    assert details["data"]["participants"] == []


def test_create_event_validations_and_conflicts(tools_db: Session) -> None:
    hall_id = venue_id(tools_db, HALL)
    bad_time = create_event.invoke(
        {
            "title": "Invalid Time Event",
            "venue_id": hall_id,
            "start_time": "2027-01-15T14:00:00Z",
            "end_time": "2027-01-15T10:00:00Z",
            "capacity": 20,
        }
    )
    assert bad_time["success"] is False

    over_cap = create_event.invoke(
        {
            "title": "Too Big Event",
            "venue_id": hall_id,  # holds 400
            "start_time": "2027-01-16T09:00:00Z",
            "end_time": "2027-01-16T12:00:00Z",
            "capacity": 500,
        }
    )
    assert over_cap["success"] is False

    first = create_event.invoke(
        {
            "title": "Morning Summit",
            "venue_id": hall_id,
            "start_time": "2027-01-20T09:00:00Z",
            "end_time": "2027-01-20T12:00:00Z",
            "capacity": 20,
        }
    )
    assert first["success"] is True

    overlap = create_event.invoke(
        {
            "title": "Overlapping Sync",
            "venue_id": hall_id,
            "start_time": "2027-01-20T11:00:00Z",
            "end_time": "2027-01-20T13:00:00Z",
            "capacity": 10,
        }
    )
    assert overlap["success"] is False
    assert len(overlap["data"]["conflicts"]) == 1


def test_search_events_filters(tools_db: Session) -> None:
    all_res = search_events.invoke({"status": "scheduled"})
    assert all_res["success"] is True
    assert all_res["data"]["count"] >= 3

    filtered = search_events.invoke({"query": "GenAI", "category": "ai-ml"})
    assert filtered["success"] is True
    assert filtered["data"]["count"] == 1
    assert "GenAI" in filtered["data"]["events"][0]["title"]


def test_search_events_by_location(tools_db: Session) -> None:
    def titles(**filters: Any) -> list[str]:
        result = search_events.invoke(filters)
        assert result["success"] is True
        return sorted(event["title"] for event in result["data"]["events"])

    # The text is looked for in the venue's location and in its name, ignoring case.
    assert titles(location="hyderabad") == [
        "Cloud Native Day",
        "Operation Blackout — Cybersecurity Sprint",
    ]
    assert titles(location="T-Hub") == ["Operation Blackout — Cybersecurity Sprint"]
    assert titles(location="Bengaluru", category="hackathon") == [
        "Namma Hack — 24-Hour Hackathon",
        "Protothon — National Prototyping Challenge",
    ]
    assert titles(location="Bengaluru", category="ai-ml") == ["GenAI Build Night"]
    assert titles(location="Jaipur") == []


def test_check_venue_availability(tools_db: Session) -> None:
    hall_id = venue_id(tools_db, HALL)
    create_res = create_event.invoke(
        {
            "title": "Board Strategy",
            "venue_id": hall_id,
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
            "venue_id": hall_id,
        }
    )
    assert specific_busy["success"] is True
    assert specific_busy["data"]["available"] is False
    assert len(specific_busy["data"]["conflicts"]) == 1

    all_free = check_venue_availability.invoke(
        {
            "start_time": "2027-02-01T11:00:00Z",
            "end_time": "2027-02-01T13:00:00Z",
            "min_capacity": 300,
        }
    )
    assert all_free["success"] is True
    available_names = {v["name"] for v in all_free["data"]["available_venues"]}
    assert BIG_HALL in available_names
    assert HALL not in available_names
    assert [v["name"] for v in all_free["data"]["unavailable_venues"]] == [HALL]


def test_register_and_cancel_participant(tools_db: Session) -> None:
    ev = create_event.invoke(
        {
            "title": "Small Roundtable",
            "venue_id": venue_id(tools_db, HALL),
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


def test_update_and_cancel_event_cascade(tools_db: Session) -> None:
    ev = create_event.invoke(
        {
            "title": "Cloud Meetup",
            "venue_id": venue_id(tools_db, HALL),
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


def test_registration_tools_need_an_existing_account(tools_db: Session) -> None:
    seeded_id = event_id(tools_db, SEEDED_EVENT)
    unknown = register_participant.invoke(
        {
            "event_id": seeded_id,
            "participant_name": "No Account",
            "participant_email": "stranger@example.com",
        }
    )
    assert unknown["success"] is False
    assert "No account found for stranger@example.com" in unknown["error"]

    cancel_unknown = cancel_registration.invoke(
        {"event_id": seeded_id, "participant_email": "stranger@example.com"}
    )
    assert cancel_unknown["success"] is False


def test_cancel_registration_by_event_and_email(tools_db: Session) -> None:
    seeded_id = event_id(tools_db, SEEDED_EVENT)
    registered = register_participant.invoke(
        {
            "event_id": seeded_id,
            "participant_name": "Alice",
            "participant_email": "alice@example.com",
        }
    )
    assert registered["success"] is True
    assert registered["data"]["registration"]["participant_email"] == "alice@example.com"

    cancelled = cancel_registration.invoke(
        {"event_id": seeded_id, "participant_email": "Alice@Example.com"}
    )
    assert cancelled["success"] is True
    assert cancelled["data"]["status"] == "cancelled"
    assert cancelled["data"]["cancelled_at"].endswith("Z")

    again = cancel_registration.invoke(
        {"event_id": seeded_id, "participant_email": "alice@example.com"}
    )
    assert again["success"] is False


def test_list_my_registrations_returns_only_the_callers_own(tools_db: Session) -> None:
    seeded_id = event_id(tools_db, SEEDED_EVENT)
    assert list_my_registrations.invoke({}) == {
        "success": True,
        "data": {"count": 0, "registrations": []},
    }

    register_participant.invoke({"event_id": seeded_id})
    register_participant.invoke({"event_id": seeded_id, "participant_email": "bob@example.com"})

    mine = list_my_registrations.invoke({})
    assert mine["success"] is True
    assert mine["data"]["count"] == 1
    registration = mine["data"]["registrations"][0]
    assert registration["event_id"] == seeded_id
    assert registration["event_title"] == SEEDED_EVENT
    assert registration["event_start_time"] == "2026-06-04T11:00:00Z"
    assert registration["venue_name"] == "NIMHANS Convention Centre"
    assert registration["status"] == "confirmed"


def test_list_venues_filters_by_city_and_capacity(tools_db: Session) -> None:
    def names(**filters: Any) -> list[str]:
        result = list_venues.invoke(filters)
        assert result["success"] is True
        assert result["data"]["count"] == len(result["data"]["venues"])
        return [venue["name"] for venue in result["data"]["venues"]]

    assert len(names()) == 15
    assert names(city="chennai") == [
        "Chennai Trade Centre",
        "IIT Madras Research Park Auditorium",
    ]
    assert names(city="Chennai", min_capacity=1000) == ["Chennai Trade Centre"]
    assert names(city="hitex") == [BIG_HALL]
    assert names(min_capacity=1500) == [
        "Biswa Bangla Convention Centre",
        "Chennai Trade Centre",
        BIG_HALL,
    ]
    assert names(city="Jaipur") == []


def test_admin_creates_and_updates_a_venue(tools_db: Session) -> None:
    created = create_venue.invoke(
        {
            "name": "Sardar Patel Hall",
            "location": "Ashram Rd, Ahmedabad, Gujarat",
            "capacity": 220,
            "amenities": ["Wi-Fi", "Projector", "Wi-Fi"],
        }
    )
    assert created["success"] is True
    venue = created["data"]["venue"]
    assert venue["name"] == "Sardar Patel Hall"
    assert venue["amenities"] == ["Wi-Fi", "Projector"]
    assert venue["hourly_rate"] == 0.0
    assert venue["is_active"] is True

    duplicate = create_venue.invoke(
        {"name": "sardar patel hall", "location": "Ashram Rd, Ahmedabad, Gujarat", "capacity": 50}
    )
    assert duplicate == {
        "success": False,
        "error": "A venue named 'sardar patel hall' already exists.",
    }

    updated = update_venue.invoke(
        {"venue_id": venue["id"], "capacity": 260, "amenities": ["Wi-Fi", "Parking"]}
    )
    assert updated["success"] is True
    assert updated["data"]["venue"]["capacity"] == 260
    assert updated["data"]["venue"]["amenities"] == ["Wi-Fi", "Parking"]
    assert updated["data"]["venue"]["location"] == "Ashram Rd, Ahmedabad, Gujarat"

    closed = update_venue.invoke({"venue_id": venue["id"], "is_active": False})
    assert closed["data"]["venue"]["is_active"] is False
    listed = list_venues.invoke({"city": "Ahmedabad"})
    assert [v["name"] for v in listed["data"]["venues"]] == ["Gujarat University Convention Centre"]

    assert update_venue.invoke({"venue_id": 999, "capacity": 10}) == {
        "success": False,
        "error": "Venue 999 does not exist.",
    }
    assert create_venue.invoke({"name": "  ", "location": "Somewhere", "capacity": 10})[
        "success"
    ] is False


def test_event_image_can_be_set_changed_and_removed(tools_db: Session) -> None:
    created = create_event.invoke(
        {
            "title": "Poster Session",
            "venue_id": venue_id(tools_db, HALL),
            "start_time": "2027-05-01T10:00:00Z",
            "end_time": "2027-05-01T12:00:00Z",
            "capacity": 30,
            "image_url": "/images/events/design-jam.webp",
        }
    )
    assert created["data"]["event"]["image_url"] == "/images/events/design-jam.webp"
    poster_id = created["data"]["event"]["id"]

    changed = update_event.invoke(
        {"event_id": poster_id, "image_url": "https://cdn.example.com/poster.webp"}
    )
    assert changed["data"]["event"]["image_url"] == "https://cdn.example.com/poster.webp"

    untouched = update_event.invoke({"event_id": poster_id, "capacity": 35})
    assert untouched["data"]["event"]["image_url"] == "https://cdn.example.com/poster.webp"

    removed = update_event.invoke({"event_id": poster_id, "image_url": ""})
    assert removed["data"]["event"]["image_url"] is None

    bad = update_event.invoke({"event_id": poster_id, "image_url": "poster.webp"})
    assert bad["success"] is False
    assert "image_url" in bad["error"]


def test_tools_report_bad_dates_and_missing_rows_as_errors(tools_db: Session) -> None:
    bad_date = check_venue_availability.invoke(
        {"start_time": "next friday", "end_time": "2027-02-01T12:00:00Z"}
    )
    assert bad_date["success"] is False
    assert "Invalid date or time format" in bad_date["error"]

    bad_filter = search_events.invoke({"start_date": "soon"})
    assert bad_filter["success"] is False

    assert get_event_details.invoke({"event_id": 999})["error"] == "Event 999 not found."
    assert cancel_event.invoke({"event_id": 999})["success"] is False
    assert update_event.invoke({"event_id": 999, "title": "Ghost"})["success"] is False


def _run_coroutine_sync(coro: Any) -> Any:
    """Drive a non-blocking coroutine to completion without creating a socket-backed event loop."""
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    raise AssertionError("Expected coroutine to complete without suspending on I/O.")


def test_api_health_and_chat_endpoint(
    db_engine: Engine,
    db_session: Session,
    patched_session_factory: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import api.chat as chat_module

    seen: dict[str, Any] = {}

    def fake_run_agent_turn(
        session_id: str,
        user_message: str,
        user: AgentUser | None = None,
        history: list[Any] | None = None,
    ) -> dict[str, Any]:
        seen["session_id"] = session_id
        seen["user"] = user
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
    monkeypatch.setattr(chat_module, "get_engine", lambda: db_engine)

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

    user = make_user(db_session, name="Alice", email="alice@example.com")
    db_session.commit()
    req = chat_module.ChatRequest(session_id="sess-123", message="List upcoming events")
    from types import SimpleNamespace

    browser = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))
    body = chat_module.chat(req, user, browser).model_dump()
    assert body["session_id"] == "sess-123"
    # The agent is told who is asking, and the conversation is stored per user.
    assert seen["user"] == AgentUser(user.id, "Alice", "alice@example.com", "USER")
    assert seen["session_id"] == f"user-{user.id}:sess-123"
    assert body["response"]["intent"] == "general"
    assert body["response"]["actions_taken"] == ["search_events"]
    assert len(body["execution_logs"]) == 1

    # Without a login the agent runs for nobody, in a conversation space kept for guests.
    guest_body = chat_module.chat(req, None, browser).model_dump()
    assert guest_body["session_id"] == "sess-123"
    assert seen["user"] is None
    assert seen["session_id"] == "guest:sess-123"
    assert guest_body["response"]["tool_calls"] == []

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


def test_anthropic_llm_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    from langchain_anthropic import ChatAnthropic

    from agent import nodes

    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-opus-5-5")
    llm = nodes.get_provider_llm()
    assert isinstance(llm, ChatAnthropic)
    assert llm.model == "claude-opus-5-5"
    # The current Claude models reject a custom temperature and a forced tool call.
    assert llm.temperature is None
    assert llm.max_tokens == nodes.ANTHROPIC_MAX_TOKENS

    calls: list[tuple[str, str | None]] = []

    def record_call(self: ChatAnthropic, schema: type, method: str | None = None, **_: object) -> str:
        calls.append((self.model, method))
        return "structured"

    monkeypatch.setattr(ChatAnthropic, "with_structured_output", record_call)
    monkeypatch.delenv("ANTHROPIC_SMALL_MODEL", raising=False)
    assert nodes.get_structured_llm(nodes._FormattedSummary) == "structured"
    # The step that shapes the reply can run on a smaller model when one is set.
    monkeypatch.setenv("ANTHROPIC_SMALL_MODEL", "claude-haiku-5-5")
    nodes.get_structured_llm(nodes._FormattedSummary)
    assert calls == [("claude-opus-5-5", "json_schema"), ("claude-haiku-5-5", "json_schema")]

    # Guests and attendees chat on the small model, hosts on the main one.
    from agent.context import AgentUser

    host = AgentUser(id=1, name="Host", email="host@example.com", role="ADMIN")
    attendee = AgentUser(id=2, name="Asha", email="asha@example.com", role="USER")
    assert nodes.get_agent_llm(None).model == "claude-haiku-5-5"
    assert nodes.get_agent_llm(attendee).model == "claude-haiku-5-5"
    assert nodes.get_agent_llm(host).model == "claude-opus-5-5"
    monkeypatch.delenv("ANTHROPIC_SMALL_MODEL")
    assert nodes.get_agent_llm(None).model == "claude-opus-5-5"

    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_MODEL"):
        nodes.get_provider_llm()


def test_the_time_is_on_the_user_message_and_not_in_the_system_prompt() -> None:
    """Claude rejects a conversation whose system prompt changed between calls."""
    from datetime import datetime, timezone

    from agent.prompts import build_system_prompt, stamp_user_message

    assert "UTC time:" not in build_system_prompt()
    sent = datetime(2026, 12, 6, 20, 40, 5, tzinfo=timezone.utc)
    assert stamp_user_message("book me a seat", sent) == (
        "book me a seat\n\n"
        "[Sent Monday 2026-12-07 02:10 India Standard Time, which is 2026-12-06T20:40:05Z UTC]"
    )
