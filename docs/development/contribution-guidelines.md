# Project Contribution Guidelines

Welcome to the **AI Event Management System** contribution guidelines. This document outlines our coding standards, architectural conventions, file organization, testing rules, and PR review procedures.

Every team member is expected to adhere to these guidelines to ensure clean, maintainable, and robust code across both the Python backend and Next.js frontend.

---

## 1. Monorepo File Organization

To keep the repository orderly, follow this directory layout when adding new features or components:

```text
infosys-agentic-ai-event-management-team-b/
├── backend/
│   ├── agent/                # LangGraph nodes, agent state, system prompts, graph compilation
│   │   ├── graph.py          # StateGraph definition & MemorySaver binding
│   │   ├── nodes.py          # Agent reasoning node, tool executor, output formatter, error node
│   │   ├── prompts.py        # System prompt templates & structured output prompts
│   │   └── state.py          # AgentState TypedDict & AgentResponse Pydantic models
│   ├── api/                  # FastAPI routers, request/response models, middleware
│   │   ├── __init__.py
│   │   └── chat.py           # POST /api/chat, GET /health, lifespan event handlers
│   ├── database/             # SQLAlchemy session, Alembic migrations, seed script
│   │   └── db.py             # Schema creation, transactions, conflict query helpers
│   ├── documents/            # Raw policy markdown files for RAG ingestion
│   ├── observability/        # Structured logging, timing utilities, ContextVar session tracing
│   │   └── logger.py         # Logger setup, JSON log formatter, execution context manager
│   ├── rag/                  # ChromaDB vector store initialization and semantic retrieval
│   │   └── knowledge.py      # Chroma client, ONNX MiniLM embedding function, search_event_knowledge tool
│   ├── tests/                # Pytest suites covering tools, DB constraints, RAG, and API
│   │   └── test_*.py         # Unit, API, agent, and migration tests
│   ├── tools/                # LangChain @tool functions callable by LLM agent
│   │   ├── event_tools.py    # search_events, create_event, update_event, cancel_event, get_event_details
│   │   ├── registration_tools.py # register_participant, cancel_registration
│   │   └── venue_tools.py    # check_venue_availability
│   ├── .env.example          # Template environment file
│   └── pyproject.toml        # Backend Python dependencies
├── frontend/
│   ├── public/               # Static icons, SVG assets, public images
│   ├── src/
│   │   ├── app/              # Next.js 16 App Router pages and route layouts
│   │   │   ├── (auth)/       # Attendee log in and sign up: /login, /register
│   │   │   ├── (site)/       # Public site with the navigation bar and the assistant button
│   │   │   │   ├── page.tsx  # / home page
│   │   │   │   ├── events/   # /events list and /events/[id] detail view
│   │   │   │   ├── venues/   # /venues
│   │   │   │   └── registrations/ # /registrations, a user's own registrations
│   │   │   ├── admin/        # Host console: /admin/login, /admin, /admin/events, /admin/users, /admin/agent-activity
│   │   │   ├── globals.css   # Design tokens & Tailwind CSS v4 component classes
│   │   │   └── layout.tsx    # Root layout with font definitions
│   │   ├── components/       # Reusable React UI components
│   │   │   ├── site/         # SiteHeader.tsx, SiteFooter.tsx, ChatWidget.tsx, ToolSteps.tsx
│   │   │   ├── home/         # The map of India on the home page
│   │   │   ├── events/       # Event card, event details, registration box
│   │   │   ├── venues/       # Venue card
│   │   │   ├── ui/           # Photo.tsx
│   │   │   └── admin/        # AdminShell.tsx
│   │   ├── services/         # Every call to the API
│   │   └── data/             # City coordinates and map data
│   ├── package.json          # Frontend dependencies & npm scripts
│   └── tsconfig.json         # Strict TypeScript configuration
└── docs/                     # Architectural, database, API, and development docs
    ├── api/                  # API specification and contract docs
    ├── architecture/         # High-level architecture and agent flow diagrams
    ├── database/             # PostgreSQL schema and entity relationship diagram
    └── development/          # setup-guide.md, git-workflow.md, contribution-guidelines.md
```

### Where Should Your New File Go?
- **Adding a new agent tool?** Place the tool function in `backend/tools/<module>_tools.py` and register it in `backend/agent/nodes.py`.
- **Adding a new database table?** Add a model in `backend/models/`, then create a migration with `uv run alembic revision --autogenerate -m "..."`. Put queries and rules in `backend/services/`.
- **Adding a new policy document for RAG?** Add the text to `DEFAULT_KNOWLEDGE_DOCUMENTS` in `backend/rag/knowledge.py` or place a markdown file in `backend/documents/`.
- **Adding a new UI component?** Place it inside `frontend/src/components/<category>/<ComponentName>.tsx`.
- **Adding a new route?** A public page goes in `frontend/src/app/(site)/<route-name>/page.tsx`, a host page in `frontend/src/app/admin/(console)/<route-name>/page.tsx`.

---

## 2. Code Style & Standards

### Python Standards (Backend)

1. **PEP 8 Compliance**: Follow PEP 8 guidelines for formatting, indentation (4 spaces), and naming conventions.
2. **Type Annotations**:
   - Every function signature **must** have explicit argument and return type hints.
   - Use `from __future__ import annotations` at the top of every module to support modern union syntax (e.g., `str | None` instead of `Optional[str]`).
   ```python
   from __future__ import annotations
   from typing import Any

   def calculate_discount(price: float, discount_percent: float = 0.0) -> float:
       """Calculate the discounted price given base price and percentage."""
       if discount_percent < 0 or discount_percent > 100:
           raise ValueError("Discount must be between 0 and 100.")
       return round(price * (1.0 - (discount_percent / 100.0)), 2)
   ```
3. **Docstrings**:
   - Provide clear docstrings for all modules, classes, and public functions.
   - For LangChain `@tool` functions, write descriptive docstrings because **the Groq LLM uses the docstring for tool selection and reasoning**.
4. **Pydantic v2**:
   - Use `pydantic.BaseModel` with explicit `Field(..., description=...)` annotations for request payloads and tool input schemas.
   - Do not use deprecated Pydantic v1 methods (e.g., use `.model_dump()` instead of `.dict()`).
5. **Database Transaction Safety**:
   - Use the SQLAlchemy ORM (`select(...)`, `session.add(...)`). Never build SQL by joining strings.
   - In endpoints take a session from the `DbSession` dependency; in tools and scripts use `with session_scope() as session:`. Put rules that span several rows in a service function.
6. **Observability**:
   - Use the application logger: `logger = get_logger(__name__)`.
   - Never use bare `print()` statements in backend code.
   - Use `with log_execution(logger, "action_name", metadata=...):` around significant operations.

---

### TypeScript & React Standards (Frontend)

1. **Strict TypeScript Mode**:
   - All code must pass `tsc` with zero errors under `strict: true`.
   - Avoid using `any`. Define explicit interfaces or types for props, state, and API models.
   ```typescript
   interface EventCardProps {
     id: number;
     title: string;
     category: "conference" | "workshop" | "networking" | "general";
     startTime: string;
     capacity: number;
     availableSeats: number;
     onRegister?: (eventId: number) => void;
   }
   ```
2. **Next.js 16 & React 19 Conventions**:
   - Mark client-interactive components explicitly with `"use client";` at the very top of the file (e.g., components with `useState`, `useEffect`, or event handlers).
   - Use standard Next.js `<Link href="...">` for client-side navigation.
   - Use Next.js layout composition rather than manually re-rendering navigation on every page.
3. **Tailwind CSS v4 Utility Classes**:
   - Use Tailwind utility classes for all styling. Avoid custom arbitrary inline CSS styles where utilities exist.
   - Ensure color palettes match our design system (primarily `slate-` for neutrals and `indigo-` for primary brand accents).
   - Ensure responsive design using `sm:`, `md:`, and `lg:` breakpoints.
4. **Icons**: Use icons exclusively from `lucide-react` to maintain visual consistency across all pages.

---

## 3. High-Traffic Shared Files & Coordination Rules

Because 6 team members work on different modules simultaneously, certain files are touched by multiple sub-teams. Modifying these files requires **advance coordination** to avoid severe merge conflicts.

> [!IMPORTANT]
> Always notify the team in chat before altering any of the following shared files:

### Shared File Coordination Matrix

| File Path | Responsible Subsystems | Why It Is Shared | Coordination Rule |
| :--- | :--- | :--- | :--- |
| `backend/models/` and `backend/database/migrations/` | Database, Backend, Tools, Auth | Define the database schema and how it changes. | **Notify Database Lead**. Every model change needs a migration in the same pull request. |
| `backend/agent/nodes.py` | Agentic AI, Tools, RAG | Contains `ALL_TOOLS` list, `TOOLS_BY_NAME`, intent classifier, and LLM reasoning node. | **Notify Agent Lead**. When adding a new tool, only append your tool to `ALL_TOOLS`. Do not modify other tool bindings or prompts without discussion. |
| `backend/api/chat.py` | Backend, Agent, Observability, Auth | FastAPI application entry point, route definitions (`/api/chat`, `/health`), and lifespan handlers. | **Notify Backend Lead**. Any middleware (CORS, Auth) or route changes must preserve existing request/response contracts. |
| `frontend/src/components/site/SiteHeader.tsx` | Frontend, Auth | The public navigation bar: page links, log in and sign up, the user's name and log out. | Coordinate with Auth team when changing how the logged-in user is read. |
| `frontend/src/components/admin/AdminShell.tsx` | Frontend, All Subsystems | The host console frame: its side navigation and the ADMIN access check. | If adding a navigation link, make sure the page exists before merging. |

---

## 4. Testing Requirements

A PR will **not** be merged without passing tests.

### Backend Testing (`backend/tests/`)
1. **Run existing tests**:
   ```bash
   cd backend
   uv run pytest
   ```
   All tests must pass.
2. **Adding tests for new tools or logic**:
   - Every new LangChain tool must have accompanying tests in `backend/tests/` covering:
     - **Happy path**: Standard valid input producing expected output.
     - **Constraint violation**: E.g., time overlap, capacity exceeded, duplicate participant registration.
     - **Input validation failure**: Invalid datetime formats, negative capacity, blank fields.
3. **Database isolation in tests**:
   - Use the `db_session` and `client` fixtures from `tests/conftest.py`. Each test gets a fresh in-memory database, so tests never touch your real data.

### Frontend Verification
1. **Linter Check**:
   ```bash
   cd frontend
   npm run lint
   ```
   Must complete with zero ESLint warnings or errors.
2. **Build Check**:
   ```bash
   cd frontend
   npm run build
   ```
   Verifies that TypeScript compiles and all static pages bundle cleanly.

---

## 5. Documentation Requirements

High-quality documentation is a first-class deliverable for this project.

1. **Tool Docstrings**: Every `@tool` in `backend/tools/` must include a detailed docstring explaining:
   - What the tool does.
   - The required and optional input arguments.
   - The structure of the returned dictionary (`success`, `data`, `error`).
2. **Architecture & API Documentation**:
   - When adding a new API endpoint, document the request payload, response schema, and status codes in `docs/api/`.
   - When altering database schemas, update the schema documentation in `docs/database/`.
3. **Distinguish Implemented vs Planned Features**:
   - Never claim an unimplemented feature is working in documentation.
   - Use clear badges or callouts:
     - ✅ **IMPLEMENTED**
     - 🟡 **STUB / IN PROGRESS**
     - ⏳ **PLANNED**

---

## 6. Pull Request (PR) Checklist

Before clicking **"Create Pull Request"**, verify every item on this checklist:

- [ ] **Tests Pass**: `cd backend && uv run pytest` passes with zero failures.
- [ ] **Linter Passes**: `cd frontend && npm run lint` passes with zero errors.
- [ ] **Build Succeeds**: `cd frontend && npm run build` completes without errors.
- [ ] **No Secrets Committed**: Verified with `git status` that `.env`, API keys, or private tokens are not staged.
- [ ] **No Artifacts Committed**: Verified that `data/chroma_db/`, `logs/*.log`, or `node_modules/` are not staged.
- [ ] **Conventional Commit Messages**: All commits follow `type(scope): description`.
- [ ] **Branch Synced**: Branch has been rebased onto latest `origin/main` (`git fetch origin && git rebase origin/main`).
- [ ] **Documentation Updated**: Relevant markdown files in `docs/` and docstrings have been updated.
- [ ] **Shared Files Coordinated**: Notified teammates if touching `db.py`, `nodes.py`, `chat.py`, or layout components.

---

## 7. Code Review Process

1. **Submit PR**: Assign at least one reviewer from the relevant functional area.
2. **Automated / Manual Review**: Reviewers inspect the diff for:
   - Architectural fit and adherence to monorepo structure.
   - Error handling (graceful failures instead of unhandled 500 errors).
   - SQL and state safety.
3. **Addressing Feedback**:
   - Make requested changes in your feature branch.
   - Commit changes with clear messages (`fix(agent): handle empty search result`).
   - Push to your remote branch to update the PR automatically.
4. **Approval & Merge**:
   - Once approved, perform a **Squash and merge**.
   - Delete the feature branch on GitHub to keep the repository uncluttered.
