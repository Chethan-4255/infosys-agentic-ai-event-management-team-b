"""Agent tests: the LangGraph workflow runs real tools on behalf of the logged-in user.

The LLM is replaced by a scripted fake, so these tests need no API key. Everything
else is real: the graph, the tool node, the tools, the services, and the database.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from sqlalchemy import select
from sqlalchemy.orm import Session

import agent.nodes as agent_nodes
import api.chat as chat_module
from agent.context import AgentUser, agent_user_context
from agent.graph import run_agent_turn
from database.seed import seed_database
from models import AgentRun, Event, Registration, User, UserRole, Venue
from tests.factories import auth_headers, make_registration, make_user
from tools.event_tools import cancel_event, create_event, get_event_details, search_events
from tools.registration_tools import (
    cancel_registration,
    list_my_registrations,
    register_participant,
)
from tools.venue_tools import create_venue, update_venue

# Rows of the seed data that the tests look up by name.
WORKSHOP_TITLE = "On-Device AI for Mobile Workshop"
BENGALURU_VENUE = "Infosys Convention Centre"


class FakeStructuredLLM:
    """Stands in for ``llm.with_structured_output(schema)``."""

    def __init__(self, schema: type) -> None:
        self.schema = schema

    def invoke(self, _messages: list[BaseMessage]) -> Any:
        return self.schema(intent="registration", follow_up_questions=[])


class FakeLLM:
    """Replays a fixed list of replies and records every prompt it was given."""

    def __init__(self, replies: list[AIMessage]) -> None:
        self.replies = list(replies)
        self.prompts: list[list[BaseMessage]] = []

    def bind_tools(self, _tools: list[Any]) -> "FakeLLM":
        return self

    def with_structured_output(self, schema: type) -> FakeStructuredLLM:
        return FakeStructuredLLM(schema)

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        self.prompts.append(list(messages))
        return self.replies.pop(0)


def tool_call(tool_name: str, /, call_id: str | None = None, **args: Any) -> AIMessage:
    """Build the LLM reply that asks the agent to run one tool with the given arguments."""
    call = {"name": tool_name, "args": args, "id": call_id or f"call-{tool_name}"}
    return AIMessage(content="", tool_calls=[call])


def use_fake_llm(monkeypatch: pytest.MonkeyPatch, replies: list[AIMessage]) -> FakeLLM:
    """Make the agent use a scripted LLM for this test."""
    fake = FakeLLM(replies)
    monkeypatch.setattr(agent_nodes, "get_llm", lambda: fake)
    return fake


def as_agent_user(user: User) -> AgentUser:
    return AgentUser(id=user.id, name=user.name, email=user.email, role=user.role)


def tool_results(prompt: list[BaseMessage]) -> list[dict[str, Any]]:
    """Return the parsed tool results the LLM was shown in a prompt."""
    return [json.loads(message.content) for message in prompt if isinstance(message, ToolMessage)]


@pytest.fixture()
def agent_db(patched_session_factory: None, db_session: Session) -> Session:
    """Provide the seeded database the agent's tools read and write."""
    seed_database(db_session)
    db_session.commit()
    return db_session


@pytest.fixture()
def alice(agent_db: Session) -> User:
    user = make_user(agent_db, name="Alice Smith", email="alice@example.com")
    agent_db.commit()
    return user


@pytest.fixture()
def admin(agent_db: Session) -> User:
    user = make_user(agent_db, name="Admin", email="admin@example.com", role=UserRole.ADMIN.value)
    agent_db.commit()
    return user


@pytest.fixture()
def workshop(agent_db: Session) -> Event:
    return agent_db.scalars(select(Event).where(Event.title == WORKSHOP_TITLE)).one()


@pytest.fixture()
def bengaluru_venue(agent_db: Session) -> Venue:
    return agent_db.scalars(select(Venue).where(Venue.name == BENGALURU_VENUE)).one()


# --- the multi-step workflow from the roadmap -----------------------------------------


def test_find_a_workshop_and_register_me(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User, workshop: Event
) -> None:
    """Search -> check availability -> register -> confirm, all for the logged-in user."""
    fake = use_fake_llm(
        monkeypatch,
        [
            tool_call("search_events", query="On-Device AI", category="workshop"),
            tool_call(
                "check_venue_availability",
                venue_id=workshop.venue_id,
                start_time="2030-01-01T10:00:00Z",
                end_time="2030-01-01T12:00:00Z",
            ),
            tool_call("register_participant", event_id=workshop.id),
            AIMessage(content=f"You are registered for the {WORKSHOP_TITLE}."),
        ],
    )

    result = run_agent_turn(
        session_id=f"test-{uuid.uuid4()}",
        user_message="Find an AI workshop and register me.",
        user=as_agent_user(alice),
    )

    response = result["response"]
    assert response.actions_taken == [
        "search_events",
        "check_venue_availability",
        "register_participant",
    ]
    assert response.answer == "You are registered for the On-Device AI for Mobile Workshop."
    assert [step["tool"] for step in result["execution_logs"] if step["node"] == "tools"] == [
        "search_events",
        "check_venue_availability",
        "register_participant",
    ]

    registration = agent_db.scalars(select(Registration)).one()
    assert registration.user_id == alice.id
    assert registration.event_id == workshop.id
    assert registration.status == "confirmed"

    # The LLM saw each tool's real result before deciding the next step.
    searched = tool_results(fake.prompts[1])[0]
    assert searched["data"]["events"][0]["title"] == WORKSHOP_TITLE
    registered = tool_results(fake.prompts[3])[-1]
    assert registered["data"]["registration"]["participant_email"] == "alice@example.com"


def test_system_prompt_tells_the_llm_who_is_logged_in(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User
) -> None:
    fake = use_fake_llm(monkeypatch, [AIMessage(content="Hello Alice.")])

    run_agent_turn(f"test-{uuid.uuid4()}", "Hi", user=as_agent_user(alice))

    system_prompt = str(fake.prompts[0][0].content)
    assert "Alice Smith" in system_prompt
    assert "alice@example.com" in system_prompt
    assert "regular USER" in system_prompt


def test_regular_user_cannot_cancel_an_event_through_chat(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User, workshop: Event
) -> None:
    fake = use_fake_llm(
        monkeypatch,
        [
            tool_call("cancel_event", event_id=workshop.id),
            AIMessage(content="Only an admin can cancel events."),
        ],
    )

    result = run_agent_turn(
        f"test-{uuid.uuid4()}", "Cancel the workshop", user=as_agent_user(alice)
    )

    refused = tool_results(fake.prompts[1])[0]
    assert refused == {"success": False, "error": "Only an admin can do this."}
    assert result["execution_logs"][1]["success"] is False
    agent_db.expire_all()
    assert agent_db.get(Event, workshop.id).status == "scheduled"


def test_admin_can_cancel_an_event_through_chat(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, admin: User, workshop: Event
) -> None:
    use_fake_llm(
        monkeypatch,
        [
            tool_call("cancel_event", event_id=workshop.id, reason="Speaker unavailable"),
            AIMessage(content="The workshop is cancelled."),
        ],
    )

    run_agent_turn(f"test-{uuid.uuid4()}", "Cancel the workshop", user=as_agent_user(admin))

    agent_db.expire_all()
    assert agent_db.get(Event, workshop.id).status == "cancelled"


def test_tool_failure_is_reported_to_the_llm_instead_of_crashing(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User
) -> None:
    fake = use_fake_llm(
        monkeypatch,
        [
            tool_call("register_participant", event_id=999),
            AIMessage(content="That event does not exist."),
        ],
    )

    result = run_agent_turn(f"test-{uuid.uuid4()}", "Register me for 999", user=as_agent_user(alice))

    assert tool_results(fake.prompts[1])[0] == {"success": False, "error": "Event 999 not found."}
    assert result["response"].answer == "That event does not exist."


# --- every tool call is listed in the response -------------------------------------------


def test_admin_creates_an_event_through_chat_and_every_tool_call_is_listed(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, admin: User, bengaluru_venue: Venue
) -> None:
    """Find the venue by city -> check that it is free -> create the event."""
    window = {"start_time": "2030-03-01T04:00:00Z", "end_time": "2030-03-01T12:00:00Z"}
    new_event = {
        "title": "Kubernetes Day",
        "venue_id": bengaluru_venue.id,
        **window,
        "capacity": 300,
        "category": "conference",
        "image_url": "/images/events/cloud.webp",
    }
    use_fake_llm(
        monkeypatch,
        [
            tool_call("list_venues", city="bengaluru"),
            tool_call(
                "check_venue_availability",
                venue_id=bengaluru_venue.id,
                min_capacity=300,
                **window,
            ),
            tool_call("create_event", **new_event),
            AIMessage(content="Kubernetes Day is booked at the Infosys Convention Centre."),
        ],
    )

    result = run_agent_turn(
        f"test-{uuid.uuid4()}",
        "Create a 300 seat conference called Kubernetes Day in Bengaluru on 1 March 2030.",
        user=as_agent_user(admin),
    )

    steps = result["response"].tool_calls
    listed, checked, created = steps
    assert [step.name for step in steps] == [
        "list_venues",
        "check_venue_availability",
        "create_event",
    ]
    assert [step.id for step in steps] == [
        "call-list_venues",
        "call-check_venue_availability",
        "call-create_event",
    ]
    assert listed.arguments == {"city": "bengaluru"}
    assert checked.arguments == {"venue_id": bengaluru_venue.id, "min_capacity": 300, **window}
    assert created.arguments == new_event
    for step in steps:
        assert step.success is True
        assert step.error is None
        assert step.duration_ms is not None and step.duration_ms >= 0

    assert [venue["name"] for venue in listed.result["venues"]] == [
        "Infosys Convention Centre",
        "NIMHANS Convention Centre",
    ]
    assert checked.result["available"] is True
    assert created.result["event"]["title"] == "Kubernetes Day"
    assert created.result["event"]["venue_name"] == BENGALURU_VENUE
    assert created.result["event"]["image_url"] == "/images/events/cloud.webp"

    event = agent_db.scalars(select(Event).where(Event.title == "Kubernetes Day")).one()
    assert event.created_by == admin.id
    assert event.category == "conference"


def test_regular_user_is_refused_create_venue_and_the_record_says_why(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User
) -> None:
    use_fake_llm(
        monkeypatch,
        [
            tool_call(
                "create_venue",
                name="My Own Hall",
                location="MG Rd, Pune, Maharashtra",
                capacity=100,
                amenities=["Wi-Fi"],
            ),
            AIMessage(content="Only an admin can add a venue."),
        ],
    )

    result = run_agent_turn(f"test-{uuid.uuid4()}", "Add my hall", user=as_agent_user(alice))

    (refused,) = result["response"].tool_calls
    assert refused.name == "create_venue"
    assert refused.arguments["name"] == "My Own Hall"
    assert refused.success is False
    assert refused.error == "Only an admin can do this."
    assert refused.result is None
    assert agent_db.scalars(select(Venue).where(Venue.name == "My Own Hall")).first() is None


def test_user_lists_their_own_registrations_through_chat(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User, workshop: Event
) -> None:
    bob = make_user(agent_db, name="Bob Jones", email="bob@example.com")
    make_registration(agent_db, alice, workshop)
    make_registration(agent_db, bob, workshop)
    agent_db.commit()
    use_fake_llm(
        monkeypatch,
        [
            tool_call("list_my_registrations"),
            AIMessage(content="You are registered for one event."),
        ],
    )

    result = run_agent_turn(
        f"test-{uuid.uuid4()}", "What am I registered for?", user=as_agent_user(alice)
    )

    (listed,) = result["response"].tool_calls
    assert listed.name == "list_my_registrations"
    assert listed.arguments == {}
    assert listed.success is True
    assert listed.result["count"] == 1
    mine = listed.result["registrations"][0]
    assert mine["event_title"] == WORKSHOP_TITLE
    assert mine["event_start_time"] == workshop.start_time.strftime("%Y-%m-%dT%H:%M:%SZ")
    assert mine["venue_name"] == "MCCIA Trade Tower Hall"
    assert mine["status"] == "confirmed"


def test_the_same_tool_called_twice_gives_two_records(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User
) -> None:
    use_fake_llm(
        monkeypatch,
        [
            tool_call("search_events", call_id="call-1", category="hackathon", location="Bengaluru"),
            tool_call("search_events", call_id="call-2", category="ai-ml", location="bengaluru"),
            AIMessage(content="Bengaluru has two hackathons and one AI event."),
        ],
    )

    result = run_agent_turn(
        f"test-{uuid.uuid4()}", "Hackathons and AI events in Bengaluru?", user=as_agent_user(alice)
    )

    response = result["response"]
    assert response.actions_taken == ["search_events"]
    assert [
        (step.id, step.name, step.arguments["category"], step.result["count"])
        for step in response.tool_calls
    ] == [
        ("call-1", "search_events", "hackathon", 2),
        ("call-2", "search_events", "ai-ml", 1),
    ]


def test_tool_calls_list_only_the_current_turn(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User, workshop: Event
) -> None:
    session_id = f"test-{uuid.uuid4()}"
    use_fake_llm(
        monkeypatch,
        [
            tool_call("search_events", query="On-Device AI"),
            AIMessage(content="There is one workshop."),
            tool_call("register_participant", event_id=workshop.id),
            AIMessage(content="You are registered."),
        ],
    )

    first = run_agent_turn(session_id, "Find the mobile AI workshop", user=as_agent_user(alice))
    second = run_agent_turn(session_id, "Register me for it", user=as_agent_user(alice))

    assert [step.name for step in first["response"].tool_calls] == ["search_events"]
    assert [step.name for step in second["response"].tool_calls] == ["register_participant"]
    assert second["response"].tool_calls[0].arguments == {"event_id": workshop.id}


def test_error_response_lists_no_tool_calls(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User
) -> None:
    # The script ends after the first tool, so the next LLM call fails.
    use_fake_llm(monkeypatch, [tool_call("search_events", category="workshop")])

    result = run_agent_turn(f"test-{uuid.uuid4()}", "Find a workshop", user=as_agent_user(alice))

    assert result["response"].intent == "error"
    assert result["response"].tool_calls == []


# --- tool permissions, called directly ------------------------------------------------


@pytest.fixture()
def as_alice(alice: User) -> Iterator[User]:
    """Run the tools in this test as the regular user Alice."""
    with agent_user_context(as_agent_user(alice)):
        yield alice


def test_without_a_logged_in_user_tools_that_change_data_refuse(
    agent_db: Session, workshop: Event
) -> None:
    for result in (
        register_participant.invoke({"event_id": workshop.id}),
        cancel_registration.invoke({"event_id": workshop.id}),
        cancel_event.invoke({"event_id": workshop.id}),
        list_my_registrations.invoke({}),
        create_venue.invoke({"name": "New Hall", "location": "MG Rd, Pune, Maharashtra", "capacity": 50}),
        update_venue.invoke({"venue_id": workshop.venue_id, "capacity": 10}),
    ):
        assert result == {"success": False, "error": "You must be logged in to do this."}
    assert search_events.invoke({"query": "On-Device AI"})["data"]["count"] == 1


def test_regular_user_cannot_create_events(agent_db: Session, as_alice: User) -> None:
    result = create_event.invoke(
        {
            "title": "My Own Event",
            "venue_id": 3,
            "start_time": "2030-01-01T10:00:00Z",
            "end_time": "2030-01-01T12:00:00Z",
            "capacity": 10,
        }
    )

    assert result == {"success": False, "error": "Only an admin can do this."}


def test_regular_user_registers_and_cancels_only_for_themselves(
    agent_db: Session, as_alice: User, workshop: Event
) -> None:
    make_user(agent_db, name="Bob Jones", email="bob@example.com")
    agent_db.commit()

    for_bob = register_participant.invoke(
        {"event_id": workshop.id, "participant_email": "bob@example.com"}
    )
    for_me = register_participant.invoke({"event_id": workshop.id})
    by_own_email = cancel_registration.invoke(
        {"event_id": workshop.id, "participant_email": "Alice@Example.com"}
    )

    assert for_bob["success"] is False
    assert "only register or cancel for yourself" in for_bob["error"]
    assert for_me["data"]["registration"]["participant_email"] == "alice@example.com"
    assert by_own_email["data"]["status"] == "cancelled"


def test_regular_user_cannot_cancel_someone_elses_registration_by_id(
    agent_db: Session, as_alice: User, workshop: Event
) -> None:
    bob = make_user(agent_db, name="Bob Jones", email="bob@example.com")
    bobs = make_registration(agent_db, bob, workshop)
    agent_db.commit()

    result = cancel_registration.invoke({"registration_id": bobs.id})

    assert result == {"success": False, "error": f"Registration {bobs.id} not found."}
    agent_db.expire_all()
    assert agent_db.get(Registration, bobs.id).status == "confirmed"


def test_participant_list_is_shown_to_admins_only(
    agent_db: Session, alice: User, admin: User, workshop: Event
) -> None:
    make_registration(agent_db, alice, workshop)
    agent_db.commit()

    with agent_user_context(as_agent_user(alice)):
        for_user = get_event_details.invoke({"event_id": workshop.id})
    with agent_user_context(as_agent_user(admin)):
        for_admin = get_event_details.invoke({"event_id": workshop.id})

    assert for_user["data"]["event"]["confirmed_registrations"] == 1
    assert "participants" not in for_user["data"]
    assert [p["participant_email"] for p in for_admin["data"]["participants"]] == [
        "alice@example.com"
    ]


# --- POST /api/chat -------------------------------------------------------------------


def test_chat_rejects_an_invalid_token(client: TestClient) -> None:
    response = client.post(
        "/api/chat",
        json={"message": "Find an AI workshop"},
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert response.status_code == 401


def test_chat_runs_the_agent_as_the_logged_in_user(
    monkeypatch: pytest.MonkeyPatch,
    client: TestClient,
    agent_db: Session,
    alice: User,
    workshop: Event,
) -> None:
    use_fake_llm(
        monkeypatch,
        [
            tool_call("register_participant", event_id=workshop.id),
            AIMessage(content="You are registered."),
        ],
    )

    response = client.post(
        "/api/chat",
        json={"message": "Register me for the workshop", "session_id": f"s-{uuid.uuid4()}"},
        headers=auth_headers(alice),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["response"]["actions_taken"] == ["register_participant"]
    assert body["session_id"].startswith("s-")
    mine = client.get("/api/registrations/me", headers=auth_headers(alice)).json()
    assert [row["event_title"] for row in mine] == [WORKSHOP_TITLE]


def test_guest_can_search_events_through_chat(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, agent_db: Session
) -> None:
    fake = use_fake_llm(
        monkeypatch,
        [
            tool_call("search_events", location="Hyderabad"),
            AIMessage(content="There are two events in Hyderabad."),
        ],
    )

    response = client.post("/api/chat", json={"message": "What is on in Hyderabad?"})

    assert response.status_code == 200
    body = response.json()
    assert uuid.UUID(body["session_id"])
    (searched,) = body["response"]["tool_calls"]
    assert searched["id"] == "call-search_events"
    assert searched["name"] == "search_events"
    assert searched["arguments"] == {"location": "Hyderabad"}
    assert searched["success"] is True
    assert searched["error"] is None
    assert searched["duration_ms"] >= 0
    assert sorted(event["title"] for event in searched["result"]["events"]) == [
        "Cloud Native Day",
        "Operation Blackout — Cybersecurity Sprint",
    ]
    assert "No user is logged in" in str(fake.prompts[0][0].content)


def test_guest_is_refused_registration_through_chat(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, agent_db: Session, workshop: Event
) -> None:
    use_fake_llm(
        monkeypatch,
        [
            tool_call("register_participant", event_id=workshop.id),
            AIMessage(content="Please log in to register."),
        ],
    )

    response = client.post("/api/chat", json={"message": "Register me for the workshop"})

    assert response.status_code == 200
    (refused,) = response.json()["response"]["tool_calls"]
    assert refused["name"] == "register_participant"
    assert refused["success"] is False
    assert refused["error"] == "You must be logged in to do this."
    assert refused["result"] is None
    assert agent_db.scalars(select(Registration)).all() == []


# --- chat turns are recorded: GET /api/agent/runs -----------------------------------------


def test_chat_turns_are_recorded_and_listed_for_an_admin(
    monkeypatch: pytest.MonkeyPatch,
    client: TestClient,
    agent_db: Session,
    alice: User,
    admin: User,
    workshop: Event,
) -> None:
    use_fake_llm(
        monkeypatch,
        [
            tool_call("search_events", query="On-Device AI"),
            tool_call("register_participant", event_id=999),
            tool_call("register_participant", call_id="call-retry", event_id=workshop.id),
            AIMessage(content="You are registered."),
        ],
    )
    session_id = f"s-{uuid.uuid4()}"
    client.post(
        "/api/chat",
        json={"message": "Register me for the mobile AI workshop", "session_id": session_id},
        headers=auth_headers(alice),
    )

    as_admin = client.get("/api/agent/runs", headers=auth_headers(admin))
    as_user = client.get("/api/agent/runs", headers=auth_headers(alice))
    logged_out = client.get("/api/agent/runs")

    assert as_user.status_code == 403
    assert logged_out.status_code == 401
    assert as_admin.status_code == 200
    (run,) = as_admin.json()
    assert uuid.UUID(run["run_id"])
    assert run["session_key"] == f"user-{alice.id}:{session_id}"
    assert run["user_id"] == alice.id
    assert run["user_name"] == "Alice Smith"
    assert run["user_email"] == "alice@example.com"
    assert run["user_request"] == "Register me for the mobile AI workshop"
    assert run["intent"] == "registration"
    assert run["final_response"] == "You are registered."
    assert run["status"] == "success"
    assert run["error"] is None
    assert run["latency_ms"] >= 0
    assert run["created_at"].endswith("Z")
    for step in run["tool_calls"]:
        assert step.pop("latency_ms") >= 0
    assert run["tool_calls"] == [
        {
            "sequence": 1,
            "tool_name": "search_events",
            "tool_input": {"query": "On-Device AI"},
            "success": True,
            "error": None,
        },
        {
            "sequence": 2,
            "tool_name": "register_participant",
            "tool_input": {"event_id": 999},
            "success": False,
            "error": "Event 999 not found.",
        },
        {
            "sequence": 3,
            "tool_name": "register_participant",
            "tool_input": {"event_id": workshop.id},
            "success": True,
            "error": None,
        },
    ]


def test_guest_chat_turns_are_recorded_without_a_user(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, agent_db: Session
) -> None:
    use_fake_llm(monkeypatch, [AIMessage(content="Hello!")])
    session_id = f"visitor-{uuid.uuid4()}"

    client.post("/api/chat", json={"message": "Hi", "session_id": session_id})

    run = agent_db.scalars(select(AgentRun)).one()
    assert run.user_id is None
    assert run.session_key == f"guest:{session_id}"
    assert run.user_request == "Hi"
    assert run.tool_calls == []


def test_chat_still_answers_when_recording_fails(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, agent_db: Session, alice: User
) -> None:
    def broken_record_run(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("the agent_runs table is missing")

    monkeypatch.setattr(chat_module.agent_log_service, "record_run", broken_record_run)
    use_fake_llm(monkeypatch, [AIMessage(content="Hello Alice.")])

    response = client.post("/api/chat", json={"message": "Hi"}, headers=auth_headers(alice))

    assert response.status_code == 200
    assert response.json()["response"]["answer"] == "Hello Alice."
    assert agent_db.scalars(select(AgentRun)).all() == []


def test_a_turn_that_crashes_is_recorded_as_an_error(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, agent_db: Session, alice: User
) -> None:
    def crash(**_kwargs: Any) -> None:
        raise RuntimeError("LLM provider is down")

    monkeypatch.setattr(chat_module, "run_agent_turn", crash)

    response = client.post("/api/chat", json={"message": "Hi"}, headers=auth_headers(alice))

    assert response.status_code == 500
    run = agent_db.scalars(select(AgentRun)).one()
    assert run.status == "error"
    assert run.error == "LLM provider is down"
    assert run.final_response is None
    assert run.user_id == alice.id
