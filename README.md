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
| Testing | Pytest, FastAPI TestClient |
| Packaging | uv (`pyproject.toml` + `uv.lock`), npm |
| Containers | Docker, Docker Compose |

---

## Current Status

| Area | Status | Notes |
| :--- | :---: | :--- |
| Registration, login, JWT, roles | ✅ | `/api/auth/*`, admin-only checks on protected endpoints |
| User management | ✅ | Admin can list, create, promote, and suspend users |
| Event API | ✅ | Create, search, view, update, cancel |
| Venue API | ✅ | Create, list, view, update, availability check |
| Registration API | ✅ | Register, cancel, my registrations, participant list |
| Database | ✅ | 10 tables, constraints, Alembic migrations, seed script |
| AI agent | ✅ | 9 tools, multi-step workflows, acts for the logged-in user |
| Policy questions (RAG) | ✅ | Semantic search in PostgreSQL with pgvector, over built-in policy text |
| Backend tests | ✅ | Unit, API, agent, and migration tests |
| Docker | ✅ | Dockerfiles and `docker-compose.yml` (PostgreSQL + backend + frontend) |
| Frontend pages | 🟡 | App shell and several pages are built with sample data; pages are not yet connected to the API |
| Agent run history in the database | 🟡 | Tables exist; the agent currently logs runs to a file and returns them in the chat response |
| Policy documents as files | ⏳ | Planned; the policy texts are still written inside the code |
| End-to-end browser tests | ⏳ | Planned (Playwright) |
| Cloud deployment | ⏳ | Planned |

---

## Repository Layout

```text
├── backend/                  FastAPI + LangGraph backend
│   ├── agent/                LangGraph graph, nodes, prompts, logged-in user context
│   ├── api/                  Routers: auth, events, venues, registrations, users, chat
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
| `GROQ_API_KEY` | For chat | Groq key used by the agent |
| `GROQ_MODEL` | No | Groq model name |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | Token lifetime, default 1440 (24 hours) |
| `CORS_ORIGINS` | No | Frontend addresses allowed to call the API, comma-separated |
| `APP_ENV` | No | `development`, `test`, or `production`. Production refuses a weak JWT secret |
| `LOG_LEVEL`, `LOG_FILE` | No | Logging level and log file path |

Never commit `.env`. It is listed in `.gitignore`.

---

## API

Every endpoint needs a login except `/health`, `/api/auth/register`, and `/api/auth/login`. The full contract with request and response examples is in [docs/api/api-contracts.md](docs/api/api-contracts.md).

| Area | Endpoints |
| :--- | :--- |
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Events | `POST`, `GET /api/events` · `GET`, `PUT`, `DELETE /api/events/{id}` |
| Venues | `POST`, `GET /api/venues` · `GET`, `PUT /api/venues/{id}` · `GET /api/venues/availability` · `GET /api/venues/{id}/availability` |
| Registrations | `POST`, `DELETE /api/events/{id}/register` · `GET /api/events/{id}/registrations` · `GET /api/registrations/me` |
| Users (admin) | `GET`, `POST /api/users` · `GET`, `PATCH /api/users/{id}` |
| AI assistant | `POST /api/chat` |

Example chat request:

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"message": "Find an AI workshop and register me.", "session_id": "demo-1"}'
```

---

## Database

PostgreSQL with ten tables: `users`, `venues`, `events`, `registrations`, `agent_sessions`, `agent_runs`, `tool_calls`, `audit_logs`, `knowledge_documents`, `knowledge_chunks`. The design, the rules the database enforces, and the migration workflow are in [docs/database/database-design.md](docs/database/database-design.md).

```bash
uv run alembic upgrade head                                 # apply migrations
uv run alembic revision --autogenerate -m "describe change" # after changing a model
uv run python -m database.seed                              # add starter venues and events
```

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

| Module | Code |
| :--- | :--- |
| Database & Authentication | `backend/core/`, `backend/database/`, `backend/models/`, `backend/api/auth.py`, `backend/api/users.py` |
| Backend APIs | `backend/api/`, `backend/schemas/`, `backend/services/` |
| AI Agent | `backend/agent/`, `backend/tools/` |
| RAG / Knowledge Base | `backend/rag/` |
| Frontend | `frontend/src/` |

We thank our Infosys Springboard mentors for their guidance throughout this project.
