# Database Developer Onboarding & Contribution Guide

> **Module Role**: Database Architecture & Persistence (SQLite 3, Parameterized SQL, ACID Transactions, Conflict Detection, Indexing)
> **Repository**: `infosys-agentic-ai-event-management-team-b`
> **Target Directory**: `backend/database/`
> **Status**: **Fully Implemented Baseline** (3 core tables, indexes, transaction context managers, venue conflict detection, seed data operational; schema migration scripts and users table ongoing)

---

## A. Module Overview

The database module provides reliable relational data storage for the platform using **SQLite 3** (`backend/database/db.py`). Rather than using heavy ORM abstractions, the system employs **raw parameterized SQL** with strict foreign key constraints, explicit transaction locking (`BEGIN IMMEDIATE`), and specialized conflict detection algorithms to prevent double-booking venues or oversubscribing events.

### Core Capabilities
1. **Strict Relational Integrity**: Enforces foreign key relationships (`PRAGMA foreign_keys = ON;`) on every connection.
2. **Race-Condition Prevention**: Supports immediate transaction locks (`conn.execute("BEGIN IMMEDIATE;")`) for critical write operations (such as participant registration and event creation).
3. **Optimized Indexing**: Includes multi-column and partial unique indexes to guarantee data integrity at the database engine level.
4. **Seed Data Orchestration**: Automatically initializes 4 production-like venues and 3 upcoming events upon first startup.
5. **Conflict Engine**: Pre-built SQL queries that calculate overlapping time windows `[start_time, end_time)` across venues.

> [!NOTE]
> The database currently supports venues, events, and registrations. The `users` table for authentication and an automated schema migration runner are planned. The system is **not production-ready**.

---

## B. Folder Ownership & Monorepo Boundaries

As the Database developer, you are the primary owner of `backend/database/` and collaborate closely with the Backend and Authentication developers.

```text
backend/
â”œâ”€â”€ database/                              # [PRIMARY OWNERSHIP]
â”‚   â”œâ”€â”€ __init__.py
â”‚   â”œâ”€â”€ db.py                              # Connection management, schema DDL, queries, seed scripts
â”‚   â””â”€â”€ migrations/                        # [PLANNED] Schema version migration scripts (e.g. 001_users.sql)
â”œâ”€â”€ data/                                  # [RUNTIME DATA DIRECTORY]
â”‚   â””â”€â”€ events.db                          # Auto-generated SQLite database file
â”œâ”€â”€ tools/                                 # [PRIMARY CONSUMER]
â”‚   â”œâ”€â”€ event_tools.py                     # Executes SQL queries via get_db_connection
â”‚   â”œâ”€â”€ registration_tools.py              # Executes seat reservation queries
â”‚   â””â”€â”€ venue_tools.py                     # Queries venue availability
â”œâ”€â”€ api/                                   # [CONSUMER]
â”‚   â””â”€â”€ chat.py                            # Calls init_db() on startup and get_db_connection() in /health
â””â”€â”€ tests/
    â””â”€â”€ test_tools.py                      # Uses isolated_db fixture to test constraints
```

---

## C. Prerequisites

Before writing or modifying database logic, ensure you possess:
1. **Relational Database Design**: Normalization, foreign key cascading, constraint enforcement, and index selectivity.
2. **SQLite Internals**:
   - Connection semantics and dynamic typing.
   - Enabling `PRAGMA foreign_keys = ON;` (disabled by default in SQLite).
   - Locking modes: `DEFERRED` vs. `IMMEDIATE` vs. `EXCLUSIVE`.
   - SQLite `Row` factory usage for dictionary conversion.
3. **SQL Proficiency**: Writing clean, parameterized SQL without string concatenation (to prevent SQL injection).

---

## D. Initial Setup & Database File

### 1. Environment Activation
```powershell
cd d:\Projects\infosys-agentic-ai-event-management-team-b\backend
.venv\Scripts\Activate.ps1
```

### 2. Configure Database Path
In `backend/.env`, verify the SQLite path:
```ini
DB_PATH=data/events.db
```
When running tests, this path is automatically overridden in memory or pointed to a temporary file via pytest fixtures.

### 3. Initialize & Seed Database
You can initialize the database via Python REPL or running the API:
```python
from database.db import init_db
init_db(seed=True)
```
This generates `backend/data/events.db` containing the seed venues and events.

---

## E. Complete Schema Specifications & Development Workflow

### 1. Schema DDL Definitions

#### `venues` Table
Stores meeting spaces, auditoriums, and halls.
```sql
CREATE TABLE IF NOT EXISTS venues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    location TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    amenities TEXT NOT NULL DEFAULT '[]', -- JSON array of strings
    hourly_rate REAL NOT NULL DEFAULT 0.0,
    is_active INTEGER NOT NULL DEFAULT 1
);
```

#### `events` Table
Stores scheduled conferences, workshops, and meetups.
```sql
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    venue_id INTEGER NOT NULL,
    start_time TEXT NOT NULL,            -- ISO-8601 UTC string (YYYY-MM-DDTHH:MM:SSZ)
    end_time TEXT NOT NULL,              -- ISO-8601 UTC string (YYYY-MM-DDTHH:MM:SSZ)
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    status TEXT NOT NULL DEFAULT 'scheduled'
        CHECK (status IN ('scheduled', 'cancelled', 'completed')),
    category TEXT NOT NULL DEFAULT 'general',
    organizer TEXT NOT NULL DEFAULT 'Event Team',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (venue_id) REFERENCES venues(id)
);
```

#### `registrations` Table
Tracks attendee ticket bookings and cancellations.
```sql
CREATE TABLE IF NOT EXISTS registrations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER NOT NULL,
    participant_name TEXT NOT NULL,
    participant_email TEXT NOT NULL,
    ticket_type TEXT NOT NULL DEFAULT 'standard'
        CHECK (ticket_type IN ('standard', 'vip', 'speaker', 'student')),
    status TEXT NOT NULL DEFAULT 'confirmed'
        CHECK (status IN ('confirmed', 'cancelled')),
    registered_at TEXT NOT NULL,
    cancelled_at TEXT,
    FOREIGN KEY (event_id) REFERENCES events(id)
);
```

#### Engine Indexes
```sql
-- Prevents duplicate active registrations for the same participant on an event
CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_registration
    ON registrations(event_id, lower(participant_email))
    WHERE status = 'confirmed';

-- Accelerates conflict detection queries across venue schedule windows
CREATE INDEX IF NOT EXISTS idx_events_venue_time
    ON events(venue_id, start_time, end_time);

-- Optimizes filtering by event status
CREATE INDEX IF NOT EXISTS idx_events_status
    ON events(status);
```

---

### 2. Core Python Database Functions (`backend/database/db.py`)

- `get_db_connection(immediate: bool = False)`: Context manager yielding an active `sqlite3.Connection`. Automatically executes `PRAGMA foreign_keys = ON;`, manages `BEGIN IMMEDIATE` if `immediate=True`, commits on clean exit, and rolls back on exception.
- `row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None`: Converts a SQLite row to a Python dictionary and automatically decodes `amenities` from JSON string to list.
- `find_venue_conflicts(conn, venue_id, start_time, end_time, exclude_event_id=None)`: Returns all non-cancelled events at `venue_id` where `start_time < existing.end_time AND end_time > existing.start_time`.
- `get_confirmed_registration_count(conn, event_id)`: Executes fast count query on active registrations.
- `normalize_iso_datetime(value: str) -> str`: Normalizes diverse datetime strings to standard canonical UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`).
- `utc_now_iso() -> str`: Returns current UTC timestamp in ISO-8601 string format.

---

## F. Integration Guidelines

### 1. Safe Transaction Execution for Tools & APIs
Always use `immediate=True` when checking capacity or modifying reservations to prevent concurrency race conditions:
```python
from database.db import get_db_connection, get_confirmed_registration_count

with get_db_connection(immediate=True) as conn:
    # 1. Fetch current capacity
    event = conn.execute("SELECT capacity FROM events WHERE id = ?", (event_id,)).fetchone()
    current_regs = get_confirmed_registration_count(conn, event_id)

    if current_regs >= event["capacity"]:
        raise ValueError("Event capacity reached")

    # 2. Insert registration safely
    conn.execute(
        "INSERT INTO registrations (event_id, participant_name, participant_email, registered_at) VALUES (?, ?, ?, ?)",
        (event_id, name, email, utc_now_iso())
    )
```

### 2. Collaborating with the Authentication Developer (`users` Table)
You will collaborate with the Auth developer to introduce the `users` table:
```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'attendee' CHECK (role IN ('attendee', 'organizer', 'admin')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

---

## G. Testing

### 1. Isolated Testing Fixture
`tests/test_tools.py` provides the `isolated_db` fixture, creating a clean temporary SQLite database per test:
```python
@pytest.fixture()
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_events.db"
    monkeypatch.setenv("DB_PATH", str(db_file))
    init_db(seed=True)
    return db_file
```

### 2. Testing Constraints and Conflict Checks
Run database constraint and tool tests:
```powershell
pytest -v tests/test_tools.py -k "test_create_event_validations_and_conflicts or test_register_and_cancel_participant"
```

Verify that:
- Overlapping booking windows trigger conflict errors.
- Duplicate registrations for the same email trigger unique index errors.
- Capacity constraints (`capacity > 0`) are respected.

---

## H. Git Contribution Workflow

### 1. Branch Naming Convention
- `feature/database-users-table`
- `feature/database-migration-engine`
- `feature/database-audit-logs`
- `feature/database-indexes`

### 2. Commit Message Standards
- `feat(db): add users table schema and user lookup helpers`
- `fix(db): correct timestamp formatting in normalize_iso_datetime`
- `perf(db): add index on registrations event_id and status`
- `test(db): verify concurrent transaction locking under immediate mode`

### 3. Pull Request Requirements
- Attach exact SQL DDL diffs.
- Provide verification that existing tests pass without regressions.
- If schema alters existing tables, explain the migration / backward compatibility path.

---

## I. Database Completion Checklist

- [ ] Verify `data/events.db` auto-generates with seed data on clean clone.
- [ ] Implement `users` table DDL in `backend/database/db.py` for authentication.
- [ ] Add query helper functions: `create_user`, `get_user_by_email`, `get_user_by_id`.
- [ ] Implement a migration manager (e.g. tracking schema versions in a `_schema_migrations` table).
- [ ] Add SQL performance query tests for venue availability lookups under large event counts.
- [ ] Validate foreign key cascade rules (e.g. event cancellation handling).
- [ ] Ensure `pytest -v tests/test_tools.py` passes 100%.
