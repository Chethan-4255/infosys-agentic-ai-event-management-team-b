"""SQLite database initialization, connection management, and shared query helpers."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from observability.logger import get_logger

logger = get_logger("database")

DEFAULT_DB_PATH = "data/events.db"


def get_db_path() -> str:
    """Return the configured SQLite database file path."""
    return os.getenv("DB_PATH", DEFAULT_DB_PATH)


def utc_now_iso() -> str:
    """Return the current UTC timestamp in canonical ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_iso_datetime(value: str) -> str:
    """Parse an ISO-8601 datetime string and normalize it to UTC ISO-8601."""
    cleaned = value.strip()
    if cleaned.endswith("Z"):
        cleaned = f"{cleaned[:-1]}+00:00"
    parsed = datetime.fromisoformat(cleaned)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def get_db_connection(immediate: bool = False) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with commit/rollback handling."""
    db_path = get_db_path()
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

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


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    """Convert a SQLite row to a plain dictionary, decoding JSON fields when present."""
    if row is None:
        return None
    data = dict(row)
    if "amenities" in data and isinstance(data["amenities"], str):
        try:
            data["amenities"] = json.loads(data["amenities"])
        except json.JSONDecodeError:
            pass
    return data


def find_venue_conflicts(
    conn: sqlite3.Connection,
    venue_id: int,
    start_time: str,
    end_time: str,
    exclude_event_id: int | None = None,
) -> list[dict[str, Any]]:
    """Return non-cancelled events that overlap [start_time, end_time) at a venue."""
    query = """
        SELECT id, title, start_time, end_time, status
        FROM events
        WHERE venue_id = ?
          AND status != 'cancelled'
          AND start_time < ?
          AND end_time > ?
    """
    params: list[Any] = [venue_id, end_time, start_time]
    if exclude_event_id is not None:
        query += " AND id != ?"
        params.append(exclude_event_id)
    query += " ORDER BY start_time ASC"

    rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def get_confirmed_registration_count(conn: sqlite3.Connection, event_id: int) -> int:
    """Return the count of active confirmed registrations for an event."""
    row = conn.execute(
        """
        SELECT COUNT(*) AS cnt
        FROM registrations
        WHERE event_id = ? AND status = 'confirmed'
        """,
        (event_id,),
    ).fetchone()
    return int(row["cnt"]) if row else 0


def init_db(seed: bool = True) -> None:
    """Create database schema and optionally seed initial venues and events."""
    with get_db_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS venues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                location TEXT NOT NULL,
                capacity INTEGER NOT NULL CHECK (capacity > 0),
                amenities TEXT NOT NULL DEFAULT '[]',
                hourly_rate REAL NOT NULL DEFAULT 0.0,
                is_active INTEGER NOT NULL DEFAULT 1
            );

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

            CREATE TABLE IF NOT EXISTS registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                participant_name TEXT NOT NULL,
                participant_email TEXT NOT NULL,
                ticket_type TEXT NOT NULL DEFAULT 'standard',
                status TEXT NOT NULL DEFAULT 'confirmed'
                    CHECK (status IN ('confirmed', 'cancelled')),
                registered_at TEXT NOT NULL,
                cancelled_at TEXT,
                FOREIGN KEY (event_id) REFERENCES events(id)
            );

            CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_registration
                ON registrations(event_id, lower(participant_email))
                WHERE status = 'confirmed';

            CREATE INDEX IF NOT EXISTS idx_events_venue_time
                ON events(venue_id, start_time, end_time);

            CREATE INDEX IF NOT EXISTS idx_events_status
                ON events(status);
            """
        )

        if seed:
            _seed_initial_data(conn)

    logger.info("Initialized SQLite database at %s", get_db_path())


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    """Insert default venues and sample events if the database is empty."""
    venue_count = conn.execute("SELECT COUNT(*) AS cnt FROM venues").fetchone()["cnt"]
    if venue_count > 0:
        return

    venues = [
        (
            "Grand Ballroom",
            "Building A, Level 1",
            300,
            json.dumps(["stage", "4k_projector", "sound_system", "catering_kitchen"]),
            450.0,
            1,
        ),
        (
            "Innovation Hub",
            "Building B, Level 3",
            80,
            json.dumps(["whiteboards", "dual_screens", "high_speed_wifi", "video_conferencing"]),
            180.0,
            1,
        ),
        (
            "Executive Boardroom",
            "Building A, Level 5",
            25,
            json.dumps(["conference_phone", "4k_display", "espresso_bar"]),
            120.0,
            1,
        ),
        (
            "Rooftop Pavilion",
            "Building C, Rooftop",
            150,
            json.dumps(["outdoor_lighting", "acoustic_pa", "lounge_seating"]),
            320.0,
            1,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO venues (name, location, capacity, amenities, hourly_rate, is_active)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        venues,
    )

    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    created_at = utc_now_iso()

    day_3_start = (now + timedelta(days=3)).replace(hour=9).strftime("%Y-%m-%dT%H:%M:%SZ")
    day_3_end = (now + timedelta(days=3)).replace(hour=17).strftime("%Y-%m-%dT%H:%M:%SZ")
    day_5_start = (now + timedelta(days=5)).replace(hour=13).strftime("%Y-%m-%dT%H:%M:%SZ")
    day_5_end = (now + timedelta(days=5)).replace(hour=16).strftime("%Y-%m-%dT%H:%M:%SZ")
    day_7_start = (now + timedelta(days=7)).replace(hour=18).strftime("%Y-%m-%dT%H:%M:%SZ")
    day_7_end = (now + timedelta(days=7)).replace(hour=21).strftime("%Y-%m-%dT%H:%M:%SZ")

    events = [
        (
            "Annual AI Builders Summit",
            "Full-day conference covering agentic workflows, RAG architectures, and production AI systems.",
            1,
            day_3_start,
            day_3_end,
            250,
            "scheduled",
            "conference",
            "AI Platform Team",
            created_at,
            created_at,
        ),
        (
            "LangGraph Hands-On Workshop",
            "Interactive engineering workshop on stateful multi-agent orchestration.",
            2,
            day_5_start,
            day_5_end,
            60,
            "scheduled",
            "workshop",
            "Developer Relations",
            created_at,
            created_at,
        ),
        (
            "Founders & Tech Networking Mixer",
            "Evening networking reception with lightning talks and refreshments.",
            4,
            day_7_start,
            day_7_end,
            120,
            "scheduled",
            "networking",
            "Community Ops",
            created_at,
            created_at,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO events (
            title, description, venue_id, start_time, end_time,
            capacity, status, category, organizer, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        events,
    )
    logger.info("Seeded default venues and sample events")
