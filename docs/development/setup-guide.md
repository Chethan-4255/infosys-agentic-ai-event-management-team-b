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
| **Python** | `3.10.x` | `3.11.x` or `3.12.x` | `python --version` | Required for LangGraph, FastAPI, fastembed |
| **uv** | `0.5+` | Latest | `uv --version` | Backend package manager (`pip install uv`) |
| **PostgreSQL** | `14` with pgvector | `16` with pgvector | `psql --version` | Application database. Plain PostgreSQL is not enough: the migrations need the pgvector extension. `docker compose up -d db` provides both |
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
├── backend/                  # FastAPI + LangGraph + PostgreSQL (pgvector)
│   ├── agent/                # LangGraph nodes, state, prompts, graph compiler
│   ├── api/                  # FastAPI routers: auth, events, venues, registrations, users, chat
│   ├── core/                 # Settings (config.py) and security (password hashing, JWT)
│   ├── database/             # SQLAlchemy session, Alembic migrations, seed script
│   ├── models/               # SQLAlchemy ORM models
│   ├── schemas/              # Pydantic request and response models
│   ├── services/             # Business rules shared by the API and the agent tools
│   ├── observability/        # Structured logging, timing, ContextVar session tracking
│   ├── rag/                  # Knowledge base in PostgreSQL with pgvector (bge-small embeddings)
│   ├── tests/                # Pytest tool, constraint, and API tests
│   ├── tools/                # LangChain @tool definitions (event, venue, registration)
│   ├── .env.example          # Template environment file
│   └── pyproject.toml        # Python dependencies
├── frontend/                 # Next.js 16 + React 19 + Tailwind CSS v4
│   ├── public/               # Static assets & SVG icons
│   ├── src/
│   │   ├── app/              # Next.js App Router (layout, routes)
│   │   └── components/       # UI components (site header, event cards, map)
│   ├── package.json          # Node dependencies & npm scripts
│   └── tsconfig.json         # TypeScript configuration
└── docs/                     # Architectural & development documentation
    └── development/          # Setup, Git workflow, & contribution guides
```

---

## 3. Backend Setup Step-by-Step

The backend runs on Python 3.10+ using FastAPI and LangGraph. It stores its data, including the policy knowledge base and its embeddings, in PostgreSQL with the pgvector extension.

### Step 3.1: Navigate to Backend Directory

```bash
cd backend
```

> [!CAUTION]
> Always execute backend Python commands with the working directory set to `backend/`. Running from the root repository folder will cause relative database and logging paths (`logs/agent.log`) to resolve incorrectly.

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
- `pgvector` & `fastembed`: Vector column type for PostgreSQL and the local `bge-small-en-v1.5` embedding model for RAG. fastembed runs the model with ONNX Runtime, so PyTorch is not needed.
- `pydantic`: Schema validation and structured outputs.
- `sqlalchemy`, `alembic` & `psycopg`: Database access, migrations, and the PostgreSQL driver.
- `pyjwt` & `bcrypt`: Login tokens and password hashing.
- `pillow`, `python-multipart` & `boto3`: Converting uploaded event images to WebP, reading file uploads, and storing them in Cloudflare R2.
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

Open `backend/.env` in your code editor and set at least these values:

```ini
# Groq API key for the AI assistant
GROQ_API_KEY=gsk_yourActualGroqApiKeyHere

# PostgreSQL connection: user, password, host, port, database name
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/event_management

# Secret that signs login tokens. Generate one with:
#   python -c "import secrets; print(secrets.token_hex(32))"
JWT_SECRET_KEY=paste_the_generated_value_here
```

The other values in `.env.example` have working defaults. Section 5 explains each one.

> [!TIP]
> You can obtain a free Groq API key from the [Groq Cloud Console](https://console.groq.com/keys).

### Step 3.5: Prepare the Database

Create an empty database once. With a local PostgreSQL install:

```bash
createdb -U postgres event_management
```

The migrations need the pgvector extension, which a plain PostgreSQL install does not include. The simplest way to get both is to start PostgreSQL in Docker from the repository root, which also creates the database for you:

```bash
docker compose up -d db
```

Then, from `backend/`, create the tables and add the starter data:

```bash
uv run alembic upgrade head
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
```

The seed command adds 15 venues and 18 sample events and asks for a password for the admin account. It is safe to run again. Run `uv run alembic upgrade head` again whenever you pull new migrations.

### Step 3.6: Run Backend API Server

Start the Uvicorn ASGI server with hot-reload enabled:

```bash
uv run uvicorn api.chat:app --reload --host 0.0.0.0 --port 8000
```

On startup, the backend:
1. Initializes structured console and rotating file logging (`logs/agent.log`).
2. Checks the database and logs a warning if it is unreachable or the tables are missing.
3. Embeds the 5 core policy documents and stores them in PostgreSQL, if they are not there yet. The first run downloads the embedding model.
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
| `DATABASE_URL` | **Yes** | `postgresql+psycopg://postgres:postgres@localhost:5432/event_management` | SQLAlchemy connection URL of the PostgreSQL database. A `postgres://` or `postgresql://` URL from Supabase or Render is accepted as it is. |
| `JWT_SECRET_KEY` | **Yes** | *Development placeholder* | Secret that signs login tokens. Must be 32 characters or more when `APP_ENV=production`. |
| `JWT_ALGORITHM` | No | `HS256` | Signing algorithm for login tokens. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `1440` | How long a login token is valid. |
| `CORS_ORIGINS` | No | `http://localhost:3000,http://127.0.0.1:3000` | Frontend addresses allowed to call the API, comma-separated. |
| `APP_ENV` | No | `development` | `development`, `test`, or `production`. |
| `MAX_UPLOAD_MB` | No | `8` | Largest event image accepted by `POST /api/uploads/images`. |
| `UPLOAD_DIR` | No | `data/uploads` | Folder where images are saved when Cloudflare R2 is not configured. |
| `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_BASE_URL` | No | *Empty* | Cloudflare R2 bucket for event images. Leave them empty for local development: images then go to `UPLOAD_DIR` and are served at `http://localhost:8000/uploads/...`. |
| `LOG_LEVEL` | No | `INFO` | Python logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). |
| `LOG_FILE` | No | `logs/agent.log` | Path for the rotating JSON-structured log file (5 MB per file, 3 backups). |

> [!NOTE]
> The frontend reads the backend address from `NEXT_PUBLIC_API_URL` (for example in `frontend/.env.local`). Use `http://localhost:8000/api` for local development: the address of the backend followed by `/api`.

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
Open [http://localhost:8000/docs](http://localhost:8000/docs) in your browser. It lists every endpoint: auth, events, venues, registrations, users, and chat.

Every endpoint except `/health`, `/api/auth/register`, and `/api/auth/login` needs a login:
1. Run `POST /api/auth/login` with the admin email and password you seeded.
2. Copy the `access_token` from the response.
3. Click **Authorize** at the top of the page and paste the token.

### 3. Agent Execution Test
With the token from the previous step, send a message to the AI agent:

- **Using PowerShell**:
  ```powershell
  Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/chat" `
    -Headers @{ Authorization = "Bearer <access_token>" } `
    -ContentType "application/json" `
    -Body '{"session_id": "test-session-1", "message": "What venues are available for 50 people tomorrow from 10:00 to 12:00 UTC?"}'
  ```

- **Using curl**:
  ```bash
  curl -X POST http://localhost:8000/api/chat \
    -H "Authorization: Bearer <access_token>" \
    -H "Content-Type: application/json" \
    -d '{"session_id": "test-session-1", "message": "What venues are available for 50 people tomorrow from 10:00 to 12:00 UTC?"}'
  ```

The response contains `response.answer`, the `actions_taken` (tool names), and `execution_logs` with timings. The full shape is in `docs/api/api-contracts.md`.

### 4. Running Backend Unit & Integration Tests
Run the test suite. It needs no database server and no API key:

```bash
cd backend
uv run pytest
```

All tests should pass.

### 5. Frontend UI Verification
Open [http://localhost:3000](http://localhost:3000) in your browser:
- The home page opens without a log in: a photo banner, upcoming events, and a map of India with a dot per city.
- The navigation bar shows **EventAI**, links to Events and Venues, and Log in / Sign up.
- Opening an event and choosing to register asks you to log in, then returns you to that event.
- The assistant box near the top of the home page answers a question such as "Which events are in Bengaluru?" and lists the tools it ran.
- [http://localhost:3000/admin/login](http://localhost:3000/admin/login) opens the separate host console log in.

---

## 7. Current Implementation Status

To prevent confusion, review what is currently implemented versus planned:

| Module | Status on `main` Branch | Details |
| :--- | :--- | :--- |
| **Authentication** | ✅ **IMPLEMENTED** | Register, login, JWT, `ADMIN` and `USER` roles (`backend/api/auth.py`, `backend/core/security.py`). |
| **REST APIs** | ✅ **IMPLEMENTED** | Events, venues, registrations, and user management (`backend/api/`, `backend/services/`). |
| **Event Images** | ✅ **IMPLEMENTED** | Admin upload, WebP conversion, Cloudflare R2 or local folder storage (`backend/api/uploads.py`, `backend/services/image_service.py`, `backend/services/storage.py`). |
| **Database** | ✅ **IMPLEMENTED** | PostgreSQL through SQLAlchemy with Alembic migrations and a seed script (`backend/models/`, `backend/database/`). |
| **Agent Core (LangGraph)** | ✅ **IMPLEMENTED** | Stateful agent graph with Groq reasoning, tool executor, output formatter, and error handler (`backend/agent/`). Acts for the logged-in user. |
| **Agent Tools** | ✅ **IMPLEMENTED** | 13 tools that call the same services as the REST API (`backend/tools/`). Each chat reply lists the tools that ran. |
| **RAG Knowledge Base** | ✅ **IMPLEMENTED** | Semantic search over 5 policy documents stored in PostgreSQL with pgvector, embedded locally with `bge-small-en-v1.5` (`backend/rag/knowledge.py`). |
| **CORS Middleware** | ✅ **IMPLEMENTED** | The origins in `CORS_ORIGINS` may call the API from a browser. |
| **Docker** | ✅ **IMPLEMENTED** | `docker-compose.yml` runs PostgreSQL, the backend, and the frontend. |
| **Frontend Shell** | ✅ **IMPLEMENTED** | Public site with a navigation bar and the assistant button, plus a separate host console under `/admin`. |
| **Frontend Content Pages** | ✅ **IMPLEMENTED** | Every page reads from the API. The assistant is on every page and shows each tool it runs. |
| **Agent Run History** | ✅ **IMPLEMENTED** | Every chat turn and its tool calls are saved, and hosts see them under Agent activity. |
| **Policy documents as files** | ⏳ **PLANNED** | The policy texts are still written inside the code; they will move to files with a loader. |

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

### Issue 4: Embedding Model Download Hang
- **Cause**: The embedding model (`BAAI/bge-small-en-v1.5`) is downloaded from Hugging Face the first time a policy question is asked or the knowledge base is seeded. A slow network or a firewall can make this hang.
- **Fix**: Ensure your machine has internet access during the very first run. The model weights are cached locally once downloaded.

### Issue 5: Database Errors on Startup or Login
- **Cause**: The database is not running, `DATABASE_URL` is wrong, or the tables have not been created.
- **Fix**: Open `http://localhost:8000/health`. If it reports the database as unavailable, check that PostgreSQL is running and that `DATABASE_URL` in `backend/.env` is correct. If the error mentions a missing table, run `uv run alembic upgrade head` from `backend/`.

---

## 9. Recommended IDE Configuration (VS Code)

To ensure consistent code quality across our 6-person team, we recommend **Visual Studio Code** with the following workspace configuration:

### Recommended Extensions
1. **Python** (`ms-python.python`): Language support, virtual environment auto-detection, debugging.
2. **Pylance** (`ms-python.vscode-pylance`): Rich type-checking and autocompletion for Python.
3. **ESLint** (`dbaeumer.vscode-eslint`): Lints Next.js and TypeScript files on save.
4. **Tailwind CSS IntelliSense** (`bradlc.vscode-tailwindcss`): Autocompletion and syntax highlighting for Tailwind utility classes.
5. **PostgreSQL** (`ckolkman.vscode-postgres`) or any SQL client: Inspect the database tables.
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
