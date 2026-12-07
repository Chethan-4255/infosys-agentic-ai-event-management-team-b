"""LangGraph node implementations for Groq LLM reasoning, tool execution, and structured output."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Literal

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from pydantic import BaseModel, Field

from agent.context import AgentUser, agent_user_context
from agent.prompts import STRUCTURED_OUTPUT_PROMPT, build_system_prompt
from agent.state import AgentResponse, AgentState, ToolCallRecord
from database.session import session_scope
from models import Event
from observability.logger import get_logger
from rag.knowledge import search_event_knowledge
from tools.event_tools import (
    cancel_event,
    create_event,
    get_event_details,
    search_events,
    update_event,
)
from tools.serializers import event_to_dict
from tools.registration_tools import (
    cancel_registration,
    list_my_registrations,
    register_participant,
)
from tools.venue_tools import (
    check_venue_availability,
    create_venue,
    list_venues,
    update_venue,
)

logger = get_logger("agent.nodes")

DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
ANTHROPIC_MAX_TOKENS = 16000

ALL_TOOLS = [
    search_events,
    create_event,
    update_event,
    cancel_event,
    get_event_details,
    list_venues,
    check_venue_availability,
    create_venue,
    update_venue,
    register_participant,
    cancel_registration,
    list_my_registrations,
    search_event_knowledge,
]
TOOLS_BY_NAME = {tool_item.name: tool_item for tool_item in ALL_TOOLS}


class _FormattedSummary(BaseModel):
    """Structured summary schema without free-form dict fields."""

    answer: str = Field(
        default="",
        description="Leave this empty. The assistant's own reply is sent to the user as written.",
    )
    intent: Literal[
        "event_management",
        "venue_check",
        "registration",
        "rag_qa",
        "general",
        "clarification",
        "error",
    ] = Field(..., description="Primary classified intent.")
    follow_up_questions: list[str] = Field(
        default_factory=list,
        description="0 to 3 helpful follow-up suggestions or clarification prompts.",
    )
    event_ids: list[int] = Field(
        default_factory=list,
        description="IDs of the events the reply is about, in the order it names them.",
    )


# The chat shows at most this many event cards under one reply.
MAX_EVENT_CARDS = 6


def get_llm() -> ChatGroq:
    """Create a configured ChatGroq client."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured. Set it in your .env file or environment."
        )
    model_name = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    return ChatGroq(
        model=model_name,
        api_key=api_key,
        temperature=0.1,
    )

def get_openai_llm():
    """Create a configured ChatOpenAI client."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    return ChatOpenAI(
        model=model_name,
        api_key=api_key,
        temperature=0.1,
    )


def get_anthropic_llm(model_name: str | None = None):
    """Create a configured ChatAnthropic client, for ANTHROPIC_MODEL unless a model is given."""
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not configured.")

    model_name = (model_name or os.getenv("ANTHROPIC_MODEL", "")).strip()
    if not model_name:
        raise RuntimeError("ANTHROPIC_MODEL is not configured.")

    # No temperature here: the current Claude models reject a custom value.
    # max_tokens is set because the library's default is the model's full output
    # limit, which the SDK only allows on streaming requests.
    return ChatAnthropic(
        model=model_name,
        api_key=api_key,
        max_tokens=ANTHROPIC_MAX_TOKENS,
    )

def get_provider_llm():
    """Return the LLM configured by LLM_PROVIDER."""
    provider = os.getenv("LLM_PROVIDER", "groq").strip().lower()

    if provider == "groq":
        return get_llm()
    elif provider == "openai":
        return get_openai_llm()
    elif provider == "anthropic":
        return get_anthropic_llm()
    else:
        raise ValueError(
            f"Unsupported LLM provider: {provider}. "
            "Choose groq, openai, or anthropic."
        )


def _small_anthropic_llm(llm: ChatAnthropic) -> ChatAnthropic:
    """Return the ANTHROPIC_SMALL_MODEL client, or ``llm`` itself when none is set."""
    small_model = os.getenv("ANTHROPIC_SMALL_MODEL", "").strip()
    if small_model and small_model != llm.model:
        return get_anthropic_llm(small_model)
    return llm


def get_agent_llm(user: AgentUser | None):
    """Return the LLM that runs the tool-calling loop for this user.

    With Anthropic and ANTHROPIC_SMALL_MODEL set, guests and attendees get the
    small model: they search, register and ask about policies, and anyone can
    open the chat without logging in. Hosts get ANTHROPIC_MODEL, because they
    create and change events and a mistake there costs more. A conversation
    belongs to one user, so it stays on one model from start to end.
    """
    llm = get_provider_llm()
    if isinstance(llm, ChatAnthropic) and not (user and user.is_admin):
        return _small_anthropic_llm(llm)
    return llm


def get_structured_llm(schema: type[BaseModel]):
    """Return the configured LLM set up to answer in the shape of ``schema``.

    This step only labels an answer that is already written, so with Anthropic it
    runs on the small model when ANTHROPIC_SMALL_MODEL is set.
    """
    llm = get_provider_llm()
    if isinstance(llm, ChatAnthropic):
        llm = _small_anthropic_llm(llm)
        # LangChain's default forces a tool call, which the current Claude models
        # refuse. json_schema uses Claude's own structured output instead.
        return llm.with_structured_output(schema, method="json_schema")
    return llm.with_structured_output(schema)


def _extract_text(content: Any) -> str:
    """Normalize LangChain AIMessage content (string or block list) to plain text."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "\n".join(p for p in parts if p).strip()
    return str(content or "").strip()


def _event_ids_in(value: Any, found: set[int]) -> None:
    """Collect every event ID that appears in a tool's arguments or result."""
    if isinstance(value, dict):
        event_id = value.get("event_id")
        if isinstance(event_id, int):
            found.add(event_id)
        # An event row has an id, a title and a venue.
        if isinstance(value.get("id"), int) and "title" in value and "venue_id" in value:
            found.add(value["id"])
        for item in value.values():
            _event_ids_in(item, found)
    elif isinstance(value, list):
        for item in value:
            _event_ids_in(item, found)


def _load_event_cards(chosen: list[int], allowed: set[int]) -> list[dict[str, Any]]:
    """Return the chosen events as they are now in the database, for the chat's cards.

    Only events that this turn's tools actually returned are shown, so an ID the
    model made up never becomes a card.
    """
    wanted: list[int] = []
    for event_id in chosen:
        if event_id in allowed and event_id not in wanted:
            wanted.append(event_id)
    if not wanted:
        return []
    cards: list[dict[str, Any]] = []
    try:
        with session_scope() as session:
            for event_id in wanted[:MAX_EVENT_CARDS]:
                event = session.get(Event, event_id)
                if event is not None:
                    cards.append(event_to_dict(event))
    except Exception as exc:
        logger.warning("Could not load the event cards: %s", exc)
        return []
    return cards


def _current_turn_messages(messages: list[BaseMessage]) -> list[BaseMessage]:
    """Slice messages starting from the most recent HumanMessage."""
    for idx in range(len(messages) - 1, -1, -1):
        if isinstance(messages[idx], HumanMessage):
            return messages[idx:]
    return messages


def _infer_intent(actions_taken: list[str], answer: str) -> Literal[
    "event_management",
    "venue_check",
    "registration",
    "rag_qa",
    "general",
    "clarification",
    "error",
]:
    """Fallback intent classification based on executed tools."""
    if not actions_taken:
        return "clarification" if "?" in answer else "general"
    last_action = actions_taken[-1]
    if last_action in {"search_events", "create_event", "update_event", "cancel_event", "get_event_details"}:
        return "event_management"
    if last_action in {"list_venues", "check_venue_availability", "create_venue", "update_venue"}:
        return "venue_check"
    if last_action in {"register_participant", "cancel_registration", "list_my_registrations"}:
        return "registration"
    if last_action == "search_event_knowledge":
        return "rag_qa"
    return "general"


def _build_tool_call_records(
    turn_messages: list[BaseMessage], trace: list[dict[str, Any]]
) -> list[ToolCallRecord]:
    """List every tool call of this turn in the order it ran, repeats included.

    The arguments come from the LLM message that asked for the call and the duration
    from the tool node's trace entry. Both are matched to the result by tool call ID.
    """
    arguments_by_id: dict[str, list[dict[str, Any]]] = {}
    for msg in turn_messages:
        if isinstance(msg, AIMessage):
            for call in msg.tool_calls or []:
                arguments_by_id.setdefault(call.get("id") or "", []).append(call.get("args") or {})

    durations_by_id: dict[str, list[float | None]] = {}
    for step in trace:
        if step.get("node") == "tools":
            durations_by_id.setdefault(step.get("tool_call_id") or "", []).append(
                step.get("duration_ms")
            )

    records: list[ToolCallRecord] = []
    for msg in turn_messages:
        if not isinstance(msg, ToolMessage):
            continue
        try:
            parsed = json.loads(msg.content) if isinstance(msg.content, str) else msg.content
        except json.JSONDecodeError:
            parsed = {"raw": msg.content}
        if not isinstance(parsed, dict):
            parsed = {"data": parsed}

        call_id = msg.tool_call_id or ""
        # IDs are normally unique. If the LLM repeats one, the calls are paired in order.
        arguments = arguments_by_id.get(call_id) or []
        durations = durations_by_id.get(call_id) or []
        success = bool(parsed.get("success", True))
        error = parsed.get("error")
        result = parsed.get("data")
        records.append(
            ToolCallRecord(
                id=call_id,
                name=msg.name or "",
                arguments=arguments.pop(0) if arguments else {},
                success=success,
                error=None if success or error is None else str(error),
                result=result if isinstance(result, (dict, list)) else None,
                duration_ms=durations.pop(0) if durations else None,
            )
        )
    return records


def agent_node(state: AgentState) -> dict[str, Any]:
    """Invoke Groq LLM with bound event, venue, registration, and RAG tools."""
    start = time.perf_counter()
    trace = list(state.get("execution_trace") or [])
    try:
        acting_user = AgentUser.from_dict(state.get("user"))
        base_llm = get_agent_llm(acting_user)
        model_name = getattr(base_llm, "model", None) or getattr(base_llm, "model_name", None)
        llm = base_llm.bind_tools(ALL_TOOLS)
        prompt_messages: list[BaseMessage] = [
            SystemMessage(content=build_system_prompt(acting_user)),
            *state["messages"],
        ]
        response = llm.invoke(prompt_messages)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        tool_calls = [tc.get("name") for tc in getattr(response, "tool_calls", []) or []]

        trace.append(
            {
                "node": "agent",
                "status": "completed",
                "duration_ms": duration_ms,
                "tool_calls": tool_calls,
            }
        )
        logger.info(
            "agent_node completed in %.2fms (model=%s, tool_calls=%s)",
            duration_ms,
            model_name,
            tool_calls,
        )
        return {"messages": [response], "execution_trace": trace, "error": None}
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        trace.append(
            {
                "node": "agent",
                "status": "error",
                "duration_ms": duration_ms,
                "error": str(exc),
            }
        )
        logger.exception("agent_node failed after %.2fms", duration_ms)
        return {"error": str(exc), "execution_trace": trace}


def tool_node(state: AgentState) -> dict[str, Any]:
    """Execute requested tool calls with structured error catching and execution tracing."""
    trace = list(state.get("execution_trace") or [])
    last_message = state["messages"][-1]
    tool_calls = getattr(last_message, "tool_calls", []) or []
    tool_messages: list[ToolMessage] = []
    # Tools act on behalf of the logged-in user who sent the chat message.
    acting_user = AgentUser.from_dict(state.get("user"))

    for call in tool_calls:
        tool_name = call.get("name", "")
        tool_args = call.get("args") or {}
        tool_call_id = call.get("id", "")
        start = time.perf_counter()

        target_tool = TOOLS_BY_NAME.get(tool_name)
        if target_tool is None:
            result: dict[str, Any] = {
                "success": False,
                "error": f"Unknown tool '{tool_name}'.",
            }
        else:
            try:
                with agent_user_context(acting_user):
                    raw_result = target_tool.invoke(tool_args)
                result = raw_result if isinstance(raw_result, dict) else {"success": True, "data": raw_result}
            except Exception as exc:
                logger.exception("Tool '%s' raised validation/runtime error", tool_name)
                result = {"success": False, "error": str(exc)}

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        trace.append(
            {
                "node": "tools",
                "tool": tool_name,
                # Lets format_output match this step to the tool call it belongs to.
                "tool_call_id": tool_call_id,
                "success": bool(result.get("success", True)),
                "duration_ms": duration_ms,
            }
        )
        tool_messages.append(
            ToolMessage(
                content=json.dumps(result, default=str),
                name=tool_name,
                tool_call_id=tool_call_id,
            )
        )

    return {"messages": tool_messages, "execution_trace": trace}


def format_output_node(state: AgentState) -> dict[str, Any]:
    """Produce the final validated AgentResponse combining LLM synthesis and observed tool data."""
    start = time.perf_counter()
    trace = list(state.get("execution_trace") or [])
    turn_messages = _current_turn_messages(state["messages"])

    actions_taken: list[str] = []
    tool_results: list[dict[str, Any]] = []
    sources: list[str] = []
    last_ai_text = ""

    for msg in turn_messages:
        if isinstance(msg, AIMessage):
            text = _extract_text(msg.content)
            if text:
                last_ai_text = text
        elif isinstance(msg, ToolMessage):
            if msg.name and msg.name not in actions_taken:
                actions_taken.append(msg.name)
            try:
                parsed = json.loads(msg.content) if isinstance(msg.content, str) else msg.content
            except json.JSONDecodeError:
                parsed = {"raw": msg.content}

            if isinstance(parsed, dict):
                tool_results.append({"tool": msg.name, **parsed})
                data_block = parsed.get("data")
                if msg.name == "search_event_knowledge" and isinstance(data_block, dict):
                    for src in data_block.get("sources", []) or []:
                        if src not in sources:
                            sources.append(str(src))

    tool_call_records = _build_tool_call_records(turn_messages, trace)
    seen_event_ids: set[int] = set()
    for record in tool_call_records:
        if record.success:
            _event_ids_in(record.arguments, seen_event_ids)
            _event_ids_in(record.result, seen_event_ids)

    structured_data: dict[str, Any] | list[Any] | None = None
    if len(tool_results) == 1:
        structured_data = tool_results[0].get("data")
    elif len(tool_results) > 1:
        structured_data = [
            {"tool": item.get("tool"), "success": item.get("success"), "data": item.get("data")}
            for item in tool_results
        ]

    try:
        structured_llm = get_structured_llm(_FormattedSummary)
        summary = structured_llm.invoke(
            [
                SystemMessage(content=STRUCTURED_OUTPUT_PROMPT),
                HumanMessage(
                    content=json.dumps(
                        {
                            "assistant_answer": last_ai_text,
                            "actions_taken": actions_taken,
                            "sources": sources,
                            "tool_results_summary": tool_results,
                        },
                        default=str,
                    )
                ),
            ]
        )
        agent_response = AgentResponse(
            # The agent's own words are the answer. This step only adds the intent
            # and the follow-up suggestions, so it cannot change what was said.
            answer=last_ai_text or summary.answer or "Completed your request.",
            intent=summary.intent,
            actions_taken=actions_taken,
            data=structured_data,
            sources=sources,
            follow_up_questions=summary.follow_up_questions[:3],
            tool_calls=tool_call_records,
            events=_load_event_cards(summary.event_ids, seen_event_ids),
        )
    except Exception as exc:
        logger.warning("Structured output formatting fell back to deterministic builder: %s", exc)
        agent_response = AgentResponse(
            answer=last_ai_text or "Completed your request.",
            intent=_infer_intent(actions_taken, last_ai_text),
            actions_taken=actions_taken,
            data=structured_data,
            sources=sources,
            follow_up_questions=[],
            tool_calls=tool_call_records,
        )

    duration_ms = round((time.perf_counter() - start) * 1000, 2)
    trace.append(
        {
            "node": "format_output",
            "status": "completed",
            "duration_ms": duration_ms,
        }
    )
    return {"structured_output": agent_response, "execution_trace": trace}


def error_handler_node(state: AgentState) -> dict[str, Any]:
    """Convert unhandled agent errors into a safe, structured error response."""
    error_msg = state.get("error") or "An unexpected error occurred while processing your request."
    trace = list(state.get("execution_trace") or [])
    trace.append({"node": "error_handler", "status": "handled", "error": error_msg})
    logger.error("Handled agent error: %s", error_msg)

    response = AgentResponse(
        answer=f"Unable to complete your request due to an internal error: {error_msg}",
        intent="error",
        actions_taken=[],
        data=None,
        sources=[],
        follow_up_questions=["Please verify your configuration or rephrase your request."],
        tool_calls=[],
    )
    return {
        "messages": [AIMessage(content=response.answer)],
        "structured_output": response,
        "execution_trace": trace,
    }
