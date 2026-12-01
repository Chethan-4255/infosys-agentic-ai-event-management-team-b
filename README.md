# 🎯 Smart Event Management System — Multi-Agent AI Platform

[![Infosys Springboard AI Internship](https://img.shields.io/badge/Infosys_Springboard-AI_Internship_2026-blue.svg)](https://springboard.infosys.com/)
[![Team](https://img.shields.io/badge/Team-Team_B-indigo.svg)](#21-team-information)
[![Frontend Next.js](https://img.shields.io/badge/Next.js-16.4.6-black.svg?logo=next.js)](https://nextjs.org/)
[![Backend FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2.50+-orange.svg)](https://langchain-ai.github.io/langgraph/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-blue.svg?logo=typescript)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4.3.3-38B2AC.svg?logo=tailwind-css)](https://tailwindcss.com/)
[![Database](https://img.shields.io/badge/Database-SQLite_3-003B57.svg?logo=sqlite)](https://www.sqlite.org/)
[![Vector Store](https://img.shields.io/badge/Vector_Store-ChromaDB_1.0+-green.svg)](https://www.trychroma.com/)

> [!NOTE]
> **Project Status: Active Development (Prototype / Foundation Phase)**
> This platform is currently an intern development prototype developed under the **Infosys Springboard AI Internship Program (Team B)**. It is **not** currently certified for production deployment.

---

## Table of Contents

1. [Project Title & Highlights](#1-project-title--highlights)
2. [Project Overview](#2-project-overview)
3. [Problem Statement](#3-problem-statement)
4. [Objectives and Significance](#4-objectives-and-significance)
5. [System Architecture](#5-system-architecture)
6. [Technology Stack](#6-technology-stack)
7. [Main Features](#7-main-features)
8. [Repository Folder Structure](#8-repository-folder-structure)
9. [Team Module Responsibilities](#9-team-module-responsibilities)
10. [Prerequisites](#10-prerequisites)
11. [Frontend Installation and Execution](#11-frontend-installation-and-execution)
12. [Backend Installation and Execution](#12-backend-installation-and-execution)
13. [Environment Configuration](#13-environment-configuration)
14. [API Documentation](#14-api-documentation)
15. [Database Setup](#15-database-setup)
16. [Testing Instructions](#16-testing-instructions)
17. [Docker Instructions](#17-docker-instructions)
18. [Git Branching Workflow](#18-git-branching-workflow)
19. [Contribution Guidelines](#19-contribution-guidelines)
20. [Development Roadmap](#20-development-roadmap)
21. [Team Information](#21-team-information)

---

## 1. Project Title & Highlights

**Smart Event Management System — Multi-Agent AI Platform**

An end-to-end intelligent enterprise event orchestration suite combining modern web interfaces with stateful Agentic AI workflows. The platform couples a responsive Next.js 16 portal with a LangGraph multi-agent reasoning engine, Groq LPU inference, SQLite transaction-locked datastore, and a local ChromaDB Retrieval-Augmented Generation (RAG) vector index.

---

## 2. Project Overview

Developed as part of the **Infosys Springboard AI Internship (Team B)**, this project demonstrates how collaborative multi-agent systems and retrieval-augmented reasoning can automate the complex lifecycle of enterprise and campus events.

The monorepo unites:
- **`frontend/`**: Modern Next.js 16 App Router application styled with Tailwind CSS v4 and Lucide React icons.
- **`backend/`**: FastAPI REST application orchestrating stateful LangGraph agent workflows, database tools, ChromaDB RAG, and execution logging.

A team of 6 engineers collaborated across distinct technical domains: Frontend Engineering, Backend API Development, Agentic AI Workflows, RAG & Knowledge Engineering, Database Systems, and Authentication & Security.

---

## 3. Problem Statement

Traditional enterprise event management suffers from severe operational fragmentation:
- **Scheduling Conflicts**: Overlapping venue bookings, unverified room capacities, and scheduling collisions caused by manual spreadsheet tracking.
- **Repetitive Administrative Work**: Manual confirmation emails, tedious cancellation handling, and manual participant headcounts.
- **Disconnected Knowledge**: Policy documents (refunds, AV guidelines, cancellation fees, accessibility) sit buried in static PDFs, creating high ticket queues for routine queries.
- **Rigid Interfaces**: Existing forms offer no semantic flexibility; administrators and attendees cannot simply converse in natural language to schedule, inquire, or adjust bookings.

---

## 4. Objectives and Significance

The Smart Event Management System addresses these challenges by introducing:
1. **Conversational Event Lifecycle Automation**: Users can query, schedule, modify, and cancel events using natural language prompts.
2. **Deterministic Conflict Resolution**: Behind the AI reasoning layer, strict SQLite transactional locks (`BEGIN IMMEDIATE`) verify venue availability, operating hours, and room capacities.
3. **Retrieval-Augmented Policy QA**: A local ChromaDB vector store indexes operational guidelines, enabling instantaneous, grounded answers with citations.
4. **Stateful Multi-Turn Memory**: LangGraph `MemorySaver` preserves context across conversational turns per session ID.
5. **Architectural Decoupling**: A clean monorepo architecture allowing frontend and backend layers to evolve independently while adhering to typed API schemas.

---

## 5. System Architecture

```text
+----------------------------------------------------------------------------------+
|                               Next.js 16 Frontend                                |
|  - App Router (React 19, TypeScript)     - Tailwind CSS v4 Layouts               |
|  - EventAI Portal Shell (Navbar/Sidebar) - Stubs: Dashboard, Events, Venues, AI  |
+----------------------------------------------------------------------------------+
                                         │
                               HTTP / JSON (REST)
                                         │
                                         ▼
+----------------------------------------------------------------------------------+
|                               FastAPI REST Backend                               |
|  - POST /api/chat                       - GET /health                            |
|  - Session ContextVar Logging           - Pydantic v2 Request/Response Validation|
+----------------------------------------------------------------------------------+
                                         │
                                         ▼
+----------------------------------------------------------------------------------+
|                            LangGraph Agent Workflow                              |
|                                                                                  |
|       [START] ──► ( agent_node: Groq LLM Reasoning )                             |
|                           │                  ▲                                   |
|               Has Tool    │                  │ Output                            |
|                 Calls     ▼                  │ Results                           |
|                    ( tool_node ) ────────────┘                                   |
|                           │                                                      |
|               No Tools /  ▼                                                      |
|               Finished                                                           |
|                    ( format_output_node ) ──► [END]                              |
|                           ▲                                                      |
|                    ( error_handler ) (On Failure) ──► [END]                      |
+----------------------------------------------------------------------------------+
                 │                                        │
                 ▼                                        ▼
+------------------------------------+  +------------------------------------------+
|       Database & Action Tools      |  |           RAG Knowledge Pipeline         |
|  - search_events                   |  |  - search_event_knowledge                |
|  - create_event                    |  |  - ChromaDB Vector Store                 |
|  - update_event                    |  |  - ONNX MiniLM-L6-v2 Embeddings (Local)  |
|  - cancel_event (Cascading)        |  |  - Seeded Policies: Cancellation, AV,    |
|  - check_venue_availability        |  |    Ticketing, Accessibility              |
|  - register_participant            |  +------------------------------------------+
|  - cancel_registration             |
|  - get_event_details               |
+------------------------------------+
                 │
                 ▼
+------------------------------------+
|        SQLite 3 Datastore          |
|  - Tables: venues, events,         |
|    registrations                   |
|  - Foreign Keys & BEGIN IMMEDIATE  |
+------------------------------------+
```

---

## 6. Technology Stack

| Domain | Technology / Library | Version | Description / Rationale |
| :--- | :--- | :--- | :--- |
| **Frontend Framework** | [Next.js](https://nextjs.org/) | `16.4.6` | React 19 App Router framework for static & dynamic rendering |
| **UI Library** | [React](https://react.dev/) | `19.3.0` | Declarative user interfaces |
| **Styling** | [Tailwind CSS](https://tailwindcss.com/) | `4.3.3` | Utility-first CSS using modern `@import "tailwindcss";` engine |
| **Icons** | [Lucide React](https://lucide.dev/) | `^1.77.0` | Consistent UI iconography |
| **Language** | [TypeScript](https://www.typescriptlang.org/) | `^5.0.0` | End-to-end frontend type safety |
| **Backend Framework** | [FastAPI](https://fastapi.tiangolo.com/) | `>=0.115.0` | Asynchronous high-performance Python web API |
| **ASGI Server** | [Uvicorn](https://www.uvicorn.org/) | `>=0.32.0` | Production ASGI web server with reload capability |
| **Data Validation** | [Pydantic](https://docs.pydantic.dev/) | `>=2.9.0` | Strict request, response, and tool parameter validation |
| **AI Orchestration** | [LangGraph](https://langchain-ai.github.io/langgraph/) | `>=0.2.50` | Stateful cyclic multi-agent graph with `MemorySaver` |
| **Core AI Tools** | [LangChain Core](https://python.langchain.com/) | `>=0.3.20` | Base message abstractions and tool decorators |
| **LLM Provider** | [LangChain Groq](https://github.com/langchain-ai/langchain-groq) | `>=1.0.0` | High-throughput LPU inference (`llama-3.3-70b-versatile` / `qwen/qwen3.8-27b`) |
| **Primary Database** | [SQLite 3](https://www.sqlite.org/) | `3.x` | Embedded relational database with ACID locking |
| **Vector Database** | [ChromaDB](https://www.trychroma.com/) | `>=1.0.0` | Persistent embeddings index with local ONNX all-MiniLM-L6-v2 |
| **Testing** | [Pytest](https://pytest.org/) | `>=8.3.0` | Python unit and integration testing suite |
| **HTTP Client** | [HTTPX](https://www.python-httpx.org/) | `>=0.27.0` | Asynchronous test client |

---

## 7. Main Features

### Features Status Matrix

| Module | Feature | Status | Description |
| :--- | :--- | :---: | :--- |
| **Agentic AI** | Event Search Tool | ✅ Implemented | Filter by keyword, category, status, venue, date range |
| **Agentic AI** | Event Creation Tool | ✅ Implemented | Capacity validation and venue conflict checking |
| **Agentic AI** | Event Update Tool | ✅ Implemented | Schedule updates, conflict re-validation, capacity protection |
| **Agentic AI** | Event Cancellation Tool | ✅ Implemented | Sets event to cancelled and cascades cancellation to tickets |
| **Agentic AI** | Venue Availability Tool | ✅ Implemented | Queries single venue or lists all available venues for a time window |
| **Agentic AI** | Participant Registration | ✅ Implemented | Prevents duplicate email bookings, enforces capacity limits |
| **Agentic AI** | Registration Cancellation | ✅ Implemented | Cancels ticket by registration ID or `(event_id, email)` |
| **Agentic AI** | Event Details Inspection | ✅ Implemented | Full event overview including attendee roster and seat count |
| **Agentic AI** | Multi-Turn Memory | ✅ Implemented | LangGraph `MemorySaver` keyed by `session_id` |
| **Agentic AI** | Structured Output | ✅ Implemented | `AgentResponse` schema with intent, actions, sources, questions |
| **RAG Pipeline** | Policy Search Tool | ✅ Implemented | ChromaDB semantic search over 5 operational policies |
| **RAG Pipeline** | Local Embeddings | ✅ Implemented | Zero-cost ONNX `all-MiniLM-L6-v2` local embeddings |
| **Database** | SQLite Relational Schema | ✅ Implemented | Foreign keys, strict CHECK constraints, partial unique index |
| **Database** | Auto-initialization & Seeds | ✅ Implemented | Seeds 4 venues and 3 upcoming events on startup |
| **Backend API** | `POST /api/chat` | ✅ Implemented | Conversational agent endpoint with execution logging |
| **Backend API** | `GET /health` | ✅ Implemented | Database connection and API readiness verification |
| **Observability** | ContextVar Logging | ✅ Implemented | Request-scoped correlation ID for console and rotating log file |
| **Frontend** | App Shell (Navbar & Sidebar)| ✅ Implemented | Responsive navigation with active route highlights |
| **Frontend** | Dashboard & Event Views | 🔄 Planned | Full dashboard analytics and event cards (feature branch) |
| **Frontend** | Interactive AI Assistant UI | 🔄 Planned | Chat bubble interface connected to `POST /api/chat` |
| **Authentication**| JWT Auth & User Roles | 🔄 Planned | Organizer vs Attendee login, password hashing, route guards |
| **REST APIs** | Dedicated CRUD Endpoints | 🔄 Planned | `/api/v1/events`, `/api/v1/venues`, `/api/v1/registrations` |
| **Deployment** | Docker Containerization | 🔄 Planned | Multi-stage Dockerfile and docker-compose orchestration |

---

## 8. Repository Folder Structure

```text
infosys-agentic-ai-event-management-team-b/
├── .gitignore
├── AGENTS.md                          # Repository instructions & Next.js agent guidelines
├── README.md                          # Root Monorepo README (this file)
│
├── frontend/                          # Next.js 16 Web Application
│   ├── public/                        # Static SVG icons and branding assets
│   ├── src/
│   │   ├── app/
│   │   │   ├── (auth)/                # Route group: Authentication
│   │   │   │   ├── login/page.tsx     # Login view stub
│   │   │   │   └── register/page.tsx  # Register view stub
│   │   │   ├── (main)/                # Route group: Application Shell Layout
│   │   │   │   ├── admin/             # Admin portal views
│   │   │   │   │   ├── agent-activity/# Agent execution observability stub
│   │   │   │   │   └── users/         # User management stub
│   │   │   │   ├── ai-assistant/      # Chat assistant view stub
│   │   │   │   ├── dashboard/         # Event overview dashboard stub
│   │   │   │   ├── events/            # Events listing & detail stubs
│   │   │   │   │   ├── [id]/page.tsx  # Dynamic event detail stub
│   │   │   │   │   └── page.tsx       # Events list stub
│   │   │   │   ├── registrations/     # Participant tickets view stub
│   │   │   │   ├── venues/            # Venue catalog view stub
│   │   │   │   └── layout.tsx         # Main layout wrapper with Navbar & Sidebar
│   │   │   ├── globals.css            # Tailwind CSS v4 entry point
│   │   │   ├── layout.tsx             # Root HTML layout wrapper
│   │   │   └── page.tsx               # Redirects to /dashboard
│   │   └── components/
│   │       └── layout/
│   │           ├── Navbar.tsx         # Top application header with user status
│   │           └── Sidebar.tsx        # Responsive navigation drawer
│   ├── eslint.config.mjs
│   ├── next.config.ts
│   ├── package.json
│   ├── README.md                      # Frontend-specific documentation
│   └── tsconfig.json
│
├── backend/                           # FastAPI + LangGraph AI Backend
│   ├── agent/
│   │   ├── __init__.py
│   │   ├── graph.py                   # StateGraph assembly & MemorySaver runner
│   │   ├── nodes.py                   # LLM reasoning, tool caller, output formatter
│   │   ├── prompts.py                 # System and structured output prompt templates
│   │   └── state.py                   # AgentState and AgentResponse Pydantic models
│   ├── api/
│   │   ├── __init__.py
│   │   └── chat.py                    # FastAPI entry point (/api/chat, /health)
│   ├── database/
│   │   ├── __init__.py
│   │   └── db.py                      # SQLite initialization, connections, seed data
│   ├── observability/
│   │   ├── __init__.py
│   │   └── logger.py                  # Structured logging with ContextVar session tracing
│   ├── rag/
│   │   ├── __init__.py
│   │   └── knowledge.py               # ChromaDB client, ONNX embeddings, RAG tool
│   ├── tests/
│   │   ├── __init__.py
│   │   └── test_tools.py              # 11 unit and integration test functions
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── event_tools.py             # Event search, create, update, cancel, details
│   │   ├── registration_tools.py      # Participant register and cancel tools
│   │   └── venue_tools.py             # Venue availability checker
│   ├── .env.example                   # Backend environment template
│   ├── README.md                      # Backend-specific documentation
│   └── pyproject.toml                 # Backend Python dependencies
│
└── docs/                              # Project Documentation
    ├── api/
    │   └── api-contracts.md           # API specification (existing & planned)
    ├── architecture/
    │   ├── folder-structure.md        # Monorepo directory breakdown
    │   ├── integration-flow.md        # Frontend-backend integration guide
    │   └── system-overview.md         # Architecture overview & Mermaid diagrams
    ├── database/
    │   └── database-design.md         # Database schema, ER diagram, indexes
    └── development/
        └── contributing.md            # Team contribution & branching guidelines
```

---

## 9. Team Module Responsibilities

The project is developed by 6 engineers under the **Infosys Springboard AI Internship Program (Team B)**:

| Member / Role | Focus Module | Primary Code Ownership | Key Deliverables |
| :--- | :--- | :--- | :--- |
| **Frontend Engineer** | User Interface | `frontend/src/` | Next.js layout, Navbar, Sidebar, route components, Tailwind styling |
| **Backend Engineer** | REST API & Services | `backend/api/` | FastAPI server, validation handlers, lifespan startup, endpoints |
| **Agentic AI Engineer**| LangGraph Workflow | `backend/agent/` | StateGraph, Groq LLM integration, cyclic reasoning, MemorySaver |
| **RAG Specialist** | Knowledge Retrieval | `backend/rag/` | ChromaDB vector store, ONNX embeddings, policy indexing & tool |
| **Database Engineer** | Data & Constraints | `backend/database/`, `backend/tools/` | SQLite schema, transactional locking, conflict detection, seed data |
| **Auth & Security** | Access & Governance | `backend/api/`, `frontend/src/app/(auth)` | Auth schemas, password hashing, session tokens (Phase 3 Roadmap) |

---

## 10. Prerequisites

Before installing and running the system, verify your machine meets these requirements:

- **Node.js**: `v18.18.0` or higher (Node.js `v20+` recommended)
- **npm**: `v9.0.0` or higher
- **Python**: `v3.10` or higher (`3.10`, `3.11`, or `3.12`)
- **pip**: Latest version (`python -m pip install --upgrade pip`)
- **uv**: Python package manager used by the backend (`pip install uv`)
- **Git**: Modern Git client
- **Groq API Key**: A valid API key from [Groq Console](https://console.groq.com/) for LLM inference

---

## 11. Frontend Installation and Execution

The frontend is a Next.js 16 application located in `frontend/`.

### 1. Navigate to Frontend Directory
```bash
cd frontend
```

### 2. Install Dependencies
```bash
npm install
```

### 3. Start Development Server
```bash
npm run dev
```

The frontend application will be accessible at:
- **Local URL**: `http://localhost:3000`
- It automatically redirects from `/` to `/dashboard`.

### 4. Build for Production (Verification)
```bash
npm run build
npm run start
```

---

## 12. Backend Installation and Execution

The backend is an asynchronous FastAPI application located in `backend/`.

### 1. Navigate to Backend Directory
```bash
cd backend
```

### 2. Create and Activate Virtual Environment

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

### 3. Install Dependencies
```bash
pip install uv
uv sync
```
`uv sync` installs the exact versions pinned in `uv.lock`. To add a package, run `uv add <package>` and commit both `pyproject.toml` and `uv.lock`.

### 4. Configure Environment Variables
```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```
Open `.env` in your editor and provide your `GROQ_API_KEY`.

### 5. Start the FastAPI Server
```bash
uvicorn api.chat:app --reload --host 0.0.0.0 --port 8000
```

The backend server will initialize the SQLite database (`data/events.db`) and ChromaDB vector store (`data/chroma_db`) automatically.
- **Interactive Swagger Documentation**: `http://localhost:8000/docs`
- **ReDoc Documentation**: `http://localhost:8000/redoc`
- **Health Check**: `http://localhost:8000/health`

---

## 13. Environment Configuration

The backend reads configuration settings from `backend/.env`. A template is provided at `backend/.env.example`:

```ini
# ==============================================================================
# Groq Cloud API Credentials
# ==============================================================================
GROQ_API_KEY=gsk_your_actual_groq_api_key_here
GROQ_MODEL=llama-3.3-70b-versatile

# ==============================================================================
# Relational SQLite Database Path
# ==============================================================================
DB_PATH=data/events.db

# ==============================================================================
# ChromaDB Vector Store Directory
# ==============================================================================
CHROMA_PERSIST_DIR=data/chroma_db

# ==============================================================================
# Logging Configuration
# ==============================================================================
LOG_LEVEL=INFO
LOG_FILE=logs/agent.log

# Optional: Override local HuggingFace/ONNX cache directory if needed
# CHROMA_MODEL_CACHE=data/model_cache
```

---

## 14. API Documentation

### 1. Health Check (`GET /health`)

Verifies service readiness and SQLite database connectivity.

**Request:**
```bash
curl -X GET http://localhost:8000/health
```

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "database": "ready",
  "timestamp": "2026-11-30T01:00:00Z"
}
```

---

### 2. Conversational Agent Chat (`POST /api/chat`)

Processes natural-language event operations, executes relevant tools, queries ChromaDB policies, and returns a structured output payload.

**Request Schema:**
```json
{
  "message": "Check if the Innovation Hub is available on 2026-12-15 from 10:00 to 14:00 UTC",
  "session_id": "session-user-101"
}
```

**Example 1: Search Events via Natural Language**
```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-turn-1",
    "message": "List all scheduled conference or workshop events"
  }'
```

**Example 2: Venue Availability & Event Creation**
```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-turn-2",
    "message": "Book the Innovation Hub for an Agentic AI Masterclass on 2026-12-20 from 09:00Z to 13:00Z for 50 attendees"
  }'
```

**Example 3: Policy Q&A (RAG Pipeline)**
```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "demo-turn-3",
    "message": "What is the refund policy if a participant cancels their ticket 5 days prior to an event?"
  }'
```

**Response Schema (`200 OK`):**
```json
{
  "session_id": "demo-turn-3",
  "response": {
    "answer": "According to our Participant Registration & Refund Policy, attendees who cancel between 2 and 7 days prior to an event receive a 50% refund.",
    "intent": "rag_qa",
    "actions_taken": [
      "search_event_knowledge"
    ],
    "data": {
      "matches": [
        {
          "content": "Participant Registration & Refund Policy: ... Cancellations 2 to 7 days before receive a 50% refund...",
          "source": "registration_refund_policy.md",
          "category": "registration_policy",
          "distance": 0.2312
        }
      ],
      "sources": [
        "registration_refund_policy.md"
      ]
    },
    "sources": [
      "registration_refund_policy.md"
    ],
    "follow_up_questions": [
      "Would you like to cancel an existing registration ticket?"
    ]
  },
  "execution_logs": [
    {
      "node": "agent",
      "status": "completed",
      "duration_ms": 1120.4,
      "tool_calls": [
        "search_event_knowledge"
      ]
    },
    {
      "node": "tools",
      "tool": "search_event_knowledge",
      "success": true,
      "duration_ms": 48.2
    },
    {
      "node": "format_output",
      "status": "completed",
      "duration_ms": 520.1
    }
  ],
  "timestamp": "2026-11-30T01:05:00Z"
}
```

---

## 15. Database Setup

The backend utilizes SQLite with foreign key enforcement and transactional isolation:
- Database location defaults to `backend/data/events.db`.
- The database is **auto-initialized** on application startup by `api/chat.py` (via `database/db.py:init_db()`).

### Pre-Seeded Venues (4 Records)
1. **Grand Ballroom** (Capacity: 300, Amenities: stage, 4k_projector, sound_system, catering_kitchen, Rate: $450/hr)
2. **Innovation Hub** (Capacity: 80, Amenities: whiteboards, dual_screens, high_speed_wifi, video_conferencing, Rate: $180/hr)
3. **Executive Boardroom** (Capacity: 25, Amenities: conference_phone, 4k_display, espresso_bar, Rate: $120/hr)
4. **Rooftop Pavilion** (Capacity: 150, Amenities: outdoor_lighting, acoustic_pa, lounge_seating, Rate: $320/hr)

### Pre-Seeded Events (3 Records)
1. **Annual AI Builders Summit** (Grand Ballroom, Capacity: 250, Category: conference)
2. **LangGraph Hands-On Workshop** (Innovation Hub, Capacity: 60, Category: workshop)
3. **Founders & Tech Networking Mixer** (Rooftop Pavilion, Capacity: 120, Category: networking)

---

## 16. Testing Instructions

The backend test suite is implemented with Pytest and validates all database tools, edge cases, capacity constraints, RAG retrieval, and FastAPI routes.

### Run All Backend Tests
```bash
cd backend
pytest -v
```

### Coverage Highlights (11 Test Functions)
- `test_create_and_get_event_details`: Verifies event creation and detail retrieval.
- `test_create_event_validations_and_conflicts`: Checks inverted time windows, venue capacity limits, and schedule overlaps.
- `test_search_events_filters`: Tests keyword, category, status, and date range filters.
- `test_check_venue_availability`: Checks single-venue queries and multi-venue filtering.
- `test_register_and_cancel_participant`: Verifies duplicate email rejection, capacity bounds, and ticket cancellation.
- `test_update_and_cancel_event_cascade`: Verifies cascading ticket cancellations upon event cancellation.
- `test_rag_knowledge_base_roundtrip`: Verifies ChromaDB document indexing and semantic retrieval.
- `test_api_health_and_chat_endpoint`: Tests `/health`, `/api/chat`, validation handlers, and lifespan lifecycle.
- `test_groq_llm_configuration`: Tests Groq model configurations and missing key exceptions.

---

## 17. Docker Instructions

> [!NOTE]
> Containerization is planned for **Phase 3** of the development roadmap. Below is the planned architecture for containerized deployment.

```text
# Planned docker-compose.yml structure:
services:
  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8000
    depends_on:
      - backend

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./backend/data:/app/data
    env_file:
      - ./backend/.env
```

---

## 18. Git Branching Workflow

To maintain code hygiene across the 6-member team, all contributions must follow this workflow:

1. **Branch Naming Standard**:
   - `feature/<module>-<short-description>` (e.g., `feature/frontend-event-cards`, `feature/auth-jwt`)
   - `fix/<module>-<bug-description>` (e.g., `fix/db-timezone-parse`)
   - `docs/<description>` (e.g., `docs/api-contracts`)
2. **Pull Request Protocol**:
   - Branch off `main`.
   - Never commit directly to `main`.
   - Ensure all tests pass (`pytest -v` in `backend/` and `npm run build` in `frontend/`).
   - Request review from at least one team peer before merging.

---

## 19. Contribution Guidelines

For detailed development guidelines, coding conventions, and pull request procedures, consult our dedicated [Contribution Guidelines](docs/development/contributing.md).

Quick checklist before submitting code:
- [ ] Backend code adheres to PEP 8 standards and uses Python type annotations.
- [ ] Frontend code strictly follows Next.js App Router rules and TypeScript types.
- [ ] No hardcoded API keys or credentials committed to git.
- [ ] All new tools or endpoints are covered by automated tests.

---

## 20. Development Roadmap

```mermaid
gantt
    title AI Event Management Development Roadmap
    dateFormat  YYYY-MM-DD
    section Phase 1: Foundation
    Monorepo Structure & Config      :done,    des1, 2026-11-01, 2026-11-07
    Database Schema & Tools          :done,    des2, 2026-11-08, 2026-11-15
    LangGraph Agent & Groq Engine    :done,    des3, 2026-11-16, 2026-11-23
    ChromaDB RAG Pipeline            :done,    des4, 2026-11-20, 2026-11-27
    Frontend App Shell & Layout      :done,    des5, 2026-11-22, 2026-11-29
    section Phase 2: Core Features
    Frontend Event & Venue Views     :active,  des6, 2026-11-30, 2026-12-10
    Conversational AI Assistant UI   :         des7, 2026-12-05, 2026-12-15
    Direct REST CRUD Endpoints       :         des8, 2026-12-10, 2026-12-20
    section Phase 3: Integration
    CORS & End-to-End API Link       :         des9, 2026-12-21, 2026-12-28
    JWT Authentication & RBAC        :         des10,2026-12-25, 2027-01-05
    Docker Containerization          :         des11,2027-01-05, 2027-01-12
    section Phase 4: Polish
    End-to-End User Testing          :         des12,2027-01-13, 2027-01-20
    Final Presentation & Demo        :         des13,2027-01-21, 2027-01-25
```

- **Phase 1: Foundation (✅ Implemented)**: Monorepo layout, Next.js app shell, FastAPI chat endpoint, 9 agent tools, SQLite locking, ChromaDB policy RAG, Pytest test suite.
- **Phase 2: Core Features (🔄 In Progress)**: Merge rich frontend views (dashboard metrics, event cards, chat interface), expand direct RESTful CRUD endpoints.
- **Phase 3: Integration & Auth (🔄 Planned)**: FastAPI CORS middleware, JWT authentication with role-based access control (Admin, Organizer, Attendee), Docker Compose.
- **Phase 4: Polish & Deployment (🔄 Planned)**: Stress testing, live demo deployment, internship evaluation presentation.

---

## 21. Team Information

**Infosys Springboard AI Internship — Team B**

- **Project**: Smart Event Management System — Multi-Agent AI Platform
- **Mentorship**: Infosys Springboard AI Mentorship Team
- **Repository**: `infosys-agentic-ai-event-management-team-b`
- **Location**: Mysore / Bangalore Development Center

*We thank our Infosys Springboard mentors and technical leads for continuous guidance throughout this project.*
