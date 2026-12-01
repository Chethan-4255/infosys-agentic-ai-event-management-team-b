"""FastAPI application: mounts every router and exposes POST /api/chat and GET /health."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import inspect, text

from agent.context import AgentUser
from agent.graph import get_agent_graph, run_agent_turn
from agent.state import AgentResponse
from api.auth import router as auth_router
from api.deps import CurrentUser
from api.errors import service_error_handler
from api.events import router as events_router
from api.registrations import router as registrations_router
from api.users import router as users_router
from api.venues import router as venues_router
from core.config import get_settings
from database.session import get_engine
from database.types import utc_now_iso
from observability.logger import (
    get_logger,
    log_execution,
    reset_session_id,
    set_session_id,
    setup_logging,
)
from rag.knowledge import initialize_knowledge_base
from services.exceptions import ServiceError

load_dotenv()
logger = get_logger("api.chat")


class ChatRequest(BaseModel):
    """Request body for POST /api/chat."""

    message: str = Field(..., min_length=1, max_length=4000, description="User prompt.")
    session_id: str | None = Field(
        default=None,
        max_length=128,
        description="Optional session ID for stateful multi-turn conversations.",
    )

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("message must not be blank.")
        return cleaned


class ChatResponse(BaseModel):
    """Structured response returned by POST /api/chat."""

    session_id: str
    response: AgentResponse
    execution_logs: list[dict[str, Any]]
    timestamp: str


def _warn_if_database_is_not_ready() -> None:
    """Log a clear hint at startup when the database is unreachable or has no tables yet.

    The app still starts, so /health can report the problem instead of the
    server refusing to boot.
    """
    try:
        if not inspect(get_engine()).has_table("users"):
            logger.warning(
                "Database has no tables yet. Run: uv run alembic upgrade head "
                "and then: uv run python -m database.seed"
            )
    except Exception as exc:
        logger.warning("Database is not reachable (check DATABASE_URL): %s", exc)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize logging, the database check, the ChromaDB knowledge base, and LangGraph."""
    setup_logging()
    _warn_if_database_is_not_ready()
    try:
        initialize_knowledge_base()
    except Exception as exc:
        logger.warning("RAG initialization skipped or failed on startup: %s", exc)
    get_agent_graph()
    logger.info("AI Event Management Agent API is ready")
    yield
    logger.info("AI Event Management Agent API shutting down")


app = FastAPI(
    title="AI Event Management Agent",
    description="Backend-only LangGraph + Groq + FastAPI agent for event, venue, registration, and policy management.",
    version="1.0.0",
    lifespan=lifespan,
)

# Browsers block a page on one origin (the Next.js app on localhost:3000) from calling
# an API on another (this server on localhost:8000) unless the API allows that origin.
# The allowed origins come from CORS_ORIGINS in .env.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(venues_router)
app.include_router(events_router)
app.include_router(registrations_router)
app.include_router(users_router)

# Business errors raised by the service layer become 404, 409, or 400 responses.
app.add_exception_handler(ServiceError, service_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return consistent JSON errors for invalid request payloads."""
    logger.warning("Request validation error: %s", exc.errors())
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation error",
            # jsonable_encoder is needed because errors from our own validators
            # carry the original exception object, which plain JSON cannot encode.
            "details": jsonable_encoder(exc.errors()),
            "timestamp": utc_now_iso(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Catch unexpected server errors without leaking stack traces."""
    logger.exception("Unhandled API error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "timestamp": utc_now_iso(),
        },
    )


@app.get("/health")
def health_check() -> dict[str, Any]:
    """Verify that the API is up and the database answers a query."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ready", "timestamp": utc_now_iso()}
    except Exception as exc:
        logger.exception("Health check failed")
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest, user: CurrentUser) -> ChatResponse:
    """Process one chat message for the logged-in user.

    The agent acts on behalf of that user: "register me" registers them, and
    actions that need an admin are refused for regular users.
    """
    session_id = request.session_id.strip() if request.session_id else str(uuid.uuid4())
    # Conversations are kept per user, so nobody can continue or read another
    # user's chat by guessing its session id.
    thread_id = f"user-{user.id}:{session_id}"
    agent_user = AgentUser(id=user.id, name=user.name, email=user.email, role=user.role)
    token = set_session_id(session_id)
    try:
        with log_execution(logger, "api.chat", session_id=session_id):
            result = run_agent_turn(
                session_id=thread_id, user_message=request.message, user=agent_user
            )
            return ChatResponse(
                session_id=session_id,
                response=result["response"],
                execution_logs=result["execution_logs"],
                timestamp=utc_now_iso(),
            )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to process /api/chat request")
        raise HTTPException(status_code=500, detail=f"Agent execution failed: {exc}") from exc
    finally:
        reset_session_id(token)


if __name__ == "__main__":
    uvicorn.run("api.chat:app", host="0.0.0.0", port=8000, reload=True)
