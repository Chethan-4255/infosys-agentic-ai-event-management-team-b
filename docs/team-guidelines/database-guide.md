# Database Developer Guide

> **Module**: Database (PostgreSQL, SQLAlchemy 2, Alembic)
> **Code**: `backend/models/`, `backend/database/`
> **Status**: Implemented. Ten tables, constraints, migrations, and a seed script.

The full schema is described in [../database/database-design.md](../database/database-design.md). This guide explains how to work on it.

---

## A. What Lives Where

```text
backend/
├── models/                     One file per table group
│   ├── user.py                 users
│   ├── venue.py                venues
│   ├── event.py                events
│   ├── registration.py         registrations
│   ├── agent.py                agent_sessions, agent_runs, tool_calls
│   ├── audit.py                audit_logs
│   └── knowledge.py            knowledge_documents, knowledge_chunks
├── database/
│   ├── base.py                 Base class for models, constraint naming rules
│   ├── session.py              Engine, get_db (for endpoints), session_scope (for scripts and tools)
│   ├── types.py                UTCDateTime column type, utc_now, as_utc
│   ├── seed.py                 Starter venues, events, admin user
│   └── migrations/             Alembic scripts (env.py, versions/)
└── alembic.ini
```

The database address comes from `DATABASE_URL` in `backend/.env`, read through `core/config.py`.

---

## B. Setup

From `backend/`:

```bash
uv sync
uv run alembic upgrade head
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
```

You need a running PostgreSQL. The quickest way is `docker compose up -d db` from the repository root.

---

## C. Changing the Schema

1. Edit or add a model in `backend/models/`. If it is a new file, import the model in `models/__init__.py`.
2. Create the migration:
   ```bash
   uv run alembic revision --autogenerate -m "add phone to users"
   ```
3. Open the new file in `database/migrations/versions/` and read it. Autogenerate is a starting point, not a guarantee.
4. Apply it and run the tests:
   ```bash
   uv run alembic upgrade head
   uv run pytest
   ```
5. Commit the model and the migration together.

`tests/test_migrations.py` fails when a model was changed without a migration, and prints the command to run.

### Rules for models

- Use `Mapped[...]` and `mapped_column(...)` with type hints.
- Use `UTCDateTime` for every date and time column, never plain `DateTime`.
- Put single-row rules in the table as constraints (`CheckConstraint`, `unique=True`). Give check constraints a short `name`; the full name is built by the naming convention in `database/base.py`.
- Add an index for any column that is filtered or joined on often.
- Rules that involve more than one row (double booking, capacity) belong in `backend/services/`.

---

## D. Using a Session

In an endpoint:

```python
from api.deps import DbSession

@router.get("/api/venues")
def list_venues(db: DbSession): ...
```

In a script or an agent tool:

```python
from database.session import session_scope

with session_scope() as session:   # commits on success, rolls back on error
    session.add(venue)
```

Services call `session.commit()` themselves after a change. `get_db` only rolls back on an error and closes the session.

---

## E. Testing

Tests run on an in-memory SQLite database created fresh for every test, so no server is needed.

```bash
uv run pytest tests/test_models.py tests/test_agent_models.py tests/test_migrations.py tests/test_seed.py
```

Use the `db_session` fixture and the helpers in `tests/factories.py`:

```python
def test_venue_capacity_must_be_positive(db_session):
    with pytest.raises(IntegrityError):
        make_venue(db_session, capacity=0)
```

SQLite ignores row locks, so behaviour under real concurrency must be checked on PostgreSQL.

---

## F. Git Workflow

- Branches: `feature/database-<topic>`, for example `feature/database-add-waitlist`.
- Commits: `feat(db): add waitlist table`, `fix(db): correct index on events`.
- A pull request that changes a model must include its migration and say whether existing data needs any manual step.

---

## G. Open Work

- [ ] Add the embedding column to `knowledge_chunks` with pgvector when the RAG pipeline moves to PostgreSQL.
- [ ] Run the full test suite against PostgreSQL in addition to SQLite.
- [ ] Write audit log entries for event and venue changes (user changes are already recorded).
