# Database Design & Relational Schema

This document describes the database of the **Smart Event Management Platform**: its tables, the rules the database enforces, how the schema is changed, and the starter data.

> [!NOTE]
> - Database engine: **PostgreSQL** with the **pgvector** extension (the automated tests run on in-memory SQLite)
> - Access: **SQLAlchemy 2** ORM models in `backend/models/`
> - Schema changes: **Alembic** migrations in `backend/database/migrations/`
> - Connection: `DATABASE_URL` in `backend/.env`, read through `core/config.py`

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ REGISTRATIONS : makes
    USERS ||--o{ EVENTS : creates
    VENUES ||--o{ EVENTS : hosts
    EVENTS ||--o{ REGISTRATIONS : has
    USERS ||--o{ AGENT_SESSIONS : owns
    AGENT_SESSIONS ||--o{ AGENT_RUNS : contains
    AGENT_RUNS ||--o{ TOOL_CALLS : runs
    USERS ||--o{ AUDIT_LOGS : performs
    KNOWLEDGE_DOCUMENTS ||--o{ KNOWLEDGE_CHUNKS : "is split into"

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role "ADMIN or USER"
        bool is_active
    }
    VENUES {
        int id PK
        string name UK
        string location
        int capacity
        json amenities
        float hourly_rate
        bool is_active
    }
    EVENTS {
        int id PK
        string title
        int venue_id FK
        datetime start_time
        datetime end_time
        int capacity
        string status
        int created_by FK
    }
    REGISTRATIONS {
        int id PK
        int user_id FK
        int event_id FK
        string ticket_type
        string status
        datetime registered_at
        datetime cancelled_at
    }
```

---

## 2. Core Tables

### `users` — `models/user.py`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | integer | Primary key |
| `name` | varchar(150) | |
| `email` | varchar(254) | Unique. Stored trimmed and in lower case |
| `password_hash` | varchar(255) | bcrypt hash. The plain password is never stored |
| `role` | varchar(20) | `ADMIN` or `USER` (check constraint). Default `USER` |
| `is_active` | boolean | `false` suspends the account |
| `created_at`, `updated_at` | timestamptz | UTC |

### `venues` — `models/venue.py`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | integer | Primary key |
| `name` | varchar(150) | Unique |
| `location` | varchar(255) | |
| `capacity` | integer | Must be greater than 0 |
| `amenities` | JSON | List of strings |
| `hourly_rate` | float | Must not be negative |
| `is_active` | boolean | Inactive venues cannot host new events |

### `events` — `models/event.py`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | integer | Primary key |
| `title` | varchar(200) | |
| `description` | text | |
| `venue_id` | integer | Foreign key to `venues.id` |
| `start_time`, `end_time` | timestamptz | UTC. `end_time` must be after `start_time` |
| `capacity` | integer | Must be greater than 0 |
| `status` | varchar(20) | `scheduled`, `cancelled`, or `completed` |
| `category` | varchar(50) | For example `workshop` |
| `organizer` | varchar(150) | |
| `created_by` | integer | Foreign key to `users.id`, set to null if that user is deleted |
| `created_at`, `updated_at` | timestamptz | UTC |

Events are never deleted. Cancelling sets `status` to `cancelled`, which keeps the history and frees the venue.

### `registrations` — `models/registration.py`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | integer | Primary key |
| `user_id` | integer | Foreign key to `users.id`. Deleted with the user |
| `event_id` | integer | Foreign key to `events.id` |
| `ticket_type` | varchar(20) | `standard`, `vip`, `speaker`, or `student` |
| `status` | varchar(20) | `confirmed` or `cancelled` |
| `registered_at` | timestamptz | UTC |
| `cancelled_at` | timestamptz | Null while confirmed |

Registrations are cancelled, not deleted, so a user's history is kept.

---

## 3. Supporting Tables

### Agent observability — `models/agent.py`

| Table | One row is | Main columns |
| :--- | :--- | :--- |
| `agent_sessions` | One chat conversation | `session_key` (unique), `user_id`, `started_at`, `last_active_at` |
| `agent_runs` | One user message handled by the agent | `run_id` (unique UUID), `session_id`, `user_id`, `user_request`, `intent`, `final_response`, `status` (`success` or `error`), `error`, `latency_ms`, `created_at` |
| `tool_calls` | One tool executed during a run | `run_id`, `sequence`, `tool_name`, `tool_input` (JSON), `tool_output` (JSON), `success`, `error`, `latency_ms` |

Together these hold every field the roadmap's logging section lists. Deleting a session deletes its runs and their tool calls.

### `audit_logs` — `models/audit.py`

A permanent record of who changed what: `user_id`, `action` (for example `user.update`), `entity_type`, `entity_id`, `details` (JSON with old and new values), `created_at`. Written through `services/audit_service.py`. User management writes to it today.

### Knowledge base — `models/knowledge.py`

| Table | One row is | Main columns |
| :--- | :--- | :--- |
| `knowledge_documents` | One policy or FAQ file | `title`, `source` (unique file name), `category`, `content_hash` |
| `knowledge_chunks` | One piece of a document's text | `document_id`, `chunk_index`, `content`, `embedding` |

`knowledge_chunks.embedding` is a pgvector `vector(384)` column holding the bge-small-en-v1.5 embedding of the chunk. Policy search orders chunks by cosine distance to the question's embedding. Under SQLite, used only by the tests, the column is stored as JSON and the distance is computed in Python.

---

## 4. Rules Enforced by the Database

| Rule | How |
| :--- | :--- |
| One account per email | Unique constraint on `users.email` |
| Role is `ADMIN` or `USER` | Check constraint |
| Capacity is positive | Check constraints on `venues.capacity` and `events.capacity` |
| An event ends after it starts | Check constraint on `events` |
| Status values are valid | Check constraints on `events.status`, `registrations.status`, `agent_runs.status` |
| A user has one confirmed registration per event | Partial unique index on `(event_id, user_id)` where `status = 'confirmed'` |
| Rows point at existing rows | Foreign keys |

The partial unique index ignores cancelled rows, which is what lets a user register again after cancelling.

### Indexes

| Index | Purpose |
| :--- | :--- |
| `ix_events_venue_time` on `(venue_id, start_time, end_time)` | Venue double-booking check |
| `ix_events_status` | Filtering events by status |
| `ix_registrations_user_id` | "My registrations" |
| `ix_agent_runs_created_at`, `ix_agent_runs_session_id`, `ix_agent_runs_user_id` | Agent activity listing |
| `ix_tool_calls_run_id` | Tool calls of a run |
| `ix_audit_logs_entity`, `ix_audit_logs_created_at`, `ix_audit_logs_user_id` | History of one row, recent activity |

Every constraint and index has a fixed name (see `NAMING_CONVENTION` in `database/base.py`) so migrations can change them by name.

---

## 5. Rules Enforced by the Services

Some rules need more than one row and live in `backend/services/`:

- **No double booking.** Two non-cancelled events at the same venue cannot overlap. An event that ends exactly when another starts is allowed. The venue row is locked while a booking is checked and written.
- **Event fits its venue.** An event's capacity cannot exceed the venue's capacity, and a venue cannot be shrunk below an upcoming event.
- **No overbooking.** A registration is refused when the event is full. The event row is locked while seats are counted, so two people cannot take the last seat.
- **Capacity cannot drop below the number registered.**
- **Only scheduled events accept registrations.**
- **Cancelling an event cancels its confirmed registrations.**

Row locks (`SELECT ... FOR UPDATE`) take effect on PostgreSQL. SQLite ignores them, which is acceptable for tests.

---

## 6. Dates and Times

Every datetime column uses the `UTCDateTime` type from `database/types.py`. It stores UTC and always returns timezone-aware UTC values, on both PostgreSQL and SQLite. A datetime without a timezone is treated as UTC.

---

## 7. Changing the Schema

Run these from `backend/`.

```bash
uv run alembic upgrade head                              # apply all migrations
uv run alembic revision --autogenerate -m "add column"   # create a migration after changing a model
uv run alembic downgrade -1                              # undo the last migration
```

After changing a model, always create a migration and commit it with the model. `tests/test_migrations.py` fails when the models and the migrations disagree.

| Migration | Creates |
| :--- | :--- |
| `create_core_tables` | `users`, `venues`, `events`, `registrations` |
| `add_agent_audit_and_knowledge_tables` | `agent_sessions`, `agent_runs`, `tool_calls`, `audit_logs`, `knowledge_documents`, `knowledge_chunks` |
| `add_embedding_to_knowledge_chunks` | The pgvector extension and the `knowledge_chunks.embedding` column |

---

## 8. Starter Data

```bash
uv run python -m database.seed
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
```

The seed adds what is missing and is safe to run again. The admin password is read from the `SEED_ADMIN_PASSWORD` environment variable, or asked for at a prompt. An existing admin's password is never changed.

**Venues**

| Name | Location | Capacity | Hourly rate |
| :--- | :--- | :---: | :---: |
| Grand Ballroom | Building A, Level 1 | 300 | 450 |
| Innovation Hub | Building B, Level 3 | 80 | 180 |
| Executive Boardroom | Building A, Level 5 | 25 | 120 |
| Rooftop Pavilion | Building C, Rooftop | 150 | 320 |

**Events** (added only when the events table is empty, dated a few days after the seed runs)

| Title | Venue | Capacity | Category |
| :--- | :--- | :---: | :--- |
| Annual AI Builders Summit | Grand Ballroom | 250 | conference |
| LangGraph Hands-On Workshop | Innovation Hub | 60 | workshop |
| Founders & Tech Networking Mixer | Rooftop Pavilion | 120 | networking |

---

## 9. Using the Database in Code

In an endpoint, take a session from the `DbSession` dependency and call a service:

```python
from api.deps import CurrentUser, DbSession
from services import event_service

@router.get("/api/events/{event_id}")
def get_event(event_id: int, _user: CurrentUser, db: DbSession):
    return event_service.get_event(db, event_id)
```

In a script or an agent tool, open a session with `session_scope()`, which commits on success and rolls back on an error:

```python
from database.session import session_scope

with session_scope() as session:
    events = event_service.search_events(session, category="workshop")
```

In tests, use the `db_session` and `client` fixtures from `tests/conftest.py`. Each test gets a fresh in-memory database.
