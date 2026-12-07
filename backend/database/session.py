"""SQLAlchemy engine and session management.

Usage in a FastAPI endpoint:
    from database.session import get_db

    @router.get("/api/venues")
    def list_venues(db: Session = Depends(get_db)): ...

Usage in a script or agent tool:
    from database.session import session_scope

    with session_scope() as session:
        session.add(venue)
"""

from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from typing import Any, Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from core.config import PSYCOPG_URL_PREFIX, get_settings, normalize_database_url
from observability.logger import get_logger

logger = get_logger("database.session")


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Turn on foreign key checks for SQLite, which leaves them off by default."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create an engine for the given URL, or for ``DATABASE_URL`` from settings.

    PostgreSQL is the application database. SQLite URLs are also supported so the
    test suite can run without a database server.
    """
    url = normalize_database_url(database_url or get_settings().database_url)
    if not url.startswith("sqlite"):
        connect_args: dict[str, Any] = {}
        if url.startswith(PSYCOPG_URL_PREFIX):
            # Hosted poolers in transaction mode (Supabase on port 6543, PgBouncer) give
            # each transaction a different server connection, so a statement prepared on
            # one is missing on the next. Turning prepared statements off works everywhere.
            connect_args["prepare_threshold"] = None
        return create_engine(url, pool_pre_ping=True, connect_args=connect_args)

    options: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
    if url in ("sqlite://", "sqlite:///:memory:"):
        # An in-memory database lives inside one connection, so share that connection.
        options["poolclass"] = StaticPool
    engine = create_engine(url, **options)
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the shared application engine, created on first use."""
    engine = create_db_engine()
    logger.info("Created database engine for %s", engine.url.render_as_string(hide_password=True))
    return engine


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the shared session factory bound to the application engine."""
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency that gives each request its own database session.

    The session is rolled back if the request fails and always closed afterwards.
    Code that changes data must call ``session.commit()`` itself.
    """
    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Provide a session that commits on success and rolls back on any error."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
