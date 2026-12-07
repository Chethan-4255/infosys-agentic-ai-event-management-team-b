# AI Event Management Backend

The backend of the Smart Event Management System: a **FastAPI** service with JWT authentication, REST endpoints for events, venues, registrations and users, and a **LangGraph** agent that performs the same operations from a chat message by calling tools. Data is stored in **PostgreSQL** through **SQLAlchemy**, and policy questions are answered from a knowledge base stored in the same database with **pgvector**.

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

Reading events and venues needs no login, so the public website can show them to any visitor. `POST /api/chat` also works without a login, with a visitor limited to the read-only tools. Everything that changes data needs a token.

`uv sync` installs the exact versions pinned in `uv.lock`. To add a package, run `uv add <package>` and commit both `pyproject.toml` and `uv.lock`.

---

## Environment Configuration

| Variable | Required | Purpose |
| :--- | :---: | :--- |
| `DATABASE_URL` | Yes | URL of the PostgreSQL database. `postgres://` and `postgresql://` URLs from a hosting provider are accepted as they are |
| `JWT_SECRET_KEY` | Yes | Secret that signs login tokens (32 characters or more) |
| `JWT_ALGORITHM` | No | Default `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Default 1440 |
| `CORS_ORIGINS` | No | Frontend addresses allowed to call the API |
| `APP_ENV` | No | `development`, `test`, or `production` |
| `GROQ_API_KEY`, `GROQ_MODEL` | For chat | LLM used by the agent |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_BASE_URL` | No | Cloudflare R2 bucket for event images. All five must be set for R2 to be used |
| `MAX_UPLOAD_MB` | No | Largest image upload accepted. Default 8 |
| `UPLOAD_DIR` | No | Folder for images when R2 is not configured. Default `data/uploads` |
| `LOG_LEVEL`, `LOG_FILE` | No | Logging |

The database, JWT, CORS, and image storage settings are read through `core/config.py`. Use `get_settings()` instead of reading environment variables directly.

---

## Directory Layout

```text
backend/
├── api/                    HTTP layer
│   ├── chat.py             The FastAPI app: mounts routers, /api/chat, /health
│   ├── auth.py             /api/auth/register, /login, /me
│   ├── events.py           /api/events (reads are public)
│   ├── venues.py           /api/venues (reads are public)
│   ├── registrations.py    /api/events/{id}/register, /api/registrations/me
│   ├── users.py            /api/users (admin)
│   ├── uploads.py          /api/uploads/images (admin), /uploads/{key}
│   ├── agent_runs.py       /api/agent/runs (admin): recorded chat turns and tool calls
│   ├── deps.py             DbSession, CurrentUser, OptionalUser, AdminUser dependencies
│   └── errors.py           Turns service errors into 400, 403, 404, 409
├── services/               Business rules, used by both the API and the agent tools
│   ├── agent_log_service.py  Saves each chat turn and its tool calls
│   ├── image_service.py    Checks an uploaded picture and converts it to WebP
│   └── storage.py          Cloudflare R2 and local-folder image storage
├── schemas/                Pydantic request and response models
├── models/                 SQLAlchemy ORM models
├── database/               Engine and sessions, UTC datetime type, seed script, migrations/
├── core/                   config.py (settings) and security.py (bcrypt, JWT)
├── agent/                  LangGraph graph, nodes, prompts, state, logged-in user context
├── tools/                  Agent tools: thin wrappers that call the services
├── rag/                    Knowledge base (pgvector) and the policy search tool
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
3. Add the route to a router in `api/`. Use `CurrentUser` for any logged-in user or `AdminUser` for admins only. A public route takes neither; if it should still know who is asking when a token is sent, use `OptionalUser`, which is `None` for a visitor:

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

`POST /api/chat` passes the message and the logged-in user (or nobody, for a visitor) to the LangGraph workflow in `agent/`:

```text
agent node (LLM picks a tool) ──► tool node (runs it) ──► back to the agent node
        │ no more tools needed
        ▼
format_output node ──► structured response
```

The agent is a tool-calling chatbot: it can only do what its tools do, and each tool is a thin wrapper around a service function.

| Tool | Who may use it |
| :--- | :--- |
| `search_events`, `get_event_details`, `list_venues`, `check_venue_availability` | Anyone, including a visitor |
| `search_event_knowledge` | Anyone (policy and FAQ search) |
| `register_participant`, `cancel_registration` | Any user for themselves; an admin for any account |
| `list_my_registrations` | Any logged-in user |
| `create_event`, `update_event`, `cancel_event` | Admin |
| `create_venue`, `update_venue` | Admin |

A tool finds out who is asking with `require_agent_user()` or `require_agent_admin()` from `agent/context.py`. For a visitor there is no user, so these refuse and the tool returns `{"success": false, "error": "You must be logged in to do this."}`. Conversation memory is kept per user and session in memory (`user-{id}:{session_id}`, or `guest:{session_id}` for a visitor), so it is lost when the server restarts.

`search_events` and `GET /api/events` take a `location` filter, matched against the venue's name and location, so "hackathons in Bengaluru" is `category=hackathon` with `location=Bengaluru`. When an admin names a venue by name or city, the agent finds its ID with `list_venues` and `check_venue_availability` before it calls `create_event`.

### Tool steps in the response

The chat response has a `tool_calls` list with one record per tool call, in the order they ran, so the UI can show every step:

```json
{
  "id": "call_x7Hq",
  "name": "check_venue_availability",
  "arguments": { "venue_id": 8, "start_time": "2027-03-01T04:00:00Z", "end_time": "2027-03-01T12:00:00Z" },
  "success": true,
  "error": null,
  "result": { "available": true, "conflicts": [], "...": "..." },
  "duration_ms": 2.61
}
```

`format_output_node` builds the list from the turn's messages: the arguments come from the LLM message that asked for the call, the result from the tool message, and the duration from the tool node's entry in `execution_logs`. All three are matched by the tool call ID. `actions_taken` lists each tool name once; `tool_calls` lists a tool twice when it ran twice.

### Recorded runs

After the agent answers, `services/agent_log_service.py` saves the turn in the tables `agent_sessions`, `agent_runs`, and `tool_calls`. It runs in its own database session, and a failure there is only logged, so it can never break the chat reply. A tool result is stored only when its JSON is under 4000 characters; a longer one is replaced by a short note. An admin reads the history with `GET /api/agent/runs?limit=50`.

To add a tool: write it in `tools/` so that it calls a service and returns `{"success": ..., "data"/"error": ...}`, add it to `ALL_TOOLS` and `_infer_intent` in `agent/nodes.py`, and describe when to use it in `agent/prompts.py`.

---

## Event Images

```text
POST /api/uploads/images (file)  ──►  image_service.convert_to_webp  ──►  storage.save  ──►  { "url": ... }
POST or PUT /api/events          ──►  "image_url": that url
```

`services/image_service.py` accepts JPEG, PNG, WebP and GIF up to `MAX_UPLOAD_MB`. It applies the EXIF orientation, drops the metadata, limits the longest side to 1600 px and encodes WebP at quality 82. An animated picture keeps its first frame. Anything else is refused with a 400.

`services/storage.py` has two backends with the same `save` method:

| Backend | Used when | Returned `url` |
| :--- | :--- | :--- |
| `R2ImageStorage` | All five `R2_*` settings have a value | `R2_PUBLIC_BASE_URL/events/2027/01/<random>.webp` |
| `LocalImageStorage` | Otherwise | `http://localhost:8000/uploads/events/2027/01/<random>.webp`, served by this API |

Local storage is for development and tests. In production without R2 the server logs a warning at startup, because Render empties the local disk on every deploy. `boto3` is imported only when R2 is in use.

---

## Database

```bash
uv run alembic upgrade head                                 # apply migrations
uv run alembic revision --autogenerate -m "describe change" # after changing a model
uv run python -m database.seed                              # sample venues and events
```

The seed adds 15 venues in 12 Indian cities and 18 tech events (hackathons, AI/ML sessions, ideathons, competitions, workshops, and conferences) spread over the six weeks after the day it runs. Every venue `location` ends with ", City, State", which is where the frontend reads the city from. Seeding twice is safe: existing venues are kept, and events are added only to an empty events table.

See [../docs/database/database-design.md](../docs/database/database-design.md) for the tables and rules.

Hosted databases work without changes. A `postgres://` or `postgresql://` URL is switched to the installed psycopg 3 driver, and prepared statements are turned off for PostgreSQL connections, so Supabase's transaction pooler (port 6543) works as well as its session pooler (port 5432).

After adding a migration, also export it for Supabase and commit the new file (see [../supabase/README.md](../supabase/README.md)):

```bash
uv run python -m database.supabase_sql --name describe_change --from <previous revision id>
```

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

On start the container applies the migrations, seeds the starter data, and runs the API on the port given in `PORT` (8000 when it is not set). When both `SEED_ADMIN_EMAIL` and `SEED_ADMIN_PASSWORD` are set, it also creates that admin account if it does not exist yet. The embedding model is downloaded while the image is built, so the first request does not wait for it.

To run it together with PostgreSQL and the frontend, use `docker compose up --build` from the repository root. To deploy it on Render, see the Hosting section of the [root README](../README.md#hosting).
