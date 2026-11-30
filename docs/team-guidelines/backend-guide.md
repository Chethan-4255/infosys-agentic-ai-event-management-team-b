# Backend API Developer Onboarding & Contribution Guide

> **Module Role**: Backend & REST API Engineering (FastAPI, Pydantic v2, Uvicorn, ASGI Middleware)
> **Repository**: `infosys-agentic-ai-event-management-team-b`
> **Target Directory**: `backend/`
> **Status**: **In Development** (`POST /api/chat` and `GET /health` implemented; RESTful endpoints for events, venues, registrations, and CORS middleware awaiting implementation)

---

## A. Module Overview

The backend service is built with **FastAPI** running on **Uvicorn**, serving as the central orchestration and API layer of the monorepo. It exposes endpoints consumed by the Next.js frontend, encapsulates business logic for event coordination, integrates directly with the **LangGraph Agent**, queries the **ChromaDB RAG** vector store, and interfaces with the **SQLite** database.

### Current Implementation State
- **Implemented Endpoints**:
  - `GET /health`: Checks database readiness and returns UTC timestamp (`{"status": "ok", "database": "ready"}`).
  - `POST /api/chat`: Handles conversational requests, passes user messages to LangGraph via `run_agent_turn(session_id, user_message)`, and returns structured responses (`AgentResponse`) along with execution logs and session identifiers.
- **Lifespan Management**: `api/chat.py` defines an `asynccontextmanager` lifespan that configures logging, initializes and seeds the SQLite database (`init_db(seed=True)`), pre-seeds ChromaDB knowledge documents, and compiles the agent graph on startup.
- **Structured Error Handling**: Centralized exception handlers for `RequestValidationError` (returning HTTP 422 with timestamp) and unhandled server errors (returning HTTP 500 without leaking stack traces).

> [!WARNING]
> **Pending Deliverables**: While the conversational chat endpoint is functional, standard RESTful CRUD endpoints for **events**, **venues**, and **registrations** are not yet implemented. Furthermore, **CORS is not currently configured**, which will block the Next.js frontend running at `http://localhost:3000` from making browser-based API calls. This system is **not production-ready**.

---

## B. Folder Ownership & Monorepo Boundaries

As the Backend developer, you own the API routing layer and collaborate on the database and observability modules.

```text
backend/
â”œâ”€â”€ api/                                   # [PRIMARY OWNERSHIP] FastAPI routes & handlers
â”‚   â”œâ”€â”€ __init__.py
â”‚   â”œâ”€â”€ chat.py                            # [IMPLEMENTED] Entry app with /api/chat and /health
â”‚   â”œâ”€â”€ events.py                          # [PLANNED] /api/v1/events REST endpoints (CRUD)
â”‚   â”œâ”€â”€ venues.py                          # [PLANNED] /api/v1/venues REST endpoints (availability)
â”‚   â”œâ”€â”€ registrations.py                   # [PLANNED] /api/v1/registrations REST endpoints
â”‚   â””â”€â”€ auth.py                            # [SHARED WITH AUTH] /api/v1/auth endpoints
â”œâ”€â”€ database/                              # [SHARED WITH DB DEV]
â”‚   â”œâ”€â”€ __init__.py
â”‚   â””â”€â”€ db.py                              # SQLite connection pool, queries, seed scripts
â”œâ”€â”€ observability/                         # [SHARED]
â”‚   â”œâ”€â”€ __init__.py
â”‚   â””â”€â”€ logger.py                          # ContextVar session tracing, file logger, timers
â”œâ”€â”€ agent/                                 # [OWNED BY AGENTIC AI DEV]
â”‚   â”œâ”€â”€ graph.py, nodes.py, prompts.py, state.py
â”œâ”€â”€ rag/                                   # [OWNED BY RAG DEV]
â”‚   â””â”€â”€ knowledge.py
â”œâ”€â”€ tools/                                 # [OWNED BY AGENTIC AI DEV]
â”œâ”€â”€ tests/                                 # Pytest suite
â”‚   â”œâ”€â”€ __init__.py
â”‚   â””â”€â”€ test_tools.py                      # Integration tests for tools, DB, and API
â”œâ”€â”€ .env.example                           # Sample configuration variables
â””â”€â”€ requirements.txt                       # Python dependencies
```

---

## C. Prerequisites

Before writing backend code, ensure you have:
1. **Python Environment**: Python `3.10` or higher (`3.11+` recommended). Verify with `python --version`.
2. **Frameworks & Libraries**:
   - **FastAPI**: Dependency injection (`Depends`), router composition (`APIRouter`), background tasks, status codes.
   - **Pydantic v2**: BaseModel schemas, `@field_validator`, serialization with `.model_dump()`.
   - **Asynchronous Python**: Familiarity with `async def` endpoints, `asynccontextmanager` lifespans, and ASGI server architectures.
   - **Uvicorn**: ASGI web server runner with hot-reload capabilities.

---

## D. Initial Setup

Follow these exact steps to run the backend service on your local machine:

### 1. Navigate to the Backend Directory
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\backend
```

### 2. Create and Activate Virtual Environment
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install Python Dependencies
```powershell
pip install -r requirements.txt
```

### 4. Configure Environment Variables
Copy `.env.example` to `.env`:
```powershell
copy .env.example .env
```
Ensure `.env` contains:
```ini
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile
DB_PATH=data/events.db
CHROMA_PERSIST_DIR=data/chroma_db
LOG_LEVEL=INFO
LOG_FILE=logs/agent.log
```

### 5. Launch the FastAPI Development Server
```powershell
uvicorn api.chat:app --reload --host 0.0.0.0 --port 8000
```
- Interactive Swagger UI: `http://localhost:8000/docs`
- ReDoc alternative: `http://localhost:8000/redoc`
- Health check: `http://localhost:8000/health`

---

## E. Development Workflow

### 1. Adding Modular REST Endpoints (`APIRouter`)
To prevent `api/chat.py` from becoming bloated, modularize new endpoints using FastAPI `APIRouter`:
1. Create `backend/api/events.py`:
   ```python
   from fastapi import APIRouter, HTTPException, Query, status
   from pydantic import BaseModel, Field
   from database.db import get_db_connection, row_to_dict

   router = APIRouter(prefix="/api/v1/events", tags=["Events"])

   @router.get("/")
   def list_events(
       category: str | None = None,
       status_filter: str = Query(default="scheduled", alias="status"),
   ):
       with get_db_connection() as conn:
           query = "SELECT * FROM events WHERE status = ?"
           params = [status_filter]
           if category:
               query += " AND category = ?"
               params.append(category)
           rows = conn.execute(query, params).fetchall()
           return {"events": [row_to_dict(r) for r in rows]}
   ```
2. Mount the router in the main application (`api/chat.py` or entry point):
   ```python
   from api.events import router as events_router
   app.include_router(events_router)
   ```

### 2. Designing Pydantic v2 Schemas
Always define explicit request and response models:
- Use `Field(..., description="...")` with validation bounds (`min_length`, `ge`, `le`).
- Provide clean validation error messages using `@field_validator`.
- Never expose raw database rows or leak sensitive internal identifiers without normalization.

### 3. Interfacing with Database & Data Access Helpers
Do not write ad-hoc connection handling. Always use the context manager from `database.db`:
```python
from database.db import get_db_connection, row_to_dict

with get_db_connection(immediate=True) as conn:
    # immediate=True begins an immediate transaction to lock writes
    cursor = conn.execute(
        "UPDATE events SET title = ? WHERE id = ?",
        (new_title, event_id),
    )
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Event not found")
```

### 4. Structured Logging & Observability
Use the existing logging module `observability.logger`:
```python
from observability.logger import get_logger, log_execution

logger = get_logger("api.events")

with log_execution(logger, "create_event", event_title=title):
    # Timed block with automatic latency and parameter logging
    ...
```

---

## F. Integration Guidelines

### 1. Enabling CORS Middleware for the Next.js Frontend
Currently, CORS is not enabled. You must add `CORSMiddleware` in `api/chat.py` to allow the frontend to communicate with your server:
```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

> [!IMPORTANT]
> Without this middleware, browser requests from `http://localhost:3000` will be blocked by Same-Origin Policy with `Cross-Origin Request Blocked` errors.

### 2. Interfacing with the Agentic AI Module
The AI chat endpoint in `api/chat.py` invokes the agent workflow:
```python
from agent.graph import run_agent_turn

result = run_agent_turn(session_id=session_id, user_message=request.message)
# result contains:
# - "response": AgentResponse (Pydantic model)
# - "execution_logs": list of node latency and tool trace dictionaries
```
Do not invoke LLM calls directly in endpoint handlers; always route agent requests through `run_agent_turn` to preserve conversational checkpointing via `MemorySaver`.

### 3. Collaborating with the Authentication Developer
When user authentication is introduced:
- Protect write endpoints using FastAPI's dependency injection system: `Depends(get_current_user)`.
- Extract user context (`user_id`, `role`) from validated JWT tokens in incoming `Authorization: Bearer <token>` headers.

---

## G. Testing

Test backend components using `pytest` and `httpx`.

### 1. Running Tests
From the `backend/` directory:
```powershell
pytest -v
```
To run specific tests:
```powershell
pytest -v tests/test_tools.py -k test_api_health_and_chat_endpoint
```

### 2. Writing Endpoint Integration Tests
Use `TestClient` or `httpx.AsyncClient` with an isolated database fixture:
```python
import pytest
from fastapi.testclient import TestClient
from api.chat import app

@pytest.fixture
def client():
    return TestClient(app)

def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["database"] == "ready"

def test_chat_validation_error(client):
    # Blank message should trigger 422 Unprocessable Entity
    response = client.post("/api/chat", json={"message": "   "})
    assert response.status_code == 422
```

---

## H. Git Contribution Workflow

### 1. Branch Naming Convention
- `feature/backend-cors-setup`
- `feature/backend-events-rest-api`
- `feature/backend-venues-api`
- `feature/backend-registrations-api`

### 2. Commit Message Standards
- `feat(backend): add cors middleware for frontend localhost:3000`
- `feat(backend): implement GET and POST /api/v1/events endpoints`
- `fix(backend): correct 404 response on event conflict check`
- `test(backend): add test coverage for venue availability endpoint`

### 3. Pull Request Standards
- PR must include updated API documentation in docstrings.
- Provide sample request and response payloads in the PR description.
- All tests must pass cleanly (`pytest -v` output attached).

---

## I. Backend Completion Checklist

- [ ] Complete local setup (`.venv`, `pip install`, `.env` with Groq API key).
- [ ] Add `CORSMiddleware` to `api/chat.py` permitting `http://localhost:3000`.
- [ ] Implement `api/events.py` router with:
  - `GET /api/v1/events` (filterable list)
  - `GET /api/v1/events/{id}` (single event details)
  - `POST /api/v1/events` (create event with venue conflict validation)
  - `PUT /api/v1/events/{id}` (update event)
  - `DELETE /api/v1/events/{id}` (cancel event and cascade cancellations)
- [ ] Implement `api/venues.py` router with:
  - `GET /api/v1/venues` (list active venues)
  - `GET /api/v1/venues/{id}/availability` (check timeslot conflicts)
- [ ] Implement `api/registrations.py` router with:
  - `POST /api/v1/registrations` (register participant)
  - `DELETE /api/v1/registrations/{id}` (cancel registration)
- [ ] Mount all routers in the main FastAPI application.
- [ ] Write pytest integration tests for each REST route in `tests/test_api.py`.
- [ ] Verify complete test pass with `pytest -v`.
