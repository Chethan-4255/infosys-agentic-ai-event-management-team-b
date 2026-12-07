"""Shared pytest fixtures for tests that use the SQLAlchemy database layer."""

from __future__ import annotations

from typing import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

import database.session as session_module
import models  # noqa: F401  (registers every table on Base.metadata)
from database.base import Base
from database.session import create_db_engine, get_db


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep every test away from the developer's own LLM settings in backend/.env.

    The keys are set to empty, not removed, so that loading .env later in the test
    run cannot put the real ones back. A test that needs a provider sets its own.
    """
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    for name in ("GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(name, "")


@pytest.fixture(autouse=True)
def no_map_lookups(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests off the internet: venue map lookups find nothing unless a test says otherwise."""
    from services import geocoding

    def offline(_query: str) -> None:
        raise RuntimeError("no network in tests")

    monkeypatch.setattr(geocoding, "_search", offline)


@pytest.fixture(autouse=True)
def fresh_guest_message_counts() -> Iterator[None]:
    """Start every test with no guest messages counted against the chat limit."""
    from services import chat_limits

    chat_limits._guest_messages.clear()
    yield
    chat_limits._guest_messages.clear()


@pytest.fixture()
def db_engine() -> Iterator[Engine]:
    """Provide a fresh in-memory SQLite database with all tables created."""
    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Iterator[Session]:
    """Provide a session on the isolated test database."""
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    with factory() as session:
        yield session


@pytest.fixture()
def patched_session_factory(db_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    """Make session_scope() and get_db() use the isolated test database.

    Needed by tests that call code which opens its own session, such as the agent tools.
    """
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    monkeypatch.setattr(session_module, "get_session_factory", lambda: factory)


@pytest.fixture()
def client(db_engine: Engine) -> Iterator[TestClient]:
    """Provide an API test client whose requests use the isolated test database.

    The client is created without running the app's startup code, so tests do not
    need an LLM API key or the knowledge base.
    """
    # Imported here because loading the app also loads the agent, which is slow.
    from api.chat import app

    factory = sessionmaker(bind=db_engine, expire_on_commit=False)

    def override_get_db() -> Iterator[Session]:
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)
