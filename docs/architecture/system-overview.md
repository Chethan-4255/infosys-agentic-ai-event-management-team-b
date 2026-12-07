# 🏛️ System Architecture Overview

This document provides a comprehensive technical overview of the **Smart Event Management System** architecture, detailing the end-to-end request lifecycle, the LangGraph agent state machine, and the architectural layering of system modules.

> [!NOTE]
> This platform is currently an intern development prototype created under the **Infosys Springboard AI Internship Program (Team B)**.

---

## 1. High-Level Request Flow

The system operates as a decoupled client-server architecture. The user interacts through the Next.js 16 web application, which dispatches requests to the FastAPI backend. The backend coordinates stateful AI reasoning, relational database operations, and vector retrieval.

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Admin
    participant FE as Next.js 16 Frontend
    participant API as FastAPI Server
    participant LG as LangGraph Workflow
    participant Groq as Groq Cloud (LLM)
    participant Tools as Action Tools
    participant DB as PostgreSQL Database
    participant RAG as Knowledge Base (PostgreSQL + pgvector)

    User->>FE: Enter natural-language request (e.g., "Book T-Hub Innovation Hall")
    FE->>API: POST /api/chat { message, session_id }
    API->>LG: run_agent_turn(session_id, user_message)
    LG->>Groq: Prompt + Tools Schema + Chat History
    Groq-->>LG: Tool Call: check_venue_availability(...)
    LG->>Tools: Invoke check_venue_availability
    Tools->>DB: Query venues & active overlapping events
    DB-->>Tools: Available = True
    Tools-->>LG: Tool Result JSON
    LG->>Groq: Feed Tool Result to LLM
    Groq-->>LG: Tool Call: create_event(...)
    LG->>Tools: Invoke create_event (with BEGIN IMMEDIATE)
    Tools->>DB: INSERT INTO events (...)
    DB-->>Tools: Event ID 4 Created
    Tools-->>LG: Creation Confirmation JSON
    LG->>Groq: Generate final user summary
    Groq-->>LG: Natural-language response text
    LG->>LG: format_output_node (validate AgentResponse)
    LG-->>API: { session_id, response, execution_logs, timestamp }
    API-->>FE: HTTP 200 OK (Structured JSON)
    FE-->>User: Render conversational card & event confirmation
```

---

## 2. LangGraph Agent State Machine

The conversational intelligence core is implemented using **LangGraph StateGraph**. It features dynamic conditional routing, multi-turn state preservation via `MemorySaver`, and strict structured response synthesis.

```mermaid
stateDiagram-v2
    [*] --> agent: Start Turn (HumanMessage)

    state agent {
        [*] --> LLM_Inference
        LLM_Inference --> EvaluateToolCalls
    }

    state route_after_agent <<choice>>
    agent --> route_after_agent: Check pending tool calls or errors

    route_after_agent --> tools: Has Tool Calls
    route_after_agent --> format_output: No Tool Calls / Completed
    route_after_agent --> error_handler: Exception / Error in State

    state tools {
        [*] --> ExecuteToolsSequentially
        ExecuteToolsSequentially --> FormatToolMessages
    }
    tools --> agent: Tool Results appended to messages

    state format_output {
        [*] --> ExtractTurnData
        ExtractTurnData --> SynthesizeStructuredResponse
    }
    format_output --> [*]: AgentResponse Produced

    state error_handler {
        [*] --> BuildSafeErrorPayload
    }
    error_handler --> [*]: Safe Error AgentResponse
```

### State Machine Node Descriptions

1. **`agent` (LLM Reasoning Node)**:
   - Evaluates the system prompt, conversational history (restored by `MemorySaver`), and the 9 bound tools.
   - Invokes Groq LPU inference (`llama-3.3-70b-versatile` or configured model).
   - Generates either natural-language text or tool execution requests (`AIMessage.tool_calls`).

2. **`tools` (Execution Node)**:
   - Iterates through the requested tool calls.
   - Dispatches execution to the corresponding tool handler (`event_tools`, `venue_tools`, `registration_tools`, or `rag.knowledge`).
   - Traps runtime or validation exceptions and returns them as structured error payloads rather than crashing the workflow.
   - Records execution latency and success state in `execution_trace`.

3. **`format_output` (Response Synthesis Node)**:
   - Slices the conversational history to the current turn.
   - Extracts executed actions, returned structured data, and cited knowledge sources.
   - Invokes the LLM with structured output schema `_FormattedSummary` to classify the final intent and generate 1–3 contextual follow-up questions.
   - Produces the final validated `AgentResponse` Pydantic model.

4. **`error_handler` (Fallback Node)**:
   - Intercepts any unhandled graph execution exceptions.
   - Logs the incident and returns a user-friendly error response without leaking internal stack traces.

---

## 3. Module Dependency Layers

The monorepo enforces a clean Directed Acyclic Graph (DAG) import structure. Modules depend strictly downward; there are zero circular dependencies.

```mermaid
graph TD
    subgraph Presentation_Layer [Presentation Layer]
        FE_Shell["Next.js Public Site (navigation bar, assistant widget) and Host Console"]
        FE_Routes["App Routes (home, events, venues, registrations, admin)"]
    end

    subgraph Service_API_Layer [Service & API Layer]
        FastAPI_App["FastAPI Application (api/chat.py)"]
        Exception_Handlers["Validation & Exception Handlers"]
    end

    subgraph Orchestration_Layer [AI Orchestration Layer]
        LangGraph_Engine["LangGraph StateGraph & MemorySaver (agent/graph.py)"]
        Agent_Nodes["Agent Nodes & Prompts (agent/nodes.py, agent/prompts.py)"]
        Agent_State["AgentState & AgentResponse Models (agent/state.py)"]
    end

    subgraph Business_Tools_Layer [Business & RAG Tools Layer]
        Event_Tools["Event Tools (tools/event_tools.py)"]
        Venue_Tools["Venue Tools (tools/venue_tools.py)"]
        Reg_Tools["Registration Tools (tools/registration_tools.py)"]
        RAG_Tools["RAG Knowledge Tool (rag/knowledge.py)"]
    end

    subgraph Infrastructure_Layer [Infrastructure & Persistence Layer]
        App_DB["PostgreSQL via SQLAlchemy services (services/, database/session.py)"]
        Knowledge_DB["Knowledge base in PostgreSQL with pgvector (bge-small embeddings through fastembed)"]
        Logger["Structured Logger & ContextVar (observability/logger.py)"]
    end

    %% Presentation dependencies
    FE_Routes --> FE_Shell
    FE_Routes -.->|HTTP REST| FastAPI_App

    %% API dependencies
    FastAPI_App --> Exception_Handlers
    FastAPI_App --> LangGraph_Engine
    FastAPI_App --> App_DB
    FastAPI_App --> Logger

    %% Agent dependencies
    LangGraph_Engine --> Agent_Nodes
    LangGraph_Engine --> Agent_State
    Agent_Nodes --> Event_Tools
    Agent_Nodes --> Venue_Tools
    Agent_Nodes --> Reg_Tools
    Agent_Nodes --> RAG_Tools
    Agent_Nodes --> Logger

    %% Tools dependencies
    Event_Tools --> App_DB
    Venue_Tools --> App_DB
    Reg_Tools --> App_DB
    RAG_Tools --> Knowledge_DB
    Event_Tools --> Logger
    Venue_Tools --> Logger
    Reg_Tools --> Logger
    RAG_Tools --> Logger
```

---

## 4. Key Architectural Patterns

### 1. Concurrency Control with Row Locks
In high-concurrency event booking scenarios, race conditions can lead to double booking the same venue or overselling event seats. The service layer locks the venue row while an event booking is checked and written, and locks the event row while seats are counted for a registration (`SELECT ... FOR UPDATE`). Two conflicting requests are therefore handled one after the other. A partial unique index also stops a user from holding two confirmed registrations for one event.

### 2. Conversational Session Keying (`MemorySaver`)
LangGraph's `MemorySaver` checkpointer is configured with a `thread_id` built from the user id and the `session_id`. This allows users to conduct natural multi-turn conversations (e.g., Turn 1: "Check venues for next Friday", Turn 2: "Book the second one for 50 people") without passing full message histories from the frontend client.

### 3. Fully Offline RAG Embeddings
Rather than relying on third-party cloud embedding APIs (which introduce latency, rate limits, and API cost), the RAG pipeline embeds text with `BAAI/bge-small-en-v1.5`, run locally on CPU by fastembed (ONNX Runtime). The 384-dimensional vectors are stored in the `knowledge_chunks.embedding` pgvector column in PostgreSQL, and a question is answered by ordering chunks by cosine distance. No embedding API key is needed; the model is downloaded once and cached.

### 4. ContextVar Execution Tracing
Every request into `POST /api/chat` sets a Python `contextvars.ContextVar` containing the `session_id`. All downstream loggers automatically attach this session identifier to console and file log outputs. The `log_execution` timer records duration metrics across every node, surfacing them in the response `execution_logs` array for client-side observability.
