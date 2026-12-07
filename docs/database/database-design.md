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
    EVENT_TICKET_TYPES {
        int id PK
        int event_id FK
        string name
        int price
        int seats
        string description
    }
    REGISTRATIONS {
        int id PK
        int user_id FK
        int event_id FK
        int ticket_type_id FK
        string ticket_type
        int ticket_price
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
| `latitude`, `longitude` | float, optional | Where the venue is on the map. Looked up from the address when the venue is created or its address changes; empty when nothing was found |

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
| `image_url` | varchar(500) | Address of the event image, null when there is none. The file itself is in Cloudflare R2 (or `data/uploads` in development), not in the database |
| `created_by` | integer | Foreign key to `users.id`, set to null if that user is deleted |
| `created_at`, `updated_at` | timestamptz | UTC |

Events are never deleted. Cancelling sets `status` to `cancelled`, which keeps the history and frees the venue.

### `event_ticket_types` — `models/ticket_type.py`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | integer | Primary key |
| `event_id` | integer | Foreign key to `events.id`. Deleted with the event |
| `name` | varchar(60) | For example `VIP`. Unique per event, ignoring case (checked by the API) |
| `price` | integer | Whole rupees, `0` or more. `0` is free |
| `seats` | integer | Seats kept for this type, more than `0`. Null shares the event's seats |
| `description` | varchar(300) | What the ticket includes |
| `created_at` | timestamptz | UTC |

An event with no rows here is free. The app takes no payments; the price is shown to attendees.

### `registrations` — `models/registration.py`

| Column | Type | Notes |
| :--- | :--- | :--- |
| `id` | integer | Primary key |
| `user_id` | integer | Foreign key to `users.id`. Deleted with the user |
| `event_id` | integer | Foreign key to `events.id` |
| `ticket_type_id` | integer | Foreign key to `event_ticket_types.id`, set to null if the ticket type is removed. Null on events without ticket types |
| `ticket_type` | varchar(60) | The ticket type's name when the person registered; `standard` on events without ticket types |
| `ticket_price` | integer | The price in rupees when the person registered; null on events without ticket types |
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
| `agent_runs` | One user message handled by the agent | `run_id` (unique UUID), `session_id`, `user_id`, `user_request`, `intent`, `final_response`, `response_data` (the event cards, follow-up suggestions and sources shown with the answer), `status` (`success` or `error`), `error`, `latency_ms`, `created_at` |
| `tool_calls` | One tool executed during a run | `run_id`, `sequence`, `tool_name`, `tool_input` (JSON), `tool_output` (JSON), `success`, `error`, `latency_ms` |

Together these hold every field the roadmap's logging section lists. Deleting a session deletes its runs and their tool calls.

### `audit_logs` — `models/audit.py`

A permanent record of who changed what: `user_id`, `action` (for example `user.update`), `entity_type`, `entity_id`, `details` (JSON with old and new values), `created_at`. Written through `services/audit_service.py`. User management writes to it today.

### Knowledge base — `models/knowledge.py`

| Table | One row is | Main columns |
| :--- | :--- | :--- |
| `knowledge_documents` | One policy or FAQ file | `title`, `source` (unique file name), `category`, `event_id` or `venue_id` (empty for a site-wide policy, never both), `content_hash` |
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
| `add_image_url_to_events` | The `events.image_url` column |
| `add_response_data_to_agent_runs` | The `agent_runs.response_data` column, so a saved chat can be shown again with its event cards |
| `move_seed_event_images_to_r2` | No table change. Points the sample events' pictures at the copies in the R2 bucket |
| `add_venue_coordinates` | The `venues.latitude` and `venues.longitude` columns, filled in for the starter venues |
| `link_policies_to_events_and_venues` | `knowledge_documents.event_id` and `venue_id`, so a policy can belong to one event or one venue |

### Supabase

The hosted database is on Supabase. Alembic remains the only place where the schema is defined; the same migrations are also kept as plain SQL in `supabase/migrations/` for the Supabase SQL editor and `supabase db push`. After adding a migration, export it and commit the new file:

```bash
uv run python -m database.supabase_sql --name add_column --from <previous revision id>
```

`tests/test_supabase_sql.py` fails when the newest file in `supabase/migrations/` is behind the newest Alembic migration. See `supabase/README.md` for how the files are applied.

A `postgres://` or `postgresql://` connection string is accepted as it is, and prepared statements are turned off for PostgreSQL connections, so both Supabase poolers (session on port 5432, transaction on port 6543) can be used.

---

## 8. Starter Data

```bash
uv run python -m database.seed
uv run python -m database.seed --admin-email admin@example.com --admin-name "Team Admin"
```

The seed adds what is missing and is safe to run again. The admin password is read from the `SEED_ADMIN_PASSWORD` environment variable, or asked for at a prompt. An existing admin's password is never changed.

**Venues** (15, in 12 cities; the location always ends with the city and state, which the website reads to place the venue on the map)

| Name | Location | Capacity |
| :--- | :--- | :---: |
| Chennai Trade Centre | Mount Poonamallee Rd, Nandambakkam, Chennai, Tamil Nadu | 1500 |
| IIT Madras Research Park Auditorium | Kanagam Rd, Taramani, Chennai, Tamil Nadu | 450 |
| CODISSIA Trade Fair Complex | Avinashi Rd, Coimbatore, Tamil Nadu | 1200 |
| Infosys Convention Centre | Electronics City Phase 1, Bengaluru, Karnataka | 900 |
| NIMHANS Convention Centre | Hosur Rd, Bengaluru, Karnataka | 750 |
| Infosys Mysuru Campus Auditorium | Hebbal Industrial Area, Mysuru, Karnataka | 600 |
| HITEX Exhibition Centre | Izzat Nagar, Hyderabad, Telangana | 2000 |
| T-Hub Innovation Hall | Knowledge City, Raidurg, Hyderabad, Telangana | 400 |
| MCCIA Trade Tower Hall | Senapati Bapat Rd, Pune, Maharashtra | 350 |
| Nehru Centre Hall | Dr Annie Besant Rd, Worli, Mumbai, Maharashtra | 700 |
| Kerala Startup Mission Innovation Zone | Kinfra Hi-Tech Park, Kalamassery, Kochi, Kerala | 300 |
| Technopark Park Centre Auditorium | Technopark Campus, Kazhakkoottam, Thiruvananthapuram, Kerala | 500 |
| India Habitat Centre | Lodhi Rd, Delhi, Delhi | 500 |
| Biswa Bangla Convention Centre | Action Area II, New Town, Kolkata, West Bengal | 1500 |
| Gujarat University Convention Centre | 132 Feet Ring Rd, Memnagar, Ahmedabad, Gujarat | 1000 |

**Events** (18, added only when the events table is empty, spread over the six weeks after the seed runs; each has a picture from `frontend/public/images/events/`)

| Title | Venue | Capacity | Category |
| :--- | :--- | :---: | :--- |
| GenAI Build Night | NIMHANS Convention Centre | 400 | ai-ml |
| Protothon — National Prototyping Challenge | Infosys Convention Centre | 600 | hackathon |
| Operation Blackout — Cybersecurity Sprint | T-Hub Innovation Hall | 250 | competition |
| CodeClash — Competitive Programming Finals | IIT Madras Research Park Auditorium | 300 | competition |
| On-Device AI for Mobile Workshop | MCCIA Trade Tower Hall | 120 | workshop |
| Campus Ideathon | Infosys Mysuru Campus Auditorium | 450 | ideathon |
| HackAnywhere — Hybrid Hackathon | Kerala Startup Mission Innovation Zone | 200 | hackathon |
| Founders Pitch Day | Nehru Centre Hall | 300 | competition |
| Open Source Contribution Weekend | Technopark Park Centre Auditorium | 250 | workshop |
| Makers Hardware Hackathon | CODISSIA Trade Fair Complex | 500 | hackathon |
| Data Science Bootcamp | India Habitat Centre | 200 | ai-ml |
| RoboRumble Robotics Challenge | Chennai Trade Centre | 800 | competition |
| Civic Tech Hackathon | Biswa Bangla Convention Centre | 600 | hackathon |
| Cloud Native Day | HITEX Exhibition Centre | 1200 | conference |
| Design Jam | Gujarat University Convention Centre | 300 | ideathon |
| AI Builders Summit | Infosys Convention Centre | 850 | conference |
| Namma Hack — 24-Hour Hackathon | NIMHANS Convention Centre | 500 | hackathon |
| Student Innovation Awards | Chennai Trade Centre | 1000 | competition |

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
