# Smart Event Management System — Agentic AI Platform

[![Infosys Springboard AI Internship](https://img.shields.io/badge/Infosys_Springboard-AI_Internship_2026-blue.svg)](https://springboard.infosys.com/)
[![Team](https://img.shields.io/badge/Team-Team_B-indigo.svg)](#team)
[![Frontend Next.js](https://img.shields.io/badge/Next.js-16-black.svg?logo=next.js)](https://nextjs.org/)
[![Backend FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2.50+-orange.svg)](https://langchain-ai.github.io/langgraph/)
[![Database](https://img.shields.io/badge/Database-PostgreSQL-336791.svg?logo=postgresql)](https://www.postgresql.org/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python)](https://www.python.org/)

An event management web application with an AI assistant that carries out requests instead of only answering them. A user can type "Find an AI workshop this weekend and register me", and the agent searches the events, checks the venue, registers the user, and confirms.

Built by **Team B** for the **Infosys Springboard AI Internship**.

- **Live site:** [event-ai-infosys.vercel.app](https://event-ai-infosys.vercel.app)
- **API:** [event-ai-infosys.onrender.com](https://event-ai-infosys.onrender.com) (interactive docs at [/docs](https://event-ai-infosys.onrender.com/docs))

The API runs on Render's free plan, which sleeps after about 15 minutes without requests, so the first page load after a pause can take close to a minute.

> [!NOTE]
> This is an internship project under active development. See [Current Status](#current-status) for what works today.

---

## How It Works

```text
Browser (Next.js)
      │  HTTP + JSON, "Authorization: Bearer <token>"
      ▼
FastAPI backend ── auth ── events ── venues ── registrations ── users
      │                                   │
      │ POST /api/chat                    │
      ▼                                   ▼
LangGraph agent ──► tools ──────────► service layer ──► PostgreSQL
      │                                (one set of business rules)
      └──► RAG tool ──► PostgreSQL + pgvector (policy and FAQ documents)
```

The LLM never touches the database. It can only call a fixed set of tools, and every tool calls the same service functions as the REST API. The rules (no double booking, no overbooking, admin-only actions) therefore apply the same way in the chat and in the UI.

**Roles**

| Role | Can do |
| :--- | :--- |
| `USER` | Search and view events and venues, register and cancel their own registrations, use the AI assistant |
| `ADMIN` | Everything a user can, plus create, update and cancel events, manage venues, see participant lists, and manage users |

---

## Technology Stack

| Layer | Technology |
| :--- | :--- |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4 |
| Backend | Python, FastAPI, Pydantic v2 |
| Database | PostgreSQL, SQLAlchemy 2, Alembic migrations |
| Authentication | JWT access tokens (PyJWT), bcrypt password hashing |
| Agent | LangGraph, LangChain Core, Groq LLM |
| Knowledge base (RAG) | PostgreSQL + pgvector with bge-small-en-v1.5 embeddings (runs locally, no API key) |
| Event images | Converted to WebP with Pillow, stored in Cloudflare R2 (S3 API through boto3) |
| Testing | Pytest, FastAPI TestClient |
| Packaging | uv (`pyproject.toml` + `uv.lock`), npm |
| Containers | Docker, Docker Compose |
| Hosting | Vercel (frontend), Render (backend), Supabase (PostgreSQL), Cloudflare R2 (images) |

---

## Current Status

| Area | Status | Notes |
| :--- | :---: | :--- |
| Registration, login, JWT, roles | ✅ | `/api/auth/*`, admin-only checks on protected endpoints |
| User management | ✅ | Admin can list, create, promote, and suspend users |
| Event API | ✅ | Create, search, view, update, cancel |
| Venue API | ✅ | Create, list, view, update, availability check |
| Registration API | ✅ | Register, cancel, my registrations, participant list |
| Event images | ✅ | Admin uploads a picture, it is converted to WebP and stored in Cloudflare R2 (local folder in development) |
| Database | ✅ | 10 tables, constraints, Alembic migrations, seed script, SQL export for Supabase |
| AI agent | ✅ | 13 tools, multi-step workflows, acts for the logged-in user, and every chat reply lists the tools it ran |
| Policy questions (RAG) | ✅ | Semantic search in PostgreSQL with pgvector, over built-in policy text |
| Backend tests | ✅ | Unit, API, agent, and migration tests |
| Docker | ✅ | Dockerfiles and `docker-compose.yml` (PostgreSQL + backend + frontend) |
| Frontend pages | ✅ | Public site and host console, all reading from the API. The assistant is on every page and shows each tool it runs |
| Agent run history in the database | ✅ | Every chat turn and its tool calls are saved, and hosts see them under Agent activity |
| Policy documents as files | ⏳ | Planned; the policy texts are still written inside the code |
| End-to-end browser tests | ⏳ | Planned (Playwright) |
| Cloud deployment | 🟡 | `render.yaml`, Supabase SQL and the Vercel settings are in the repository. See [Hosting](#hosting) |

---

## Repository Layout

```text
├── backend/                  FastAPI + LangGraph backend
│   ├── agent/                LangGraph graph, nodes, prompts, logged-in user context
│   ├── api/                  Routers: auth, events, venues, registrations, users, uploads, chat
│   ├── core/                 Settings (config.py) and security (hashing, JWT)
│   ├── database/             SQLAlchemy session, column types, seed script, migrations/
│   ├── models/               ORM models (one file per table group)
│   ├── schemas/              Pydantic request and response models
│   ├── services/             Business rules shared by the API and the agent tools
│   ├── tools/                Agent tools (thin wrappers around the services)
│   ├── rag/                  Knowledge base (pgvector) and the policy search tool
│   ├── observability/        Structured logging
│   ├── tests/                Pytest suite
│   ├── alembic.ini           Migration configuration
│   ├── pyproject.toml        Dependencies (managed with uv)
│   └── Dockerfile
├── frontend/                 Next.js application
│   ├── src/app/              Routes: login, register, dashboard, events, venues,
│   │                         registrations, ai-assistant, admin
│   ├── src/components/       Shared UI components
│   └── Dockerfile
├── docs/                     API contract, database design, setup and team guides
├── supabase/migrations/      The database schema as SQL, exported from the Alembic migrations
├── render.yaml               Render Blueprint for the backend
└── docker-compose.yml        Runs the database, backend, and frontend together
```

---

## Quick Start with Docker

Requires Docker Desktop.

```bash
cp backend/.env.example backend/.env      # then set GROQ_API_KEY and JWT_SECRET_KEY
docker compose up --build
```

| Service | URL |
| :--- | :--- |
| Frontend | http://localhost:3000 |
| API documentation (Swagger UI) | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |

The backend container applies the migrations and adds the starter venues and events when it starts. Create an admin account once:

```bash
docker compose exec backend python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
```

---

## Local Development

### Prerequisites

- Python 3.10 or newer, and uv (`pip install uv`)
- Node.js 20 or newer
- PostgreSQL 14 or newer with the pgvector extension. The easiest way is `docker compose up -d db`, which already includes it
- A Groq API key from the [Groq Console](https://console.groq.com/) for the AI assistant

### Backend

```bash
cd backend
uv sync                                   # install dependencies from uv.lock
cp .env.example .env                      # then edit the values (see below)
uv run alembic upgrade head               # create the tables
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
uv run uvicorn api.chat:app --reload --port 8000
```

Open http://localhost:8000/docs, log in with `POST /api/auth/login`, click **Authorize**, and paste the `access_token`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

### Environment variables (`backend/.env`)

| Variable | Required | Purpose |
| :--- | :---: | :--- |
| `DATABASE_URL` | Yes | SQLAlchemy URL, for example `postgresql+psycopg://postgres:postgres@localhost:5432/event_management` |
| `JWT_SECRET_KEY` | Yes | Secret that signs login tokens. Generate with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `LLM_PROVIDER` | For chat | `anthropic`, `groq` or `openai`. The hosted site uses `anthropic` |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | For chat with Claude | Claude key and model. Hosts chat on this model |
| `ANTHROPIC_SMALL_MODEL` | No | Cheaper Claude model for visitors, attendees and the step that labels each reply |
| `GROQ_API_KEY`, `GROQ_MODEL` | For chat with Groq | Groq key and model name |
| `GEOCODING_ENABLED` | No | Look up a new venue's map position from its address with OpenStreetMap, default on |
| `CHAT_LIMIT_WINDOW_HOURS` | No | Window the chat limits are counted over, default 6 hours |
| `CHAT_LIMIT_PER_USER`, `CHAT_LIMIT_PER_GUEST`, `CHAT_LIMIT_ALL_GUESTS` | No | Messages per window for one attendee (default 50), one visitor by IP address (20), and all visitors together (300). Hosts have no limit |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Token lifetime, default 1440 (24 hours) |
| `CORS_ORIGINS` | No | Frontend addresses allowed to call the API, comma-separated |
| `APP_ENV` | No | `development`, `test`, or `production`. Production refuses a weak JWT secret |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_BASE_URL` | No | Cloudflare R2 bucket for event images. When any of them is empty, images are saved in `backend/data/uploads` instead |
| `MAX_UPLOAD_MB` | No | Largest image upload accepted, default 8 |
| `LOG_LEVEL`, `LOG_FILE` | No | Logging level and log file path |

Never commit `.env`. It is listed in `.gitignore`.

---

## API

Reading events and venues needs no login, so the public site can show them. The assistant also answers a visitor who is not logged in, but only with read-only tools. Everything that changes data needs a login, and creating or changing events, venues and users needs an `ADMIN` login. The full contract with request and response examples is in [docs/api/api-contracts.md](docs/api/api-contracts.md).

| Area | Endpoints |
| :--- | :--- |
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Events | `POST`, `GET /api/events` · `GET`, `PUT`, `DELETE /api/events/{id}` |
| Venues | `POST`, `GET /api/venues` · `GET`, `PUT /api/venues/{id}` · `GET /api/venues/availability` · `GET /api/venues/{id}/availability` |
| Registrations | `POST`, `DELETE /api/events/{id}/register` · `GET /api/events/{id}/registrations` · `GET /api/registrations/me` |
| Users (admin) | `GET`, `POST /api/users` · `GET`, `PATCH /api/users/{id}` |
| Images (admin) | `POST /api/uploads/images` |
| AI assistant | `POST /api/chat` · `GET /api/agent/runs` (admin) |

Example chat request:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"message": "Find a hackathon in Bengaluru and register me.", "session_id": "demo-1"}'
```

The reply has the answer and, under `response.tool_calls`, every tool the agent ran, in order, with its arguments, whether it worked, and what it returned. The website shows these as steps above the answer.

---

## Database

PostgreSQL with ten tables: `users`, `venues`, `events`, `registrations`, `agent_sessions`, `agent_runs`, `tool_calls`, `audit_logs`, `knowledge_documents`, `knowledge_chunks`. The design, the rules the database enforces, and the migration workflow are in [docs/database/database-design.md](docs/database/database-design.md).

```bash
uv run alembic upgrade head                                 # apply migrations
uv run alembic revision --autogenerate -m "describe change" # after changing a model
uv run python -m database.seed                              # add starter venues and events
```

Alembic is the only place where the schema is defined. For Supabase the same migrations are also kept as plain SQL in [supabase/migrations/](supabase/migrations/); [supabase/README.md](supabase/README.md) explains how those files are made and applied.

---

## Event Images

An admin uploads a picture with `POST /api/uploads/images` and gets back a `url`. That `url` is then sent as `image_url` when the event is created or updated.

Before a picture is stored the backend checks that it really is an image (JPEG, PNG, WebP or GIF, 8 MB at most), turns it upright, removes the camera metadata, shrinks it to 1600 px on its longest side and saves it as WebP. Files get a random name such as `events/2027/01/3f9a0c….webp`; the name of the uploaded file is never used.

Where the file goes depends on the settings:

- **Cloudflare R2**, when all five `R2_*` variables are set. The returned `url` points at the bucket's public address.
- **A local folder** (`backend/data/uploads`) otherwise. The API serves these files itself at `/uploads/...`. This is meant for development: on Render the folder is emptied on every deploy.

---

## Hosting

The project is hosted temporarily on free plans:

| Part | Service |
| :--- | :--- |
| Frontend | [Vercel](https://vercel.com/) |
| Backend API | [Render](https://render.com/) (Docker web service) |
| Database | [Supabase](https://supabase.com/) (PostgreSQL with pgvector) |
| Event images | [Cloudflare R2](https://developers.cloudflare.com/r2/) |

This may move to AWS or another cloud provider based on mentor feedback. Nothing in the code depends on these providers: the backend is a Docker image, the database is plain PostgreSQL, and R2 is used through the standard S3 API.

Set the services up in this order, because each one needs a value from the one before.

### 1. Supabase (database)

1. Create a project and note the database password.
2. Open **Connect** and copy the **transaction pooler** connection string (port 6543). The session pooler (port 5432) works too. The direct connection does not: it is IPv6 only unless the project has Supabase's paid IPv4 add-on, and Render cannot reach it.
3. Nothing else is needed: the backend creates the tables on its first start. To create them by hand instead, see [supabase/README.md](supabase/README.md).

### 2. Cloudflare R2 (images)

1. Create a bucket.
2. In the bucket's settings turn on public access (the `r2.dev` development URL, or a custom domain). That address is `R2_PUBLIC_BASE_URL`.
3. Create an R2 API token with **Object Read & Write** permission for this bucket. It gives the access key ID and the secret access key.
4. The account ID is shown on the R2 overview page.

### 3. Render (backend)

1. In the Render dashboard choose **New > Blueprint** and pick this repository. Render reads [render.yaml](render.yaml) and builds `backend/Dockerfile`.
2. Fill in the values it asks for:

| Variable | Value |
| :--- | :--- |
| `DATABASE_URL` | The Supabase pooler connection string with the database password filled in. `postgresql://...` is accepted as it is |
| `CORS_ORIGINS` | The address of the Vercel site: `https://event-ai-infosys.vercel.app` |
| `ANTHROPIC_API_KEY` | Claude key for the AI assistant |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_BASE_URL` | From the Cloudflare step |
| `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD` | Email and password (8 characters or more) of the first admin account |

`APP_ENV=production`, `LLM_PROVIDER=anthropic`, the two Claude models, the chat limits and `MAX_UPLOAD_MB=8` are set by the blueprint, and `JWT_SECRET_KEY` is generated by Render.

Every time the container starts it applies the database migrations, adds the starter venues and events if they are missing, and then starts the API on the port Render gives it. The health check is `GET /health`.

On the free plan the service sleeps after about 15 minutes without requests, so the first request after a pause is slow.

### 4. Vercel (frontend)

1. Import the repository and set **Root Directory** to `frontend`. Vercel detects Next.js by itself.
2. Add the environment variable `NEXT_PUBLIC_API_URL`: the address of the Render service followed by `/api`, for this project `https://event-ai-infosys.onrender.com/api`.
3. Deploy, then put the address Vercel gives the site into `CORS_ORIGINS` on Render.

`NEXT_PUBLIC_API_URL` is built into the site, so redeploy on Vercel after changing it.

---

## Testing

```bash
cd backend
uv run pytest
```

The tests need no database server, no API key, and no network: they run on an in-memory database, and the agent tests use a scripted stand-in for the LLM.

| Test file | Covers |
| :--- | :--- |
| `test_config.py`, `test_security.py` | Settings, password hashing, JWT |
| `test_models.py`, `test_agent_models.py`, `test_migrations.py`, `test_seed.py` | Tables, constraints, migrations, seed data |
| `test_auth_service.py`, `test_auth_api.py`, `test_users_api.py` | Registration, login, roles, user management |
| `test_venue_service.py`, `test_venues_api.py` | Venues and availability |
| `test_event_service.py`, `test_events_api.py` | Events and booking rules |
| `test_registration_service.py`, `test_registrations_api.py` | Registrations and capacity |
| `test_image_service.py`, `test_uploads_api.py` | WebP conversion, R2 and local storage, the upload endpoint |
| `test_supabase_sql.py` | The SQL exported for Supabase |
| `test_tools.py`, `test_agent_flow.py` | Agent tools, multi-step workflow, permissions in chat |
| `test_cors.py` | Browser access from the frontend |

Frontend checks:

```bash
cd frontend
npm run lint
npm run build
```

---

## Documentation

| Document | Contents |
| :--- | :--- |
| [docs/api/api-contracts.md](docs/api/api-contracts.md) | Every endpoint with examples and error codes |
| [docs/database/database-design.md](docs/database/database-design.md) | Tables, constraints, migrations, seed data |
| [docs/development/setup-guide.md](docs/development/setup-guide.md) | Step-by-step local setup and troubleshooting |
| [docs/development/git-workflow.md](docs/development/git-workflow.md) | Branches, commit messages, pull requests |
| [docs/development/contribution-guidelines.md](docs/development/contribution-guidelines.md) | Code style and review checklist |
| [docs/team-guidelines/](docs/team-guidelines/) | One guide per module owner |

---

## Team

**Infosys Springboard AI Internship — Team B**

| Who | Module | Code |
| :--- | :--- | :--- |
| [Chethan](https://github.com/Chethan-4255) | Team lead, full stack. Database and authentication, and worked on most of the rest: the website, the AI agent and its tools, integration, Docker, hosting and fixes across the project | `backend/core/`, `backend/database/`, `backend/models/`, `backend/api/auth.py`, `backend/api/users.py` |
| [Eshani](https://github.com/Esha034) | Backend APIs | `backend/api/`, `backend/schemas/`, `backend/services/` |
| [Divya](https://github.com/divyapatil5259-wq) | AI agent | `backend/agent/`, `backend/tools/` |
| [Ojaswini](https://github.com/OjaswiniChaitanya) | RAG / knowledge base | `backend/rag/` |
| [Kalaiselvam](https://github.com/tkkalaiselvam-droid) | Frontend | `frontend/src/` |
| [Keerthana](https://github.com/kuchikeerthana-eng) | Frontend | `frontend/src/` |

We thank our Infosys Springboard mentors for their guidance throughout this project.
