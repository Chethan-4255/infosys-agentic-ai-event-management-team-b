# ⚙️ AI Event Management Backend — LangGraph & FastAPI Engine

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2.50+-orange.svg)](https://langchain-ai.github.io/langgraph/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python)](https://www.python.org/)
[![Groq API](https://img.shields.io/badge/Groq-LPU_Inference-red.svg)](https://groq.com/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-1.0+-green.svg)](https://www.trychroma.com/)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57.svg?logo=sqlite)](https://www.sqlite.org/)
[![Pytest](https://img.shields.io/badge/Pytest-8.3+-yellow.svg?logo=pytest)](https://pytest.org/)

The **AI Event Management Backend** is an asynchronous Python service powering conversational event orchestration, transactional venue reservations, and retrieval-augmented policy search. It utilizes **FastAPI** for HTTP service delivery, **LangGraph** for cyclic multi-turn agent reasoning, **Groq Cloud** for fast LLM inference, **SQLite** for relational ACID compliance, and **ChromaDB** for local vector storage.

---

## Table of Contents

- [Quick Start & Setup](#quick-start--setup)
- [Environment Configuration](#environment-configuration)
- [Running the Server](#running-the-server)
- [Running Automated Tests](#running-automated-tests)
- [Project Architecture & Directory Layout](#project-architecture--directory-layout)
- [API Endpoints](#api-endpoints)
- [LangGraph Agent Workflow](#langgraph-agent-workflow)
- [Agent Tools Inventory](#agent-tools-inventory)
- [Database Architecture & Seed Data](#database-architecture--seed-data)
- [ChromaDB RAG Knowledge Base](#chromadb-rag-knowledge-base)
- [Observability & Logging](#observability--logging)

---

## Quick Start & Setup

### 1. Prerequisites
- **Python**: `3.10`, `3.11`, or `3.12`
- **pip**: Latest version
- **uv**: Python package manager (`pip install uv`)
- **Groq API Key**: Obtainable from the [Groq Console](https://console.groq.com/)

### 2. Navigate to Backend Directory
Always execute backend commands from the `backend/` directory:
```bash
cd backend
```

### 3. Create and Activate Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install uv
uv sync
```
`uv sync` installs the exact versions pinned in `uv.lock`. To add a package, run `uv add <package>` and commit both `pyproject.toml` and `uv.lock`.

---

## Environment Configuration

Copy the template `.env.example` into `.env`:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

### Environment Variables

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `GROQ_API_KEY` | **Yes** | *None* | API key for Groq Cloud LLM inference |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Groq model identifier (e.g., `llama-3.3-70b-versatile`, `qwen/qwen3.8-27b`) |
| `DB_PATH` | No | `data/events.db` | Relative or absolute file path to SQLite database |
| `CHROMA_PERSIST_DIR` | No | `data/chroma_db` | Storage directory for persistent ChromaDB vector index |
| `LOG_LEVEL` | No | `INFO` | Python logging verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `LOG_FILE` | No | `logs/agent.log` | Path to rotating log file |
| `CHROMA_MODEL_CACHE` | No | *None* | Optional directory override for local ONNX embedding models |

---

## Running the Server

Start the Uvicorn ASGI server with hot reloading enabled:

```bash
uvicorn api.chat:app --reload --host 0.0.0.0 --port 8000
```

On startup:
1. `observability/logger.py` configures console and rotating file loggers.
2. `database/db.py` creates tables and seeds initial venues and events if empty.
3. `rag/knowledge.py` initializes ChromaDB with the 5 policy documents.
4. `agent/graph.py` compiles the LangGraph StateGraph with `MemorySaver`.

### Interactive API Explorers
- **Swagger UI**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc**: [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## Running Automated Tests

The backend includes a comprehensive Pytest test suite in `tests/test_tools.py`:

```bash
pytest -v
```

### Running Specific Test Cases
```bash
# Test event creation and schedule conflicts
pytest -k test_create_event_validations_and_conflicts -v

# Test RAG retrieval with deterministic embeddings
pytest -k test_rag_knowledge_base_roundtrip -v

# Test FastAPI chat endpoint and error handlers
pytest -k test_api_health_and_chat_endpoint -v
```

---

## Project Architecture & Directory Layout

```text
backend/
├── agent/                     # LangGraph Agent Core
│   ├── __init__.py
│   ├── graph.py               # StateGraph compilation, MemorySaver checkpointer
│   ├── nodes.py               # Reasoning node, tool caller, structured output node
│   ├── prompts.py             # System prompt and JSON formatting instructions
│   └── state.py               # AgentState & AgentResponse Pydantic definitions
├── api/                       # HTTP API Service Layer
│   ├── __init__.py
│   └── chat.py                # FastAPI app with POST /api/chat and GET /health
├── database/                  # Data Layer & Concurrency
│   ├── __init__.py
│   └── db.py                  # SQLite schema, BEGIN IMMEDIATE locking, seed data
├── observability/             # Monitoring & Diagnostics
│   ├── __init__.py
│   └── logger.py              # ContextVar session_id logging & execution timers
├── rag/                       # Retrieval-Augmented Generation
│   ├── __init__.py
│   └── knowledge.py           # ChromaDB client, local ONNX embeddings, RAG tool
├── tests/                     # Automated Test Suite
│   ├── __init__.py
│   └── test_tools.py          # 11 unit & integration test functions
├── tools/                     # LangChain @tool Implementations
│   ├── __init__.py
│   ├── event_tools.py         # search, create, update, cancel, get_event_details
│   ├── registration_tools.py  # register_participant, cancel_registration
│   └── venue_tools.py         # check_venue_availability
├── .env.example               # Environment variables template
├── README.md                  # This documentation file
└── pyproject.toml             # Python package requirements
```

---

## API Endpoints

### 1. `GET /health`
Verifies API readiness and executes a test query (`SELECT 1`) against the SQLite database.

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "database": "ready",
  "timestamp": "2026-11-30T01:00:00Z"
}
```

---

### 2. `POST /api/chat`
Processes conversational requests, manages multi-turn history keyed by `session_id`, executes tools, and produces validated structured JSON.

**Request Schema (`ChatRequest`):**
```json
{
  "message": "Can you book the Grand Ballroom on 2026-12-18 from 14:00 to 18:00 for 100 people?",
  "session_id": "optional-session-id"
}
```

**Response Schema (`ChatResponse`):**
```json
{
  "session_id": "session-id",
  "response": {
    "answer": "I have successfully booked the Grand Ballroom for your event...",
    "intent": "event_management",
    "actions_taken": ["create_event"],
    "data": { "event": { "id": 4, "title": "...", "status": "scheduled" } },
    "sources": [],
    "follow_up_questions": ["Would you like to register any initial speakers?"]
  },
  "execution_logs": [
    { "node": "agent", "status": "completed", "duration_ms": 1200.5, "tool_calls": ["create_event"] },
    { "node": "tools", "tool": "create_event", "success": true, "duration_ms": 35.1 },
    { "node": "format_output", "status": "completed", "duration_ms": 480.2 }
  ],
  "timestamp": "2026-11-30T01:05:00Z"
}
```

---

## LangGraph Agent Workflow

The agent uses a cyclic StateGraph state machine:

```text
       [START]
          │
          ▼
     ┌─────────┐
     │  agent  │ ◄──────────┐
     └────┬────┘            │
          │                 │
          ├─────────► [ tools ]
          │ (tool calls)
          │
          ├─────────► [ format_output ] ──► [END]
          │ (completed)
          │
          └─────────► [ error_handler ] ──► [END]
            (on error)
```

1. **`agent` (Reasoning Node)**: Invokes the Groq LLM with bound tools and conversation history.
2. **`tools` (Execution Node)**: Executes requested tool calls against SQLite or ChromaDB, capturing execution metrics.
3. **`format_output` (Synthesis Node)**: Formats the final natural-language response into the strict `AgentResponse` schema.
4. **`error_handler` (Fallback Node)**: Catches unhandled exceptions, logs errors, and returns a safe response without exposing stack traces.

---

## Agent Tools Inventory

The agent has access to 9 LangChain `@tool` functions:

| Tool Name | Module | Parameters | Description |
| :--- | :--- | :--- | :--- |
| `search_events` | `tools.event_tools` | `query`, `category`, `status`, `venue_id`, `start_date`, `end_date`, `limit` | Searches events with multifaceted filters |
| `create_event` | `tools.event_tools` | `title`, `venue_id`, `start_time`, `end_time`, `capacity`, `description`, `category`, `organizer` | Creates event after checking venue capacity and schedule conflicts |
| `update_event` | `tools.event_tools` | `event_id`, `title`, `description`, `venue_id`, `start_time`, `end_time`, `capacity`, `category`, `organizer` | Updates event, revalidating venue conflicts and protecting existing registrations |
| `cancel_event` | `tools.event_tools` | `event_id`, `reason` | Cancels event and automatically cancels all confirmed tickets |
| `get_event_details`| `tools.event_tools` | `event_id` | Returns venue specs, remaining capacity, and attendee roster |
| `check_venue_availability` | `tools.venue_tools` | `start_time`, `end_time`, `min_capacity`, `venue_id` | Checks availability for a specific venue or finds all available venues |
| `register_participant` | `tools.registration_tools` | `event_id`, `participant_name`, `participant_email`, `ticket_type` | Registers attendee; prevents duplicates and capacity overflows |
| `cancel_registration` | `tools.registration_tools` | `registration_id`, `event_id`, `participant_email` | Cancels registration ticket and updates available seat count |
| `search_event_knowledge` | `rag.knowledge` | `query`, `top_k` | Semantic RAG search over operational policy guidelines |

---

## Database Architecture & Seed Data

The database utilizes SQLite with `PRAGMA foreign_keys = ON;` and `BEGIN IMMEDIATE;` locking on state mutations.

### Relational Schema
```text
venues (id, name, location, capacity, amenities, hourly_rate, is_active)
  └── events (id, title, description, venue_id, start_time, end_time, capacity, status, category, organizer, created_at, updated_at)
        └── registrations (id, event_id, participant_name, participant_email, ticket_type, status, registered_at, cancelled_at)
```

### Auto-Seeded Data
- **Venues**: Grand Ballroom (300 cap), Innovation Hub (80 cap), Executive Boardroom (25 cap), Rooftop Pavilion (150 cap).
- **Events**: Annual AI Builders Summit (Day +3), LangGraph Hands-On Workshop (Day +5), Founders & Tech Networking Mixer (Day +7).

---

## ChromaDB RAG Knowledge Base

- **Store**: ChromaDB persistent collection named `event_knowledge`.
- **Embeddings**: Built-in ONNX `all-MiniLM-L6-v2` (`DefaultEmbeddingFunction`). Operates completely offline without external API keys.
- **Distance Metric**: Cosine similarity (`hnsw:space: cosine`).
- **Pre-Seeded Knowledge Documents**:
  1. `venue_booking_policy.md` (Booking windows, pricing, setup times)
  2. `event_cancellation_policy.md` (Cancellation fees and automatic refund rules)
  3. `registration_refund_policy.md` (Participant refund tiers: 100%, 50%, non-refundable)
  4. `catering_and_av_guidelines.md` (AV gear specs, 72h catering cutoff, rooftop curfew)
  5. `accessibility_and_safety_faq.md` (Wheelchair accessibility, check-in, code of conduct)

---

## Observability & Logging

- **Logging Module**: `observability/logger.py`
- **Correlation**: Uses Python's `contextvars.ContextVar` to associate every log statement with the incoming request's `session_id`.
- **Outputs**:
  - Console standard output with colored levels and structured session headers.
  - Rotating file handler at `backend/logs/agent.log` (5 MB max per file, 3 backups).
- **Execution Timing**: `log_execution` context manager logs node latencies and execution status directly into the API response `execution_logs` array.
