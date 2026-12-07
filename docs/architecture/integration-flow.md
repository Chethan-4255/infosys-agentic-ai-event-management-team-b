# 🔄 Frontend-Backend Integration Flow

This document details the communication patterns, network boundaries, API contracts, error handling mechanisms, and planned CORS configurations bridging the **Next.js 16 Frontend** and the **FastAPI Backend**.

> [!NOTE]
> This system is an active intern development prototype developed under the **Infosys Springboard AI Internship Program (Team B)**.

---

## 1. Network & Integration Topology

The frontend and backend run as distinct services communicating over HTTP/JSON:

```text
[ Browser / Client ]
        │
        ▼ (Port 3000)
┌─────────────────────────────────┐
│       Next.js 16 Frontend       │
│  - EventAI Portal UI            │
│  - SWR / React Query Client     │
└───────────────┬─────────────────┘
                │
                │ Cross-Origin Fetch (HTTP / JSON)
                │ Host: http://localhost:8000
                ▼ (Port 8000)
┌─────────────────────────────────┐
│       FastAPI REST Service      │
│  - CORS Middleware              │
│  - LangGraph Agent Engine       │
│  - PostgreSQL with pgvector     │
└─────────────────────────────────┘
```

---

## 2. Cross-Origin Resource Sharing (CORS) Configuration

Because the Next.js portal runs on `http://localhost:3000` and the FastAPI service runs on `http://localhost:8000`, the browser enforces Cross-Origin Resource Sharing (CORS) security policies.

### Planned FastAPI CORS Middleware
In `backend/api/chat.py`, `CORSMiddleware` will be configured during Phase 3 integration:

```python
from fastapi.middleware.cors import CORSMiddleware

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
```

---

## 3. Integration Sequence Flows

### Flow 1: Conversational Turn via the Assistant Widget

When a user sends a message from the assistant button shown on every public page:

```mermaid
sequenceDiagram
    autonumber
    actor Attendee as User / Attendee
    participant UI as Next.js Assistant Widget
    participant API as FastAPI POST /api/chat
    participant Graph as LangGraph Orchestrator
    participant Model as Groq LLM Inference
    participant Store as PostgreSQL (pgvector)

    Attendee->>UI: Types: "What events are happening this week?"
    UI->>UI: Append user bubble to local chat state
    UI->>API: POST /api/chat { message: "...", session_id: "sess_42" }
    activate API
    API->>Graph: run_agent_turn(session_id="sess_42", user_message="...")
    activate Graph
    Graph->>Model: Invoke with system prompt + search_events tool schema
    Model-->>Graph: Tool Call: search_events(start_date="2026-12-01", ...)
    Graph->>Store: Execute SQL search on events table
    Store-->>Graph: List of matching event records
    Graph->>Model: Return tool observations to LLM
    Model-->>Graph: Natural language synthesis
    Graph->>Graph: format_output_node validates AgentResponse
    Graph-->>API: ChatResponse payload
    deactivate Graph
    API-->>UI: HTTP 200 OK (JSON)
    deactivate API
    UI->>UI: Append assistant bubble with structured metadata & follow-up buttons
    UI-->>Attendee: Display response, event cards, and suggested queries
```

---

### Flow 2: Venue Conflict Detection & Event Booking

When an organizer requests to book a venue via chat:

```mermaid
sequenceDiagram
    autonumber
    actor Organizer as Event Organizer
    participant UI as Next.js UI
    participant API as FastAPI Backend
    participant Graph as LangGraph
    participant Tools as Event & Venue Tools
    participant DB as PostgreSQL (row locks)

    Organizer->>UI: "Book T-Hub Innovation Hall on 2026-12-15 from 10:00 to 14:00 for 50 people"
    UI->>API: POST /api/chat { message, session_id }
    API->>Graph: run_agent_turn(...)
    Graph->>Tools: check_venue_availability(venue_id=2, 10:00, 14:00)
    Tools->>DB: Check active overlapping events for venue 2
    DB-->>Tools: No conflicts found (available=true)
    Tools-->>Graph: Available
    Graph->>Tools: create_event(title="...", venue_id=2, capacity=50, ...)
    Tools->>DB: BEGIN IMMEDIATE; INSERT INTO events (...); COMMIT;
    DB-->>Tools: Event ID 4 created successfully
    Tools-->>Graph: Success payload with event record
    Graph-->>API: Structured AgentResponse (intent="event_management", data={event})
    API-->>UI: HTTP 200 OK
    UI-->>Organizer: Displays green confirmation badge with Event ID #4
```

---

### Flow 3: RAG Operational Policy Query

When an attendee asks about ticket cancellation or AV guidelines:

```mermaid
sequenceDiagram
    autonumber
    actor Attendee as Attendee
    participant UI as Next.js UI
    participant API as FastAPI Backend
    participant Graph as LangGraph
    participant KB as PostgreSQL Knowledge Base (pgvector)

    Attendee->>UI: "Can I cancel my registration 3 days before the event?"
    UI->>API: POST /api/chat { message, session_id }
    API->>Graph: run_agent_turn(...)
    Graph->>Graph: Embed the question locally (bge-small-en-v1.5 through fastembed)
    Graph->>KB: search_event_knowledge(query="cancel registration before event")
    KB->>KB: Order knowledge_chunks by cosine distance to the question
    KB-->>Graph: Matching chunk from 'registration_policy.md' (cancel any time before the start)
    Graph->>Graph: LLM synthesizes answer with policy citation
    Graph-->>API: AgentResponse(answer="...", sources=["registration_policy.md"])
    API-->>UI: HTTP 200 OK
    UI-->>Attendee: Answer rendered with clickable source badge
```

---

## 4. Request & Response Serialization Contracts

### Request Payload (`ChatRequest`)
Dispatched by the frontend to `POST /api/chat`:
```typescript
interface ChatRequest {
  /** The natural language prompt from the user (1 - 4000 chars, non-blank) */
  message: string;
  /** Optional unique session identifier to preserve multi-turn memory */
  session_id?: string | null;
}
```

### Response Payload (`ChatResponse`)
Returned by FastAPI to the frontend:
```typescript
interface ChatResponse {
  session_id: string;
  response: {
    answer: string;
    intent: "event_management" | "venue_check" | "registration" | "rag_qa" | "general" | "clarification" | "error";
    actions_taken: string[];
    data: Record<string, unknown> | Array<unknown> | null;
    sources: string[];
    follow_up_questions: string[];
  };
  execution_logs: Array<{
    node: string;
    status: string;
    duration_ms: number;
    tool?: string;
    tool_calls?: string[];
    error?: string;
  }>;
  timestamp: string; // ISO-8601 UTC string
}
```

---

## 5. HTTP Status Codes & Error Handling Protocol

All API responses strictly adhere to standard HTTP status codes:

| HTTP Status | Error Type | Scenario | Response Structure |
| :---: | :--- | :--- | :--- |
| `200 OK` | Success | Normal agent processing turn completed | Full `ChatResponse` JSON payload |
| `422 Unprocessable Entity` | Validation Failure | Blank message, missing required fields, or invalid types | `{"error": "Validation error", "details": [...], "timestamp": "..."}` |
| `500 Internal Server Error` | Unhandled Agent Error | Unexpected exception during inference or tool execution | `{"error": "Internal server error", "timestamp": "..."}` |
| `503 Service Unavailable` | Dependency Failure | PostgreSQL database unreachable during health check | `{"detail": "Database unavailable: ...", "status_code": 503}` |

### Frontend Error Handling Recommendation
In Next.js components, wraps fetch calls with defensive error handling:

```typescript
async function sendChatMessage(message: string, sessionId?: string): Promise<ChatResponse> {
  const response = await fetch("http://localhost:8000/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });

  if (!response.ok) {
    if (response.status === 422) {
      throw new Error("Invalid request: Message cannot be empty.");
    }
    if (response.status === 503) {
      throw new Error("Backend service is currently unavailable. Please verify database connectivity.");
    }
    throw new Error(`Server returned error code: ${response.status}`);
  }

  return response.json();
}
```
