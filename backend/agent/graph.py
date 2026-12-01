"""LangGraph workflow definition and stateful checkpointer runner."""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from agent.context import AgentUser
from agent.nodes import agent_node, error_handler_node, format_output_node, tool_node
from agent.state import AgentResponse, AgentState
from observability.logger import get_logger, log_execution

logger = get_logger("agent.graph")


def route_after_agent(
    state: AgentState,
) -> Literal["tools", "format_output", "error_handler"]:
    """Route execution after the reasoning node based on errors or pending tool calls."""
    if state.get("error"):
        return "error_handler"

    messages = state.get("messages") or []
    if not messages:
        return "format_output"

    last_message = messages[-1]
    if getattr(last_message, "tool_calls", None):
        return "tools"
    return "format_output"


@lru_cache(maxsize=1)
def get_agent_graph():
    """Build and compile the stateful LangGraph agent workflow."""
    workflow = StateGraph(AgentState)

    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)
    workflow.add_node("format_output", format_output_node)
    workflow.add_node("error_handler", error_handler_node)

    workflow.set_entry_point("agent")
    workflow.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "format_output": "format_output",
            "error_handler": "error_handler",
        },
    )
    workflow.add_edge("tools", "agent")
    workflow.add_edge("format_output", END)
    workflow.add_edge("error_handler", END)

    checkpointer = MemorySaver()
    compiled = workflow.compile(checkpointer=checkpointer)
    logger.info("Compiled LangGraph agent workflow with MemorySaver checkpointer")
    return compiled


def run_agent_turn(
    session_id: str,
    user_message: str,
    user: AgentUser | None = None,
) -> dict[str, Any]:
    """Execute one conversation turn for a session and return response + trace.

    ``user`` is the logged-in user. Tools act on their behalf, and tools that
    change data refuse to run when it is missing.
    """
    with log_execution(logger, "graph.run_agent_turn", session_id=session_id):
        graph = get_agent_graph()
        config = {"configurable": {"thread_id": session_id}}
        initial_input: AgentState = {
            "messages": [HumanMessage(content=user_message)],
            "session_id": session_id,
            "user": user.to_dict() if user else None,
            "structured_output": None,
            "error": None,
            "execution_trace": [],
        }
        final_state = graph.invoke(initial_input, config=config)

        structured = final_state.get("structured_output")
        if structured is None:
            structured = AgentResponse(
                answer="No response was produced by the agent.",
                intent="error",
            )
        return {
            "response": structured,
            "execution_logs": final_state.get("execution_trace", []),
        }
