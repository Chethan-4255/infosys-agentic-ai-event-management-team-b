"""Tests that the Alembic migrations build the same schema the models describe."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine, inspect

import models  # noqa: F401  (registers every table on Base.metadata)
from database.base import Base
from database.session import create_db_engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
EXPECTED_TABLES = {
    "users",
    "venues",
    "events",
    "registrations",
    "agent_sessions",
    "agent_runs",
    "tool_calls",
    "audit_logs",
    "knowledge_documents",
    "knowledge_chunks",
}


@pytest.fixture()
def migration_db(tmp_path: Path) -> Iterator[tuple[Config, Engine]]:
    """Provide an Alembic config and an engine that both point at an empty database file."""
    database_url = f"sqlite:///{(tmp_path / 'migrations.db').as_posix()}"
    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_config.attributes["database_url"] = database_url
    engine = create_db_engine(database_url)
    yield alembic_config, engine
    engine.dispose()


def test_upgrade_creates_every_table(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db

    command.upgrade(alembic_config, "head")

    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_migrations_match_the_models(migration_db: tuple[Config, Engine]) -> None:
    """Fails when a model changed but no migration was written for it."""
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "head")

    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)

    assert differences == [], (
        "Models and migrations are out of sync. From backend/ run: "
        'uv run alembic revision --autogenerate -m "describe the change"'
    )


def test_downgrade_removes_every_table(migration_db: tuple[Config, Engine]) -> None:
    alembic_config, engine = migration_db
    command.upgrade(alembic_config, "head")

    command.downgrade(alembic_config, "base")

    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
