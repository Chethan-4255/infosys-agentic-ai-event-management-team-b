"""Agent state and structured output Pydantic models."""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field


class ToolCallRecord(BaseModel):
    """One tool the agent ran during a turn, so the chat UI can show each step."""

    id: str = Field(..., description="The tool call ID the LLM gave this call.")
    name: str = Field(..., description="Name of the tool that ran.")
    arguments: dict[str, Any] = Field(
        default_factory=dict,
        description="The arguments the LLM passed to the tool.",
    )
    success: bool = Field(..., description="False when the tool reported an error.")
    error: str | None = Field(
        default=None,
        description="The tool's error message. Empty when it succeeded.",
    )
    result: dict[str, Any] | list[Any] | None = Field(
        default=None,
        description="The `data` block of the tool's result, if it returned one.",
    )
    duration_ms: float | None = Field(
        default=None,
        description="How long the tool took to run, in milliseconds.",
    )


class AgentResponse(BaseModel):
    """Structured output returned by the AI Event Management Agent."""

    answer: str = Field(
        ...,
        description="Clear, concise natural-language response grounded in observed tool and RAG results.",
    )
    intent: Literal[
        "event_management",
        "venue_check",
        "registration",
        "rag_qa",
        "general",
        "clarification",
        "error",
    ] = Field(
        ...,
        description="Primary classified intent of the user's request.",
    )
    actions_taken: list[str] = Field(
        default_factory=list,
        description="Names of tools or knowledge-base actions executed during this turn.",
    )
    data: dict[str, Any] | list[Any] | None = Field(
        default=None,
        description="Optional structured payload returned from tools (event, availability, registration, etc.).",
    )
    sources: list[str] = Field(
        default_factory=list,
        description="Knowledge base source filenames cited when answering policy/FAQ questions.",
    )
    follow_up_questions: list[str] = Field(
        default_factory=list,
        description="Helpful next questions or missing parameters requested from the user.",
    )
    tool_calls: list[ToolCallRecord] = Field(
        default_factory=list,
        description="Every tool call of this turn in the order it ran, repeats included.",
    )
    events: list[dict[str, Any]] = Field(
        default_factory=list,
        description=(
            "The events the answer is about, in the order it names them, read fresh from "
            "the database. The chat shows them as cards."
        ),
    )


class AgentState(TypedDict):
    """LangGraph conversation and execution state."""

    messages: Annotated[list[BaseMessage], add_messages]
    session_id: str
    # The logged-in user as a plain dict (see agent.context.AgentUser), or None.
    user: dict[str, Any] | None
    structured_output: AgentResponse | None
    error: str | None
    execution_trace: list[dict[str, Any]]
