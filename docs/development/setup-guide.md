# Development Setup Guide

Welcome to the **AI Event Management System** (Infosys Springboard AI Internship - Team B) project repository! This guide provides end-to-end setup instructions for setting up your local development environment across both the Python FastAPI backend and the Next.js frontend.

> [!IMPORTANT]
> **Project Maturity Notice**: This project is an active internship prototype undergoing rapid collaborative development. It is **NOT production-ready**. Authentication and CORS are currently planned but not yet implemented. All frontend route pages on the `main` branch are UI stubs, while backend database tools and LangGraph orchestration are functional.

---

## 1. System Requirements

Before you begin, ensure your development machine meets the following prerequisites:

| Component | Minimum Version | Recommended Version | Verification Command | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Operating System** | Windows 10/11, macOS 12+, or Ubuntu 20.04+ | Windows 11 / Ubuntu 22.04 LTS | - | Tested on Windows with PowerShell |
| **Node.js** | `v18.17.0+` | `v20.x LTS` or `v22.x LTS` | `node -v` | Required for Next.js 16 & Turbopack |
| **npm** | `v9.x+` | `v10.x+` | `npm -v` | Bundled with Node.js |
| **Python** | `3.10.x` | `3.11.x` or `3.12.x` | `python --version` | Required for LangGraph, FastAPI, ChromaDB |
| **uv** | `0.5+` | Latest | `uv --version` | Backend package manager (`pip install uv`) |
| **Git** | `2.34+` | Latest | `git --version` | Version control & branch management |
| **Groq API Key** | - | Active Groq Cloud account | - | Required to run LLM agent reasoning |

> [!NOTE]
> If using Windows, we recommend running commands in **PowerShell 7** or Windows Terminal with PowerShell.

---

## 2. Repository Cloning

Clone the monorepo from GitHub to your local workspace:

```bash
git clone https://github.com/Chethan-4255/infosys-agentic-ai-event-management-team-b.git
cd infosys-agentic-ai-event-management-team-b
```

### Monorepo Structure Overview

```text
infosys-agentic-ai-event-management-team-b/
├── backend/                  # FastAPI + LangGraph + SQLite + ChromaDB
│   ├── agent/                # LangGraph nodes, state, prompts, graph compiler
│   ├── api/                  # FastAPI app (POST /api/chat, GET /health)
│   ├── database/             # SQLite connection manager, schema, seed data
│   ├── observability/        # Structured logging, timing, ContextVar session tracking
│   ├── rag/                  # ChromaDB vector store (local ONNX MiniLM embeddings)
│   ├── tests/                # Pytest tool, constraint, and API tests
│   ├── tools/                # LangChain @tool definitions (event, venue, registration)
│   ├── .env.example          # Template environment file
│   └── pyproject.toml        # Python dependencies
├── frontend/                 # Next.js 16 + React 19 + Tailwind CSS v4
│   ├── public/               # Static assets & SVG icons
│   ├── src/
│   │   ├── app/              # Next.js App Router (layout, routes)
│   │   └── components/       # UI components (Navbar, Sidebar)
│   ├── package.json          # Node dependencies & npm scripts
│   └── tsconfig.json         # TypeScript configuration
└── docs/                     # Architectural & development documentation
    └── development/          # Setup, Git workflow, & contribution guides
```

---

## 3. Backend Setup Step-by-Step

The backend runs on Python 3.10+ using FastAPI and LangGraph. It uses an embedded SQLite database (`data/events.db`) and a local ChromaDB vector store (`data/chroma_db`).

### Step 3.1: Navigate to Backend Directory

```bash
cd backend
```

> [!CAUTION]
> Always execute backend Python commands with the working directory set to `backend/`. Running from the root repository folder will cause relative database and logging paths (`data/events.db`, `logs/agent.log`) to resolve incorrectly.

### Step 3.2: Create and Activate Virtual Environment

Create an isolated virtual environment:

```bash
# Windows / macOS / Linux
python -m venv .venv
```

Activate the virtual environment:

- **Windows (PowerShell)**:
  ```powershell
  .venv\Scripts\Activate.ps1
  ```
  *(If you encounter a script execution policy error, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and retry).*

- **Windows (Command Prompt `cmd`)**:
  ```cmd
  .venv\Scripts\activate.bat
  ```

- **macOS / Linux**:
  ```bash
  source .venv/bin/activate
  ```

Your terminal prompt should now display `(.venv)`.

### Step 3.3: Install Backend Dependencies

Install `uv` and sync all required packages from the lock file:

```bash
pip install uv
uv sync
```

`uv sync` installs the exact versions pinned in `uv.lock`, so every team member gets the same environment. To add a package, run `uv add <package>` and commit both `pyproject.toml` and `uv.lock`.

Key dependencies installed include:
- `fastapi` & `uvicorn[standard]`: High-performance asynchronous web framework and ASGI server.
- `langgraph` & `langchain-core`: Graph-based agent orchestration and state management.
- `langchain-groq`: Groq LLM integration.
- `chromadb`: Vector database for RAG retrieval using bundled local ONNX embeddings (`all-MiniLM-L6-v2`).
- `pydantic`: Schema validation and structured outputs.
- `pytest` & `httpx`: Testing suite.

### Step 3.4: Configure Environment Variables

Copy the example environment configuration into a new `.env` file:

- **Windows (PowerShell / cmd)**:
  ```powershell
  copy .env.example .env
  ```
- **macOS / Linux**:
  ```bash
  cp .env.example .env
  ```

Open `backend/.env` in your code editor and provide your Groq API key:

```ini
# Groq API Configuration
GROQ_API_KEY=gsk_yourActualGroqApiKeyHere
GROQ_MODEL=qwen/qwen3.8-27b

# SQLite Database (relative to backend/)
DB_PATH=data/events.db

# ChromaDB Vector Store (relative to backend/)
CHROMA_PERSIST_DIR=data/chroma_db

# Structured Logging
LOG_LEVEL=INFO
LOG_FILE=logs/agent.log
```

> [!TIP]
> You can obtain a free Groq API key from the [Groq Cloud Console](https://console.groq.com/keys).

### Step 3.5: Run Backend API Server

Start the Uvicorn ASGI server with hot-reload enabled:

```bash
uvicorn api.chat:app --reload --host 0.0.0.0 --port 8000
```

Alternatively, you can run:

```bash
python -m api.chat
```

On initial startup, the backend automatically performs the following initialization steps:
1. Initializes structured console and rotating file logging (`logs/agent.log`).
2. Creates the SQLite schema and seeds 4 venues and 3 sample events (`data/events.db`).
3. Embeds and persists the 5 core policy documents in ChromaDB (`data/chroma_db`).
4. Compiles the LangGraph `StateGraph` with in-memory `MemorySaver`.

---

## 4. Frontend Setup Step-by-Step

The frontend is built with **Next.js 16 (App Router)**, **React 19**, and **Tailwind CSS v4**.

### Step 4.1: Open a New Terminal and Navigate to Frontend

Open a **separate terminal window** (keep the backend server running in the first terminal) and navigate to the frontend directory:

```bash
cd frontend
```

### Step 4.2: Install Node Dependencies

Install all dependencies defined in `package.json`:

```bash
npm install
```

### Step 4.3: Start Frontend Development Server

Launch the Next.js development server using Turbopack:

```bash
npm run dev
```

The server will spin up at [http://localhost:3000](http://localhost:3000).

---

## 5. Environment Variables Reference

The following table explains all environment variables recognized by the backend (`backend/.env`):

| Variable Name | Required? | Default Value | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | **Yes** | *None* | Your personal Groq Cloud API key. The agent will raise a runtime error upon invocation if this is unset. |
| `GROQ_MODEL` | No | `qwen/qwen3.8-27b` | LLM model identifier on Groq (fallback in code: `llama-3.3-70b-versatile`). |
| `DB_PATH` | No | `data/events.db` | Relative or absolute path to the SQLite database file. Automatically created on boot. |
| `CHROMA_PERSIST_DIR` | No | `data/chroma_db` | Storage folder for the persistent ChromaDB vector index. |
| `CHROMA_MODEL_CACHE` | No | *System default* | Optional cache path for ChromaDB's ONNX embedding model files. |
| `LOG_LEVEL` | No | `INFO` | Python logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). |
| `LOG_FILE` | No | `logs/agent.log` | Path for the rotating JSON-structured log file (5 MB per file, 3 backups). |

> [!NOTE]
> Currently, the frontend does not require a `.env.local` file because API integration is planned for a future phase. When API integration is implemented, a variable such as `NEXT_PUBLIC_API_URL=http://localhost:8000` will be added.

---

## 6. Verifying Your Setup

Confirm that both services and their databases are operating properly:

### 1. Backend Health Check
Open your browser or run `curl` against the health check endpoint:

```bash
curl http://localhost:8000/health
```

**Expected JSON Response:**
```json
{
  "status": "ok",
  "database": "ready",
  "timestamp": "2026-11-30T00:00:00Z"
}
```

### 2. Interactive Swagger API Documentation
Open [http://localhost:8000/docs](http://localhost:8000/docs) in your browser. You will see:
- `GET /health`: Database and service availability check.
- `POST /api/chat`: Multi-turn conversational endpoint accepting `message` and `session_id`.

### 3. Agent Execution Test
Send a sample natural language query to the AI agent:

- **Using PowerShell**:
  ```powershell
  Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/chat" `
    -ContentType "application/json" `
    -Body '{"session_id": "test-session-1", "message": "What venues are available for 50 people?"}'
  ```

- **Using curl**:
  ```bash
  curl -X POST http://localhost:8000/api/chat \
    -H "Content-Type: application/json" \
    -d "{\"session_id\": \"test-session-1\", \"message\": \"What venues are available for 50 people?\"}"
  ```

**Expected Response Structure:**
```json
{
  "session_id": "test-session-1",
  "response": {
    "answer": "...",
    "intent": "venue_check",
    "actions_taken": ["check_venue_availability"],
    "data": { ... },
    "sources": [],
    "follow_up_questions": [...]
  },
  "execution_logs": [...],
  "timestamp": "2026-11-30T00:00:00Z"
}
```

### 4. Running Backend Unit & Integration Tests
Run the comprehensive test suite to verify database constraints, tools, RAG embeddings, and the API:

```bash
# Make sure you are in backend/ with your virtual environment activated
cd backend
pytest -v
```

All 11 tests in `tests/test_tools.py` should pass with green status.

### 5. Frontend UI Verification
Open [http://localhost:3000](http://localhost:3000) in your browser:
- You should be automatically redirected to `/dashboard`.
- The top navigation bar should display the branding **"EventAI Portal"** and user status.
- The sidebar should display navigation groups ("Main Menu" and "Admin & Observability").
- Selecting sidebar links should route without 404 errors (displaying placeholder stub content).

---

## 7. Current Implementation Status

To prevent confusion, review what is currently implemented versus planned:

| Module | Status on `main` Branch | Details |
| :--- | :--- | :--- |
| **Agent Core (LangGraph)** | ✅ **IMPLEMENTED** | Stateful agent graph with Groq reasoning, tool executor, output formatter, and error handler (`backend/agent/`). |
| **Database & Tools** | ✅ **IMPLEMENTED** | SQLite database with 9 LangChain tools: event CRUD, conflict checking, registration, venue availability (`backend/database/`, `backend/tools/`). |
| **RAG Knowledge Base** | ✅ **IMPLEMENTED** | ChromaDB with local ONNX embeddings for 5 policy documents (`backend/rag/knowledge.py`). |
| **Observability** | ✅ **IMPLEMENTED** | Request-scoped structured logging with ContextVar `session_id` tracing (`backend/observability/logger.py`). |
| **FastAPI Chat Endpoint** | ✅ **IMPLEMENTED** | `POST /api/chat` and `GET /health` with Pydantic validation (`backend/api/chat.py`). |
| **Frontend Shell** | ✅ **IMPLEMENTED** | Responsive Navbar and Sidebar with routing structure (`frontend/src/components/layout/`). |
| **Frontend Content Pages** | 🟡 **STUBS** | Route pages exist but contain placeholder text. Full implementations exist in feature branches awaiting PR review. |
| **Authentication** | ⏳ **PLANNED** | Auth pages exist as stubs; JWT/session auth and user tables are not yet implemented. |
| **CORS Middleware** | ⏳ **PLANNED** | Not yet configured on FastAPI app. Calling `POST /api/chat` directly from browser JavaScript will be enabled in an upcoming branch. |

---

## 8. Common Issues & Troubleshooting

### Issue 1: `RuntimeError: GROQ_API_KEY is not configured`
- **Cause**: The backend was started without `GROQ_API_KEY` set in `.env` or the `.env` file is missing.
- **Fix**: Verify that `backend/.env` exists and contains a valid key: `GROQ_API_KEY=gsk_...`. Restart Uvicorn after saving.

### Issue 2: PowerShell Script Execution Error on `Activate.ps1`
- **Error message**: `...File cannot be loaded because running scripts is disabled on this system...`
- **Fix**: Open PowerShell and run:
  ```powershell
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
  .venv\Scripts\Activate.ps1
  ```

### Issue 3: Port 8000 or Port 3000 Already in Use
- **Cause**: Another process or background server is bound to the port.
- **Fix (Windows PowerShell)**:
  ```powershell
  # Check which process is using port 8000
  Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | Select-Object OwningProcess
  # Alternatively, run Uvicorn on an alternate port:
  uvicorn api.chat:app --reload --port 8001
  ```
- **Fix for Next.js**: Next.js will automatically prompt: `Port 3000 is in use, would you like to run on another port instead? (Y/n)`. Type `Y` to run on 3001.

### Issue 4: ChromaDB ONNX Model Download Hang or File Lock
- **Cause**: ChromaDB's default embedding function downloads its ONNX model on initial boot. Slow network or firewall rules can cause a delay.
- **Fix**: Ensure your machine has internet access during the very first run. The model weights are cached locally once downloaded.

### Issue 5: SQLite Database Locked or Inconsistent State
- **Cause**: A killed process left an open transaction lock, or tests modified the database.
- **Fix**: Delete `backend/data/events.db`. On the next server start, the database will be automatically recreated and re-seeded with pristine default records.

---

## 9. Recommended IDE Configuration (VS Code)

To ensure consistent code quality across our 6-person team, we recommend **Visual Studio Code** with the following workspace configuration:

### Recommended Extensions
1. **Python** (`ms-python.python`): Language support, virtual environment auto-detection, debugging.
2. **Pylance** (`ms-python.vscode-pylance`): Rich type-checking and autocompletion for Python.
3. **ESLint** (`dbaeumer.vscode-eslint`): Lints Next.js and TypeScript files on save.
4. **Tailwind CSS IntelliSense** (`bradlc.vscode-tailwindcss`): Autocompletion and syntax highlighting for Tailwind utility classes.
5. **SQLite Viewer** (`qwtel.sqlite-viewer`): Inspect `data/events.db` tables directly inside VS Code.
6. **GitLens** (`eamodio.gitlens`): Enhanced Git history and branch visualization.

### Recommended Workspace Settings (`.vscode/settings.json`)
You can create a `.vscode/settings.json` file in the repository root:

```json
{
  "python.defaultInterpreterPath": "${workspaceFolder}/backend/.venv/Scripts/python.exe",
  "python.analysis.typeCheckingMode": "basic",
  "editor.formatOnSave": true,
  "files.trimTrailingWhitespace": true,
  "[python]": {
    "editor.defaultFormatter": "ms-python.python",
    "editor.codeActionsOnSave": {
      "source.organizeImports": "explicit"
    }
  },
  "[typescript]": {
    "editor.defaultFormatter": "vscode.typescript-language-features"
  },
  "[typescriptreact]": {
    "editor.defaultFormatter": "vscode.typescript-language-features"
  }
}
```
*(On macOS/Linux, adjust `python.defaultInterpreterPath` to `${workspaceFolder}/backend/.venv/bin/python`).*
