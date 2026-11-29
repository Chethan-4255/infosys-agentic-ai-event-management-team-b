# Agentic AI Developer Onboarding & Contribution Guide

> **Module Role**: Agentic AI Engineering (LangGraph, Groq LLM, Multi-Turn StateGraph, Tool Binding, Structured Output)
> **Repository**: `infosys-agentic-ai-event-management-team-b`
> **Target Directory**: `backend/agent/` and `backend/tools/`
> **Status**: **Fully Implemented Baseline** (LangGraph workflow, 9 tools, structured response node, and memory checkpointer are operational; prompt refinement, guardrails, and new agent tools ongoing)

---

## A. Module Overview

The Agentic AI module implements a stateful, tool-calling multi-agent graph powered by **LangGraph** (`langgraph>=0.2.50`) and **Groq LLM** (`llama-3.3-70b-versatile` or `qwen/qwen3.8-27b` via `langchain-groq`). It acts as an autonomous assistant capable of orchestrating event operations, detecting venue schedule overlaps, registering participants, answering policy queries via RAG, and returning structured data payloads.

```mermaid
graph TD
    Start([User Request]) --> AgentNode[agent_node: Groq LLM Reasoning]
    AgentNode --> RouteCondition{route_after_agent}
    RouteCondition -->|tool_calls present| ToolNode[tool_node: Execute Tools]
    RouteCondition -->|no tool_calls / text| FormatNode[format_output_node: Structured Output]
    RouteCondition -->|error in state| ErrorNode[error_handler_node: Safe Fallback]
    ToolNode --> AgentNode
    FormatNode --> EndState([AgentResponse Return])
    ErrorNode --> EndState
```

### Key Components & Capabilities
1. **Stateful Graph Architecture**: Defined in `backend/agent/graph.py` using `StateGraph(AgentState)`. Persisted per session using `MemorySaver` keyed on `session_id` (`thread_id`).
2. **Four Specialized Nodes**:
   - `agent_node`: Injects system prompts, binds the 9 operational tools to the Groq LLM, and produces reasoning or tool invocation calls.
   - `tool_node`: Safely executes tool calls, parses JSON inputs/outputs, captures execution timing, and wraps tool exceptions into structured responses without crashing the agent.
   - `format_output_node`: Synthesizes final responses into a validated `AgentResponse` Pydantic model with classified intent, citations, structured data, and follow-up suggestions.
   - `error_handler_node`: Safe fallback node ensuring that internal failures or LLM timeouts produce user-friendly error explanations rather than unhandled server exceptions.
3. **9 LangChain `@tool` Functions**:
   - Event Management: `search_events`, `create_event`, `update_event`, `cancel_event`, `get_event_details`
   - Venue Logistics: `check_venue_availability`
   - Attendee Operations: `register_participant`, `cancel_registration`
   - Policy Retrieval: `search_event_knowledge`

> [!NOTE]
> While the agent baseline is fully implemented, prompt tuning, additional specialized tools (e.g., budget calculations, conflict auto-resolution), and agent guardrails are active areas of development. The system is **not production-ready**.

---

## B. Folder Ownership & Monorepo Boundaries

As the Agentic AI developer, you have full ownership of `backend/agent/` and `backend/tools/`.

```text
backend/
â”œâ”€â”€ agent/                                 # [PRIMARY OWNERSHIP] LangGraph Core
â”‚   â”œâ”€â”€ __init__.py
â”‚   â”œâ”€â”€ graph.py                           # StateGraph assembly, routing edges, run_agent_turn()
â”‚   â”œâ”€â”€ nodes.py                           # agent_node, tool_node, format_output_node, error_handler_node
â”‚   â”œâ”€â”€ prompts.py                         # SYSTEM_PROMPT and STRUCTURED_OUTPUT_PROMPT
â”‚   â””â”€â”€ state.py                           # AgentState (TypedDict) and AgentResponse (Pydantic)
â”œâ”€â”€ tools/                                 # [PRIMARY OWNERSHIP] LangChain Tool Definitions
â”‚   â”œâ”€â”€ __init__.py
â”‚   â”œâ”€â”€ event_tools.py                     # search, create, update, cancel, get_event_details
â”‚   â”œâ”€â”€ registration_tools.py              # register_participant, cancel_registration
â”‚   â””â”€â”€ venue_tools.py                     # check_venue_availability
â”œâ”€â”€ rag/                                   # [COLLABORATION WITH RAG DEV]
â”‚   â””â”€â”€ knowledge.py                       # search_event_knowledge tool implementation
â”œâ”€â”€ database/                              # [CONSUMED BY TOOLS]
â”‚   â””â”€â”€ db.py                              # get_db_connection() and conflict helpers
â”œâ”€â”€ api/                                   # [CONSUMER]
â”‚   â””â”€â”€ chat.py                            # Exposes POST /api/chat which calls run_agent_turn()
```

---

## C. Prerequisites

Before developing agent components, ensure you understand:
1. **LangGraph Concepts**:
   - `StateGraph` and state channels.
   - Nodes (functions taking `state` and returning partial state updates).
   - Conditional edges (`add_conditional_edges`) and dynamic routing.
   - `MemorySaver` checkpointer and thread-based conversation isolation (`configurable: {"thread_id": session_id}`).
2. **LangChain Tool Calling**:
   - `@tool` decorator with Pydantic `args_schema` validation.
   - `AIMessage.tool_calls` structure and returning `ToolMessage` instances.
3. **Groq LLM & API**:
   - High-throughput inference via `ChatGroq`.
   - Function-calling capabilities of `llama-3.3-70b-versatile`.
4. **Pydantic v2**: Strict typing of outputs, literal enums, and nested validation.

---

## D. Initial Setup

### 1. Environment Activation
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\backend
.venv\Scripts\Activate.ps1
```

### 2. Configure Groq API Credentials
Ensure your `backend/.env` contains your active Groq API key:
```ini
GROQ_API_KEY=gsk_your_actual_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile
```

> [!CAUTION]
> Never commit `.env` or hardcode your `GROQ_API_KEY` into any python source file. Always load it via `os.getenv("GROQ_API_KEY")`.

### 3. Verify Agent Startup
Run the server to confirm graph compilation and Groq connectivity:
```powershell
uvicorn api.chat:app --reload
```
Look for the startup log:
```text
INFO: Compiled LangGraph agent workflow with MemorySaver checkpointer
INFO: AI Event Management Agent API is ready
```

---

## E. Development Workflow

### 1. Adding a New Tool
To add a new tool (e.g., `calculate_event_budget`):
1. **Define the Tool in `backend/tools/`**:
   ```python
   # backend/tools/event_tools.py
   from langchain_core.tools import tool
   from pydantic import BaseModel, Field

   class BudgetCalcInput(BaseModel):
       venue_id: int = Field(..., description="Target venue ID.")
       duration_hours: float = Field(..., gt=0, description="Duration of event in hours.")
       attendee_count: int = Field(..., gt=0, description="Estimated attendee count.")

   @tool(args_schema=BudgetCalcInput)
   def calculate_event_budget(venue_id: int, duration_hours: float, attendee_count: int) -> dict[str, Any]:
       """Calculate estimated venue and catering cost for an event."""
       # Tool execution logic querying database.db
       return {"success": True, "data": {"estimated_total": 1250.0}}
   ```
2. **Register the Tool in `backend/agent/nodes.py`**:
   - Import the tool.
   - Add it to `ALL_TOOLS = [...]`.
   - Update `_infer_intent` in `nodes.py` if a new intent category is required.
3. **Test the Tool in Isolation**:
   ```python
   result = calculate_event_budget.invoke({"venue_id": 1, "duration_hours": 4.0, "attendee_count": 50})
   assert result["success"] is True
   ```

### 2. Modifying System & Output Prompts
Prompts live in `backend/agent/prompts.py`:
- `build_system_prompt()`: Controls the agent's persona, tool usage discipline, conflict checking rules, and citation requirements.
- `STRUCTURED_OUTPUT_PROMPT`: Instructs the secondary LLM synthesis pass to format results into clean JSON adhering to `_FormattedSummary`.

### 3. State Schema & Models (`backend/agent/state.py`)
- **`AgentState` (TypedDict)**:
  ```python
  class AgentState(TypedDict):
      messages: Annotated[list[BaseMessage], add_messages]
      session_id: str
      structured_output: AgentResponse | None
      error: str | None
      execution_trace: list[dict[str, Any]]
  ```
- **`AgentResponse` (Pydantic Model)**:
  ```python
  class AgentResponse(BaseModel):
      answer: str
      intent: Literal[
          "event_management", "venue_check", "registration",
          "rag_qa", "general", "clarification", "error"
      ]
      actions_taken: list[str]
      data: dict[str, Any] | list[Any] | None
      sources: list[str]
      follow_up_questions: list[str]
  ```

---

## F. Architecture & Integration Guidelines

### 1. Invocation via `run_agent_turn`
The primary external interface to the agent is `run_agent_turn(session_id, user_message)` in `backend/agent/graph.py`:
```python
from agent.graph import run_agent_turn

turn_result = run_agent_turn(
    session_id="session-user-123",
    user_message="Schedule a workshop in Innovation Hub next Monday from 10:00 to 12:00"
)
response = turn_result["response"]        # AgentResponse instance
logs = turn_result["execution_logs"]       # Node duration & tool execution traces
```

### 2. Tool Integration with Lower Layers
- **Database Access**: Tools must import `get_db_connection` from `database.db`. Tools should not execute unmanaged raw connections.
- **RAG Access**: Knowledge search is encapsulated in `search_event_knowledge` tool from `rag.knowledge`.
- **Execution Tracing**: Every tool invocation and node transition records its latency in `state["execution_trace"]`.

---

## G. Testing

### 1. Unit Testing Tools (Offline / Without LLM)
All tool functions can be tested directly using `.invoke()` without making external Groq API calls:
```powershell
pytest -v tests/test_tools.py -k "test_create or test_venue or test_register"
```

### 2. Testing the Compiled Agent Graph (Online / With Groq API)
When testing full conversational turns through `run_agent_turn`, ensure `GROQ_API_KEY` is present in your environment:
```python
def test_agent_graph_execution():
    result = run_agent_turn(session_id="test-session", user_message="What events are scheduled?")
    assert result["response"].intent in ["event_management", "general"]
    assert len(result["execution_logs"]) > 0
```

---

## H. Git Contribution Workflow

### 1. Branch Naming Convention
- `feature/agentic-prompt-engineering`
- `feature/agentic-budget-tool`
- `feature/agentic-guardrails`
- `feature/agentic-evaluation`

### 2. Commit Message Standards
- `feat(agent): implement calculate_budget tool for venue estimations`
- `fix(agent): prevent infinite loop in conditional tool routing`
- `prompt(agent): refine system prompt for venue conflict explanations`
- `test(agent): add test cases for multi-turn session persistence`

### 3. Pull Request Requirements
- Attach agent reasoning logs for at least 3 test turns showing tool calling behavior.
- Document any prompt modifications with before/after comparison examples.

---

## I. Agentic AI Completion Checklist

- [ ] Verify `GROQ_API_KEY` works with `llama-3.3-70b-versatile`.
- [ ] Test multi-turn conversational memory with consecutive turns under the same `session_id`.
- [ ] Verify tool error trapping: pass invalid dates or capacities and ensure `tool_node` does not crash.
- [ ] Enhance system prompt with explicit guidelines on time zones and date normalization.
- [ ] Implement follow-up question generation for ambiguous queries.
- [ ] Add unit tests verifying fallback formatting when LLM structured output parsing fails.
- [ ] Ensure all 11 existing unit tests in `tests/test_tools.py` pass.
