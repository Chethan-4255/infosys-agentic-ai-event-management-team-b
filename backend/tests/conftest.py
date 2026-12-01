"""Shared pytest fixtures for tests that use the SQLAlchemy database layer."""

from __future__ import annotations

from typing import Iterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

import models  # noqa: F401  (registers every table on Base.metadata)
from database.base import Base
from database.session import create_db_engine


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
