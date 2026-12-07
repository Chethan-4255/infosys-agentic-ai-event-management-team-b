# 📁 Monorepo Folder Structure & File Inventory

This document details the complete annotated directory structure of the **AI Event Management System** monorepo (`infosys-agentic-ai-event-management-team-b`).

---

## 1. Top-Level Monorepo Architecture

The repository is structured as a two-tier monorepo separating client-side presentation from AI service orchestration, backed by a shared documentation repository:

```text
infosys-agentic-ai-event-management-team-b/
├── frontend/                  # Next.js 16 Web Application (App Router, Tailwind v4)
├── backend/                   # FastAPI, LangGraph, Groq, PostgreSQL (pgvector) Service
├── docs/                      # Centralized Project & Architecture Documentation
├── supabase/                  # Database schema as SQL, exported from the Alembic migrations
├── render.yaml                # Render Blueprint for the backend
├── docker-compose.yml         # Runs PostgreSQL, the backend, and the frontend together
├── .gitignore                 # Git ignore rules for Node, Python, and local artifacts
├── AGENTS.md                  # Development instructions & Next.js agent constraints
└── README.md                  # Monorepo landing page and project overview
```

---

## 2. Root Files

| File | Purpose |
| :--- | :--- |
| `README.md` | Master project README containing overview, 21-section system documentation, setup instructions, architecture summary, and team details. |
| `AGENTS.md` | Guidance rules for autonomous AI coding agents, including Next.js 16 App Router deprecation warnings and visualization preferences. |
| `.gitignore` | Standardized ignore list covering `node_modules/`, Next.js build artifacts (`.next/`), Python virtual environments (`.venv/`), `__pycache__/`, SQLite database files (`*.db`), local data such as uploaded images (`data/`), and `.env` secret files. |

---

## 3. Frontend Application (`frontend/`)

The frontend is built with **Next.js 16.4.6**, **React 19.3.0**, **TypeScript 5**, and **Tailwind CSS v4.3.3**.

```text
frontend/
├── public/
│   └── images/                           # Pictures that ship with the site, all WebP
│       ├── hero.webp, host.webp, auth.webp
│       ├── events/                       # Pictures used by the seeded events
│       └── venues/                       # Pictures shared out among the venues
│
├── src/
│   ├── app/                              # Next.js App Router root
│   │   ├── (site)/                       # Route Group: the public site (navigation bar, footer, assistant)
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx                  # Home: hero, assistant box, upcoming events, map of India, team
│   │   │   ├── events/
│   │   │   │   ├── page.tsx              # Event list with search and filters
│   │   │   │   └── [id]/page.tsx         # Event details and the registration box
│   │   │   ├── venues/page.tsx           # Venue list, filtered by state
│   │   │   └── registrations/page.tsx    # A user's registrations (needs log in)
│   │   │
│   │   ├── (auth)/                       # Route Group: attendee log in and sign up
│   │   │   ├── layout.tsx
│   │   │   ├── login/page.tsx
│   │   │   └── register/page.tsx
│   │   │
│   │   ├── admin/                        # Host console, ADMIN accounts only
│   │   │   ├── login/page.tsx            # Host log in
│   │   │   └── (console)/                # Pages behind the ADMIN check
│   │   │       ├── layout.tsx
│   │   │       ├── page.tsx              # Overview
│   │   │       ├── events/page.tsx       # Event list and the create-event form with picture upload
│   │   │       ├── users/page.tsx        # User accounts
│   │   │       └── agent-activity/page.tsx  # Runs of the AI agent
│   │   │
│   │   ├── globals.css                   # Design tokens and shared component classes (Tailwind CSS v4)
│   │   └── layout.tsx                    # Root layout: fonts and the auth provider
│   │
│   ├── components/
│   │   ├── site/                         # SiteHeader, SiteFooter, ChatWidget (the assistant), ToolSteps
│   │   ├── home/                         # AssistantSection, IndiaExplorer, IndiaMap, TeamSection
│   │   ├── events/                       # EventCard, EventDetail, RegistrationPanel
│   │   ├── venues/                       # VenueCard
│   │   ├── ui/                           # Photo, GitHubMark
│   │   └── admin/                        # AdminShell
│   │
│   ├── context/                          # AuthContext (the logged-in user), ChatContext (the conversation)
│   ├── lib/                              # format.ts, validate.ts, useLoad.ts
│   ├── services/                         # Every call to the API: auth, events, registrations, assistant, images
│   ├── data/                             # City coordinates and state shapes for the map
│   └── types/                            # Shared TypeScript types
│
├── eslint.config.mjs                     # ESLint configuration with Next.js rules
├── next.config.ts                        # Next.js compiler and build configuration
├── package.json                          # Node dependencies, project metadata, and scripts
├── README.md                             # Frontend-specific development documentation
└── tsconfig.json                         # TypeScript compiler options (paths, strict mode)
```

---

## 4. Backend Service (`backend/`)

The backend is built with **FastAPI**, **LangGraph**, **LangChain Groq**, and **PostgreSQL** (through SQLAlchemy). The knowledge base is stored in the same database with the **pgvector** extension.

```text
backend/
├── agent/                                # LangGraph Agent Implementation
│   ├── context.py                        # The logged-in user the agent acts for
│   ├── graph.py                          # Compiles StateGraph and executes agent turns with MemorySaver
│   ├── nodes.py                          # Implements agent_node, tool_node, format_output_node, error_node
│   ├── prompts.py                        # System instructions and structured output formatting prompts
│   └── state.py                          # Defines AgentState TypedDict and AgentResponse Pydantic model
│
├── api/                                  # HTTP REST Interface
│   ├── chat.py                           # The FastAPI app: mounts routers, POST /api/chat, GET /health
│   ├── auth.py                           # /api/auth/register, /login, /me
│   ├── events.py                         # /api/events
│   ├── venues.py                         # /api/venues and availability
│   ├── registrations.py                  # Register, cancel, list registrations
│   ├── users.py                          # /api/users (admin)
│   ├── uploads.py                        # /api/uploads/images (admin) and /uploads/{key}
│   ├── deps.py                           # DbSession, CurrentUser, AdminUser dependencies
│   └── errors.py                         # Maps service errors to HTTP status codes
│
├── core/                                 # Configuration & Security
│   ├── config.py                         # Settings read from .env (database URL, JWT, CORS, image storage)
│   └── security.py                       # bcrypt password hashing and JWT tokens
│
├── database/                             # Relational Data & Storage
│   ├── base.py                           # SQLAlchemy declarative base and constraint naming
│   ├── session.py                        # Engine, get_db dependency, session_scope
│   ├── types.py                          # UTC datetime column type and time helpers
│   ├── seed.py                           # Starter venues, events, and admin user
│   ├── supabase_sql.py                   # Writes the migrations as SQL for Supabase
│   └── migrations/                       # Alembic migration scripts
│
├── models/                               # SQLAlchemy ORM models (one file per table group)
├── schemas/                              # Pydantic request and response models
├── services/                             # Business rules shared by the API and the agent tools
│   ├── image_service.py                  # Checks an uploaded picture and converts it to WebP
│   └── storage.py                        # Cloudflare R2 and local-folder image storage
│
├── observability/                        # Logging & Telemetry
│   └── logger.py                         # ContextVar session_id logger, rotating file writer, execution timers
│
├── rag/                                  # Retrieval-Augmented Generation
│   └── knowledge.py                      # pgvector search, bge-small embeddings (fastembed), policy seed data, RAG tool
│
├── tests/                                # Automated Test Suite (pytest)
│   ├── conftest.py                       # db_session, client, and patched_session_factory fixtures
│   ├── factories.py                      # Helpers that build users, venues, events, registrations
│   └── test_*.py                         # Unit, API, agent, and migration tests
│
├── tools/                                # LangChain Action Tools (@tool)
│   ├── event_tools.py                    # search_events, create_event, update_event, cancel_event, details
│   ├── registration_tools.py             # register_participant, cancel_registration
│   ├── venue_tools.py                    # check_venue_availability
│   └── serializers.py                    # Date parsing and JSON-ready tool results
│
├── .env.example                          # Environment configuration template
├── alembic.ini                           # Migration configuration
├── Dockerfile                            # Backend container image
├── README.md                             # Backend-specific architecture and setup guide
├── pyproject.toml                        # Python dependencies (managed with uv)
└── uv.lock                               # Exact pinned versions
```

---

## 5. Documentation Directory (`docs/`)

The `docs/` tree houses all specifications, architecture diagrams, database schemas, and contribution guides:

```text
docs/
├── api/
│   └── api-contracts.md                  # Comprehensive API specification for existing & planned endpoints
│
├── architecture/
│   ├── folder-structure.md               # Annotated monorepo tree (this file)
│   ├── integration-flow.md               # Frontend-backend integration guide, CORS, and sequence flows
│   └── system-overview.md                # High-level architecture, Mermaid diagrams, and design patterns
│
├── database/
│   └── database-design.md                # PostgreSQL schema, ER diagram, constraints, migrations, seed data
│
├── development/
│   └── contributing.md                   # Git branching strategy, PR etiquette, and coding conventions
│
└── team-guidelines/                      # Team operational processes & internship deliverables
```

---

## 6. Directory Roles & Coding Conventions

### File Naming Conventions
- **Frontend**:
  - Next.js special files use lowercase: `page.tsx`, `layout.tsx`, `globals.css`.
  - React components use PascalCase: `SiteHeader.tsx`, `EventCard.tsx`.
  - Route groups use parentheses: `(site)`, `(auth)`, `(console)` to organize routes without adding path segments.
  - Dynamic route parameters use square brackets: `[id]/page.tsx`.
- **Backend**:
  - Python files use `snake_case`: `event_tools.py`, `chat.py`, `knowledge.py`.
  - Pydantic models use PascalCase: `AgentResponse`, `ChatRequest`, `ChatResponse`.
  - LangChain tools use descriptive verbs in `snake_case`: `create_event`, `search_event_knowledge`.

### Import Hygiene
- In `backend/`, all imports are absolute relative to the `backend/` root directory (e.g., `from database.db import get_db_connection`).
- In `frontend/`, imports use relative paths or configured TypeScript path aliases.
- Neither frontend nor backend files reference each other's files directly; communication occurs exclusively over HTTP REST.
