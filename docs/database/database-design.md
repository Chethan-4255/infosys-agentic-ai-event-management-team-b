# 🗄️ Database Design & Relational Schema

This document details the relational database architecture, Entity-Relationship (ER) model, index strategies, transaction locking patterns, and initial seed datasets implemented for the **Smart Event Management Platform**.

> [!NOTE]
> - Database Engine: **SQLite 3**
> - Storage Location: `backend/data/events.db` (Configurable via `DB_PATH`)
> - Foreign Keys: Strictly enabled (`PRAGMA foreign_keys = ON;`)
> - Transaction Locking: `BEGIN IMMEDIATE;` to serialize concurrent write operations

---

## 1. Entity-Relationship (ER) Diagram

The datastore consists of three primary tables structured in a 1-to-Many hierarchy:

```mermaid
erDiagram
    VENUES ||--o{ EVENTS : hosts
    EVENTS ||--o{ REGISTRATIONS : has

    VENUES {
        INTEGER id PK "AUTOINCREMENT"
        TEXT name UK "UNIQUE NOT NULL"
        TEXT location "NOT NULL"
        INTEGER capacity "NOT NULL, CHECK (capacity > 0)"
        TEXT amenities "NOT NULL, JSON Array"
        REAL hourly_rate "NOT NULL, DEFAULT 0.0"
        INTEGER is_active "NOT NULL, DEFAULT 1"
    }

    EVENTS {
        INTEGER id PK "AUTOINCREMENT"
        TEXT title "NOT NULL"
        TEXT description "NOT NULL DEFAULT ''"
        INTEGER venue_id FK "REFERENCES venues(id)"
        TEXT start_time "NOT NULL ISO-8601"
        TEXT end_time "NOT NULL ISO-8601"
        INTEGER capacity "NOT NULL, CHECK (capacity > 0)"
        TEXT status "NOT NULL DEFAULT 'scheduled'"
        TEXT category "NOT NULL DEFAULT 'general'"
        TEXT organizer "NOT NULL DEFAULT 'Event Team'"
        TEXT created_at "NOT NULL ISO-8601"
        TEXT updated_at "NOT NULL ISO-8601"
    }

    REGISTRATIONS {
        INTEGER id PK "AUTOINCREMENT"
        INTEGER event_id FK "REFERENCES events(id)"
        TEXT participant_name "NOT NULL"
        TEXT participant_email "NOT NULL"
        TEXT ticket_type "NOT NULL DEFAULT 'standard'"
        TEXT status "NOT NULL DEFAULT 'confirmed'"
        TEXT registered_at "NOT NULL ISO-8601"
        TEXT cancelled_at "NULLABLE ISO-8601"
    }
```

---

## 2. Table Specifications

### 2.1 `venues` Table
Stores physical or virtual venues available for event hosting.

```sql
CREATE TABLE IF NOT EXISTS venues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    location TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    amenities TEXT NOT NULL DEFAULT '[]',
    hourly_rate REAL NOT NULL DEFAULT 0.0,
    is_active INTEGER NOT NULL DEFAULT 1
);
```

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | Primary Key, Autoincrement | Unique venue identifier |
| `name` | `TEXT` | Unique, Not Null | Human-readable venue name |
| `location` | `TEXT` | Not Null | Building, room, or geographical description |
| `capacity` | `INTEGER` | Not Null, `CHECK (capacity > 0)` | Maximum safe attendee capacity (fire code limit) |
| `amenities` | `TEXT` | Not Null, Default `'[]'` | JSON array of available equipment (e.g., `["stage", "4k_projector"]`) |
| `hourly_rate` | `REAL` | Not Null, Default `0.0` | Rental cost per hour in USD |
| `is_active` | `INTEGER` | Not Null, Default `1` | `1` = active/bookable, `0` = decommissioned/maintenance |

---

### 2.2 `events` Table
Stores scheduled events hosted within venues.

```sql
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    venue_id INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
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

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | Primary Key, Autoincrement | Unique event identifier |
| `title` | `TEXT` | Not Null | Event title |
| `description` | `TEXT` | Not Null, Default `''` | Long-form event description |
| `venue_id` | `INTEGER` | Not Null, FK -> `venues(id)` | Venue where the event takes place |
| `start_time` | `TEXT` | Not Null | UTC ISO-8601 start timestamp (`YYYY-MM-DDTHH:MM:SSZ`) |
| `end_time` | `TEXT` | Not Null | UTC ISO-8601 end timestamp (strictly `> start_time`) |
| `capacity` | `INTEGER` | Not Null, `CHECK (capacity > 0)` | Maximum seats (must not exceed `venues.capacity`) |
| `status` | `TEXT` | Not Null, CHECK enum | Status: `'scheduled'`, `'cancelled'`, or `'completed'` |
| `category` | `TEXT` | Not Null, Default `'general'` | Category: `'conference'`, `'workshop'`, `'networking'`, etc. |
| `organizer` | `TEXT` | Not Null, Default `'Event Team'` | Organizing department, team, or individual |
| `created_at` | `TEXT` | Not Null | Creation timestamp in UTC ISO-8601 |
| `updated_at` | `TEXT` | Not Null | Last modification timestamp in UTC ISO-8601 |

---

### 2.3 `registrations` Table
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

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | Primary Key, Autoincrement | Unique registration ticket identifier |
| `event_id` | `INTEGER` | Not Null, FK -> `events(id)` | Event the ticket is booked for |
| `participant_name` | `TEXT` | Not Null | Full legal name of the participant |
| `participant_email` | `TEXT` | Not Null | Lowercased, validated email address |
| `ticket_type` | `TEXT` | Not Null, CHECK enum | Ticket tier: `'standard'`, `'vip'`, `'speaker'`, `'student'` |
| `status` | `TEXT` | Not Null, CHECK enum | Ticket state: `'confirmed'` or `'cancelled'` |
| `registered_at` | `TEXT` | Not Null | Registration booking timestamp in UTC ISO-8601 |
| `cancelled_at` | `TEXT` | Nullable | Cancellation timestamp (populated if ticket cancelled) |

---

## 3. Database Indexes

To maintain performance under high read frequencies and enforce business integrity at the database level:

```sql
-- 1. Partial Unique Index: Prevent multiple active tickets for the same email per event
CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_registration
    ON registrations(event_id, lower(participant_email))
    WHERE status = 'confirmed';

-- 2. Composite Index: Optimize venue conflict queries across time windows
CREATE INDEX IF NOT EXISTS idx_events_venue_time
    ON events(venue_id, start_time, end_time);

-- 3. Status Index: Optimize filtering active vs cancelled events
CREATE INDEX IF NOT EXISTS idx_events_status
    ON events(status);
```

### Why a Partial Unique Index?
The `idx_unique_active_registration` index allows a participant who previously cancelled their registration (`status = 'cancelled'`) to re-register for the same event later, while strictly prohibiting more than one simultaneous `'confirmed'` registration for the same email address.

---

## 4. Concurrency & Transaction Strategy

### 1. Foreign Key Enforcement
By default in SQLite, foreign key validation is disabled. Our connection manager (`get_db_connection()`) executes `PRAGMA foreign_keys = ON;` immediately on opening every connection:
- Prevents creating events referencing non-existent venues.
- Prevents creating registrations referencing non-existent events.

### 2. Immediate Transaction Locking (`BEGIN IMMEDIATE;`)
To eliminate race conditions during concurrent bookings:
```python
@contextmanager
def get_db_connection(immediate: bool = False) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        if immediate:
            conn.execute("BEGIN IMMEDIATE;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
```
When `immediate=True`, SQLite instantly obtains a write lock (`RESERVED` lock). Any concurrent transaction attempting another `BEGIN IMMEDIATE` will wait up to the 15.0s timeout rather than causing an inconsistent read-then-write collision.

### 3. Venue Conflict Query Logic
A venue conflict occurs if an existing non-cancelled event overlaps the interval `[start_time, end_time)`:
```sql
SELECT id, title, start_time, end_time, status
FROM events
WHERE venue_id = :venue_id
  AND status != 'cancelled'
  AND start_time < :end_time
  AND end_time > :start_time
```

---

## 5. Seed Data Inventory

When `init_db(seed=True)` executes on an empty database, the following datasets are seeded:

### 5.1 Seeded Venues (4 Records)
1. **Grand Ballroom**: Building A, Level 1; Capacity 300; $450/hr. Amenities: `["stage", "4k_projector", "sound_system", "catering_kitchen"]`.
2. **Innovation Hub**: Building B, Level 3; Capacity 80; $180/hr. Amenities: `["whiteboards", "dual_screens", "high_speed_wifi", "video_conferencing"]`.
3. **Executive Boardroom**: Building A, Level 5; Capacity 25; $120/hr. Amenities: `["conference_phone", "4k_display", "espresso_bar"]`.
4. **Rooftop Pavilion**: Building C, Rooftop; Capacity 150; $320/hr. Amenities: `["outdoor_lighting", "acoustic_pa", "lounge_seating"]`.

### 5.2 Seeded Events (3 Records)
1. **Annual AI Builders Summit**:
   - Venue: Grand Ballroom (Venue ID: 1)
   - Date: Now + 3 days (09:00Z to 17:00Z)
   - Capacity: 250 | Category: `conference` | Organizer: `AI Platform Team`
2. **LangGraph Hands-On Workshop**:
   - Venue: Innovation Hub (Venue ID: 2)
   - Date: Now + 5 days (13:00Z to 16:00Z)
   - Capacity: 60 | Category: `workshop` | Organizer: `Developer Relations`
3. **Founders & Tech Networking Mixer**:
   - Venue: Rooftop Pavilion (Venue ID: 4)
   - Date: Now + 7 days (18:00Z to 21:00Z)
   - Capacity: 120 | Category: `networking` | Organizer: `Community Ops`
