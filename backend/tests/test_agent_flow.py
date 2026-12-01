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
from agent.context import AgentUser, agent_user_context
from agent.graph import run_agent_turn
from database.seed import seed_database
from models import Event, Registration, User, UserRole
from tests.factories import auth_headers, make_registration, make_user
from tools.event_tools import cancel_event, create_event, get_event_details, search_events
from tools.registration_tools import cancel_registration, register_participant


class FakeStructuredLLM:
    """Stands in for ``llm.with_structured_output(schema)``."""

    def __init__(self, schema: type) -> None:
        self.schema = schema

    def invoke(self, _messages: list[BaseMessage]) -> Any:
        return self.schema(answer="Done.", intent="registration", follow_up_questions=[])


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


def tool_call(name: str, **args: Any) -> AIMessage:
    """Build the LLM reply that asks the agent to run one tool."""
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}])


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
    return agent_db.scalars(select(Event).where(Event.category == "workshop")).one()


# --- the multi-step workflow from the roadmap -----------------------------------------


def test_find_a_workshop_and_register_me(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User, workshop: Event
) -> None:
    """Search -> check availability -> register -> confirm, all for the logged-in user."""
    fake = use_fake_llm(
        monkeypatch,
        [
            tool_call("search_events", category="workshop"),
            tool_call(
                "check_venue_availability",
                venue_id=workshop.venue_id,
                start_time="2030-01-01T10:00:00Z",
                end_time="2030-01-01T12:00:00Z",
            ),
            tool_call("register_participant", event_id=workshop.id),
            AIMessage(content="You are registered for the LangGraph Hands-On Workshop."),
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
    assert response.answer == "Done."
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
    assert searched["data"]["events"][0]["title"] == "LangGraph Hands-On Workshop"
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
    assert result["response"].answer == "Done."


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
    ):
        assert result == {"success": False, "error": "You must be logged in to do this."}
    assert search_events.invoke({"category": "workshop"})["data"]["count"] == 1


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


def test_chat_requires_login(client: TestClient) -> None:
    response = client.post("/api/chat", json={"message": "Find an AI workshop"})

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
    assert [row["event_title"] for row in mine] == ["LangGraph Hands-On Workshop"]
