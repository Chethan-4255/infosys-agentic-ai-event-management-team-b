"""Alembic environment: connects migrations to the application settings and models."""

from __future__ import annotations

from logging.config import fileConfig
from typing import Any, Literal

from alembic import context

import models  # noqa: F401  (registers every table on Base.metadata)
from core.config import get_settings
from database.base import Base
from database.session import create_db_engine
from database.types import UTCDateTime

config = context.config

if config.config_file_name is not None:
    # Keep the application's own loggers working when migrations run inside the app or tests.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Alembic compares this metadata with the database to autogenerate migrations.
target_metadata = Base.metadata


def get_database_url() -> str:
    """Return the URL to migrate: an explicit override if given, else ``DATABASE_URL``.

    Tests pass an override with ``config.attributes["database_url"] = ...``.
    """
    return config.attributes.get("database_url") or get_settings().database_url


def render_item(type_: str, obj: Any, _autogen_context: Any) -> str | Literal[False]:
    """Write our UTC datetime column as a plain SQLAlchemy type in migration files.

    Migration files should not import application code, because that code can
    change later while an old migration must keep working exactly as written.
    """
    if type_ == "type" and isinstance(obj, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    return False


def run_migrations_offline() -> None:
    """Print the migration SQL without connecting (``alembic upgrade head --sql``)."""
    context.configure(
        url=get_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Connect to the database and apply the migrations."""
    engine = create_db_engine(get_database_url())
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                render_item=render_item,
                compare_type=True,
                # SQLite cannot alter most constraints in place, so Alembic rebuilds the table.
                render_as_batch=connection.dialect.name == "sqlite",
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
