"""Tests for the chat's event cards, saved conversations and message limits."""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy.orm import Session

import agent.graph as agent_graph
from core.config import Settings
from models import Event, User
from services import chat_limits
from tests.factories import auth_headers
from tests.test_agent_flow import (  # noqa: F401  (fixtures used by name)
    FakeLLM,
    admin,
    agent_db,
    alice,
    as_agent_user,
    tool_call,
    use_fake_llm,
    workshop,
)


class PickingStructuredLLM:
    """Stands in for the step that labels a reply, and names the events it is about."""

    def __init__(self, schema: type, event_ids: list[int]) -> None:
        self.schema = schema
        self.event_ids = event_ids

    def invoke(self, _messages: list[BaseMessage]) -> Any:
        return self.schema(intent="event_management", follow_up_questions=["Register me"], event_ids=self.event_ids)


class PickingLLM(FakeLLM):
    def __init__(self, replies: list[AIMessage], event_ids: list[int]) -> None:
        super().__init__(replies)
        self.event_ids = event_ids

    def with_structured_output(self, schema: type) -> PickingStructuredLLM:
        return PickingStructuredLLM(schema, self.event_ids)


def test_reply_shows_cards_for_the_events_it_names(
    monkeypatch: pytest.MonkeyPatch, agent_db: Session, alice: User, workshop: Event
) -> None:
    import agent.nodes as agent_nodes

    # 999999 was never returned by a tool, so it must not become a card.
    fake = PickingLLM(
        [tool_call("search_events", query="On-Device AI"), AIMessage(content="I found **one** workshop.")],
        event_ids=[workshop.id, 999999, workshop.id],
    )
    monkeypatch.setattr(agent_nodes, "get_llm", lambda: fake)

    result = agent_graph.run_agent_turn(f"test-{uuid.uuid4()}", "Find the mobile AI workshop", as_agent_user(alice))

    response = result["response"]
    assert [card["id"] for card in response.events] == [workshop.id]
    card = response.events[0]
    assert card["title"] == workshop.title
    assert {"image_url", "venue_name", "start_time", "available_seats", "status"} <= card.keys()
    assert response.follow_up_questions == ["Register me"]


def test_saved_chats_are_listed_and_opened_only_by_their_owner(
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
            AIMessage(content="There is one workshop."),
            AIMessage(content="It starts at 10 am."),
        ],
    )
    session_id = f"s-{uuid.uuid4()}"
    for message in ("Find the mobile AI workshop", "When does it start?"):
        reply = client.post(
            "/api/chat", json={"message": message, "session_id": session_id}, headers=auth_headers(alice)
        )
        assert reply.status_code == 200

    listed = client.get("/api/chat/sessions", headers=auth_headers(alice))
    opened = client.get(f"/api/chat/sessions/{session_id}", headers=auth_headers(alice))
    as_someone_else = client.get(f"/api/chat/sessions/{session_id}", headers=auth_headers(admin))
    logged_out = client.get("/api/chat/sessions")

    assert listed.status_code == 200
    (summary,) = listed.json()
    assert summary["session_id"] == session_id
    assert summary["title"] == "Find the mobile AI workshop"
    assert summary["message_count"] == 2

    assert opened.status_code == 200
    turns = opened.json()["turns"]
    assert [turn["message"] for turn in turns] == ["Find the mobile AI workshop", "When does it start?"]
    assert [turn["answer"] for turn in turns] == ["There is one workshop.", "It starts at 10 am."]
    assert [step["name"] for step in turns[0]["tool_calls"]] == ["search_events"]
    assert turns[0]["tool_calls"][0]["success"] is True
    assert turns[1]["tool_calls"] == []

    assert as_someone_else.status_code == 404
    assert client.get("/api/chat/sessions", headers=auth_headers(admin)).json() == []
    assert logged_out.status_code == 401


def test_the_agent_gets_the_earlier_turns_back_after_a_restart(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, agent_db: Session, alice: User
) -> None:
    fake = use_fake_llm(
        monkeypatch,
        [
            tool_call("list_my_registrations"),
            AIMessage(content="Hello Alice."),
            AIMessage(content="You said hi."),
        ],
    )
    session_id = f"s-{uuid.uuid4()}"
    client.post("/api/chat", json={"message": "hi", "session_id": session_id}, headers=auth_headers(alice))

    # A restart loses the agent's memory, which lives in the server process.
    agent_graph.get_agent_graph.cache_clear()
    try:
        client.post(
            "/api/chat", json={"message": "What did I say?", "session_id": session_id}, headers=auth_headers(alice)
        )
    finally:
        agent_graph.get_agent_graph.cache_clear()

    second_prompt = fake.prompts[2]
    humans = [m.content for m in second_prompt if isinstance(m, HumanMessage)]
    answers = [m.content for m in second_prompt if isinstance(m, AIMessage)]
    assert humans[0].endswith("To answer it the assistant ran: list_my_registrations]")
    assert humans[0].startswith("hi\n\n[Sent ")
    assert humans[1].startswith("What did I say?\n\n[Sent ")
    assert answers == ["Hello Alice."]


@pytest.fixture()
def small_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Allow two messages per attendee and one per visitor address."""
    settings = Settings(_env_file=None, chat_limit_per_user=2, chat_limit_per_guest=1, chat_limit_all_guests=50)
    monkeypatch.setattr(chat_limits, "get_settings", lambda: settings)
    chat_limits._guest_messages.clear()
    yield
    chat_limits._guest_messages.clear()


def test_an_attendee_is_stopped_after_the_limit_and_a_host_is_not(
    monkeypatch: pytest.MonkeyPatch,
    client: TestClient,
    agent_db: Session,
    alice: User,
    admin: User,
    small_limits: None,
) -> None:
    use_fake_llm(monkeypatch, [AIMessage(content=f"Answer {n}") for n in range(6)])

    sent = [client.post("/api/chat", json={"message": "hi"}, headers=auth_headers(alice)) for _ in range(3)]
    host = [client.post("/api/chat", json={"message": "hi"}, headers=auth_headers(admin)) for _ in range(3)]

    assert [reply.status_code for reply in sent] == [200, 200, 429]
    assert "2 messages to the assistant in the last 6 hours" in sent[2].json()["detail"]
    assert int(sent[2].headers["Retry-After"]) > 0
    assert [reply.status_code for reply in host] == [200, 200, 200]


def test_a_visitor_is_limited_by_address(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, agent_db: Session, small_limits: None
) -> None:
    use_fake_llm(monkeypatch, [AIMessage(content="Hello."), AIMessage(content="Again.")])

    first = client.post("/api/chat", json={"message": "hi"})
    second = client.post("/api/chat", json={"message": "hi again"})

    assert first.status_code == 200
    assert second.status_code == 429
    assert "You can send more after" in second.json()["detail"]
