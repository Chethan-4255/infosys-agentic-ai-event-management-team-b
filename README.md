# AI Event Management Agent

Backend-only Python agent built with **LangGraph**, **Groq API**, **FastAPI**, **SQLite**, **ChromaDB**, **Pydantic**, and structured **Python logging**.

## Features

1. **Search events** by keyword, category, status, venue, and date range
2. **Create events** with venue capacity and time-conflict validation
3. **Update events** with automatic schedule conflict and capacity checks
4. **Cancel events** with automatic cancellation of confirmed registrations
5. **Check venue availability** across specific or all active venues
6. **Register participants** with capacity enforcement and duplicate prevention
7. **Cancel registrations** by registration ID or `(event_id, participant_email)`
8. **Get event details** including venue info, seat availability, and participants
9. **RAG-based Q&A** powered by ChromaDB (local ONNX embeddings) for event policies & FAQs
10. **Structured agent output** (`AgentResponse` Pydantic model)
11. **Multi-turn state management** via LangGraph `MemorySaver` keyed by `session_id`
12. **`POST /api/chat` API** (plus `GET /health`)
13. **Execution logs & error handling** with request-scoped `session_id` correlation

## Project Structure

```text
├── agent/
│   ├── graph.py              # Compiled LangGraph StateGraph + MemorySaver
│   ├── nodes.py              # Groq LLM reasoning, tool executor, structured output & error nodes
│   ├── prompts.py            # System & structured-output prompts
│   └── state.py              # AgentState & AgentResponse Pydantic models
├── api/
│   └── chat.py               # FastAPI app with POST /api/chat & GET /health
├── database/
│   └── db.py                 # SQLite schema, transactions, conflict helpers & seed data
├── observability/
│   └── logger.py             # Console + rotating file structured logger & execution timer
├── rag/
│   └── knowledge.py          # ChromaDB vector store, local embeddings & RAG tool
├── tools/
│   ├── event_tools.py        # search, create, update, cancel, get_event_details
│   ├── registration_tools.py # register_participant, cancel_registration
│   └── venue_tools.py        # check_venue_availability
├── tests/
│   └── test_tools.py         # Pytest unit tests for tools, DB constraints, RAG & API
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## Setup

1. Create and activate a virtual environment:

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure environment variables:

```bash
copy .env.example .env
# Edit .env and set GROQ_API_KEY and GROQ_MODEL
```

## Running the API Server

```bash
uvicorn api.chat:app --reload --host 0.0.0.0 --port 8000
```

- Interactive Swagger docs: `http://localhost:8000/docs`
- Health check: `GET http://localhost:8000/health`

## Example `POST /api/chat` Requests

### 1. Search Events

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo-1", "message": "List all scheduled workshop or conference events"}'
```

### 2. Check Venue Availability & Create Event

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo-1", "message": "Check which venues are available on 2026-12-15 from 10:00Z to 14:00Z for 50 people"}'
```

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo-1", "message": "Book the Innovation Hub (venue 2) for a GenAI Bootcamp on 2026-12-15 from 10:00Z to 14:00Z with capacity 50"}'
```

### 3. Register / Cancel Participant

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo-1", "message": "Register Alice Johnson (alice@example.com) for event 1 with a VIP ticket"}'
```

### 4. Ask a Policy Question (RAG)

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id": "demo-1", "message": "What is the participant refund policy if someone cancels 5 days before an event?"}'
```

## Running Tests

```bash
pytest -v
```
This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
