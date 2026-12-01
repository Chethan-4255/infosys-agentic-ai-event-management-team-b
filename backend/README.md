# AI Event Management Backend

The backend of the Smart Event Management System: a **FastAPI** service with JWT authentication, REST endpoints for events, venues, registrations and users, and a **LangGraph** agent that performs the same operations from a chat message. Data is stored in **PostgreSQL** through **SQLAlchemy**, and policy questions are answered from a **ChromaDB** knowledge base.

Run every command in this file from the `backend/` directory.

---

## Quick Start

```bash
uv sync                                   # install dependencies (pip install uv first)
cp .env.example .env                      # then edit DATABASE_URL, JWT_SECRET_KEY, GROQ_API_KEY
uv run alembic upgrade head               # create the tables
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
uv run uvicorn api.chat:app --reload --port 8000
```

- Swagger UI: http://localhost:8000/docs
- Health check: http://localhost:8000/health

To use a protected endpoint in Swagger UI, call `POST /api/auth/login`, click **Authorize**, and paste the `access_token`.

`uv sync` installs the exact versions pinned in `uv.lock`. To add a package, run `uv add <package>` and commit both `pyproject.toml` and `uv.lock`.

---

## Environment Configuration

| Variable | Required | Purpose |
| :--- | :---: | :--- |
| `DATABASE_URL` | Yes | SQLAlchemy URL of the PostgreSQL database |
| `JWT_SECRET_KEY` | Yes | Secret that signs login tokens (32 characters or more) |
| `JWT_ALGORITHM` | No | Default `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Default 1440 |
| `CORS_ORIGINS` | No | Frontend addresses allowed to call the API |
| `APP_ENV` | No | `development`, `test`, or `production` |
| `GROQ_API_KEY`, `GROQ_MODEL` | For chat | LLM used by the agent |
| `CHROMA_PERSIST_DIR` | No | ChromaDB storage folder |
| `LOG_LEVEL`, `LOG_FILE` | No | Logging |

The database, JWT, and CORS settings are read through `core/config.py`. Use `get_settings()` instead of reading environment variables directly.

---

## Directory Layout

```text
backend/
├── api/                    HTTP layer
│   ├── chat.py             The FastAPI app: mounts routers, /api/chat, /health
│   ├── auth.py             /api/auth/register, /login, /me
│   ├── events.py           /api/events
│   ├── venues.py           /api/venues
│   ├── registrations.py    /api/events/{id}/register, /api/registrations/me
│   ├── users.py            /api/users (admin)
│   ├── deps.py             DbSession, CurrentUser, AdminUser dependencies
│   └── errors.py           Turns service errors into 400, 403, 404, 409
├── services/               Business rules, used by both the API and the agent tools
├── schemas/                Pydantic request and response models
├── models/                 SQLAlchemy ORM models
├── database/               Engine and sessions, UTC datetime type, seed script, migrations/
├── core/                   config.py (settings) and security.py (bcrypt, JWT)
├── agent/                  LangGraph graph, nodes, prompts, state, logged-in user context
├── tools/                  Agent tools: thin wrappers that call the services
├── rag/                    ChromaDB knowledge base and the policy search tool
├── observability/          Structured logging helpers
├── tests/                  Pytest suite
├── alembic.ini
├── pyproject.toml / uv.lock
└── Dockerfile
```

### How a request flows

```text
REST:  router (api/)  ──►  service (services/)  ──►  model (models/)  ──►  PostgreSQL
Chat:  agent node  ──►  tool (tools/)  ──►  the same service  ──►  PostgreSQL
```

Put a business rule in a service, never in a router or a tool. That is what keeps the chat and the UI consistent.

---

## Adding an Endpoint

1. Add the request and response models to `schemas/`.
2. Add the logic to a function in `services/`. Raise `NotFoundError`, `ConflictError`, `InvalidInputError`, or `PermissionDeniedError` from `services/exceptions.py`; they become 404, 409, 400, and 403 automatically.
3. Add the route to a router in `api/`. Use `CurrentUser` for any logged-in user or `AdminUser` for admins only:

```python
from api.deps import AdminUser, DbSession

@router.post("", response_model=VenueRead, status_code=201)
def create_venue(data: VenueCreate, _admin: AdminUser, db: DbSession) -> Venue:
    """Create a venue. ADMIN only."""
    return venue_service.create_venue(db, data)
```

4. Add tests using the `client`, `db_session`, and `auth_headers` helpers in `tests/`.
5. Document the endpoint in `docs/api/api-contracts.md`.

---

## The Agent

`POST /api/chat` passes the message and the logged-in user to the LangGraph workflow in `agent/`:

```text
agent node (LLM picks a tool) ──► tool node (runs it) ──► back to the agent node
        │ no more tools needed
        ▼
format_output node ──► structured response
```

| Tool | Who may use it |
| :--- | :--- |
| `search_events`, `get_event_details`, `check_venue_availability` | Any logged-in user |
| `register_participant`, `cancel_registration` | Any user for themselves; an admin for any account |
| `create_event`, `update_event`, `cancel_event` | Admin |
| `search_event_knowledge` | Any logged-in user (policy and FAQ search) |

A tool finds out who is asking with `require_agent_user()` or `require_agent_admin()` from `agent/context.py`. Conversation memory is kept per user and session in memory, so it is lost when the server restarts.

---

## Database

```bash
uv run alembic upgrade head                                 # apply migrations
uv run alembic revision --autogenerate -m "describe change" # after changing a model
uv run python -m database.seed                              # starter venues and events
```

See [../docs/database/database-design.md](../docs/database/database-design.md) for the tables and rules.

---

## Tests

```bash
uv run pytest            # everything
uv run pytest -k venue   # only tests with "venue" in the name
```

The suite runs on an in-memory database and needs no API key. Agent tests replace the LLM with a scripted fake, so the real graph, tools, services, and database are exercised.

---

## Docker

```bash
docker build -t event-backend .
```

The image applies migrations and seeds the starter data on start. To run it together with PostgreSQL and the frontend, use `docker compose up --build` from the repository root.
