"""Event management tools for searching, creating, updating, cancelling, and inspecting events."""

from __future__ import annotations

import json
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from database.db import (
    find_venue_conflicts,
    get_confirmed_registration_count,
    get_db_connection,
    normalize_iso_datetime,
    row_to_dict,
    utc_now_iso,
)
from observability.logger import get_logger, log_execution

logger = get_logger("tools.events")


def _parse_time_window(start_time: str, end_time: str) -> tuple[str, str]:
    """Normalize ISO-8601 timestamps and verify end_time is strictly after start_time."""
    norm_start = normalize_iso_datetime(start_time)
    norm_end = normalize_iso_datetime(end_time)
    if norm_end <= norm_start:
        raise ValueError("end_time must be strictly after start_time.")
    return norm_start, norm_end


def _parse_filter_date(value: str, is_end: bool = False) -> str:
    """Normalize a date or datetime filter string into a UTC ISO-8601 boundary."""
    stripped = value.strip()
    if len(stripped) == 10 and stripped[4] == "-" and stripped[7] == "-":
        suffix = "T23:59:59Z" if is_end else "T00:00:00Z"
        return normalize_iso_datetime(f"{stripped}{suffix}")
    return normalize_iso_datetime(stripped)


class SearchEventsInput(BaseModel):
    """Input schema for searching events."""

    query: str | None = Field(
        default=None,
        description="Optional keyword matched against event title or description.",
    )
    category: str | None = Field(
        default=None,
        description="Optional event category filter (e.g., conference, workshop, networking).",
    )
    status: Literal["scheduled", "cancelled", "completed"] | None = Field(
        default=None,
        description="Optional event status filter.",
    )
    venue_id: int | None = Field(
        default=None,
        ge=1,
        description="Optional venue ID filter.",
    )
    start_date: str | None = Field(
        default=None,
        description="Optional lower bound date/datetime (ISO-8601, e.g., 2026-12-01).",
    )
    end_date: str | None = Field(
        default=None,
        description="Optional upper bound date/datetime (ISO-8601, e.g., 2026-12-31).",
    )
    limit: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of matching events to return.",
    )


class CreateEventInput(BaseModel):
    """Input schema for creating a new event."""

    title: str = Field(..., min_length=1, max_length=200, description="Event title.")
    venue_id: int = Field(..., ge=1, description="ID of the venue hosting the event.")
    start_time: str = Field(
        ...,
        description="Event start time in ISO-8601 format (e.g., 2026-12-10T09:00:00Z).",
    )
    end_time: str = Field(
        ...,
        description="Event end time in ISO-8601 format (e.g., 2026-12-10T17:00:00Z).",
    )
    capacity: int = Field(..., ge=1, description="Maximum participant capacity for the event.")
    description: str = Field(default="", description="Detailed event description.")
    category: str = Field(default="general", description="Event category.")
    organizer: str = Field(default="Event Team", description="Event organizer name or team.")


class UpdateEventInput(BaseModel):
    """Input schema for updating an existing event."""

    event_id: int = Field(..., ge=1, description="ID of the event to update.")
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None)
    venue_id: int | None = Field(default=None, ge=1)
    start_time: str | None = Field(default=None, description="Updated ISO-8601 start time.")
    end_time: str | None = Field(default=None, description="Updated ISO-8601 end time.")
    capacity: int | None = Field(default=None, ge=1)
    category: str | None = Field(default=None)
    organizer: str | None = Field(default=None)


class CancelEventInput(BaseModel):
    """Input schema for cancelling an event."""

    event_id: int = Field(..., ge=1, description="ID of the event to cancel.")
    reason: str | None = Field(default=None, description="Optional cancellation reason.")


class GetEventDetailsInput(BaseModel):
    """Input schema for retrieving full details for an event."""

    event_id: int = Field(..., ge=1, description="ID of the event to retrieve.")


@tool(args_schema=SearchEventsInput)
def search_events(
    query: str | None = None,
    category: str | None = None,
    status: Literal["scheduled", "cancelled", "completed"] | None = None,
    venue_id: int | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Search for events using optional keyword, category, status, venue, and date filters."""
    with log_execution(logger, "tool.search_events", query=query, category=category, status=status):
        try:
            sql = """
                SELECT
                    e.*,
                    v.name AS venue_name,
                    v.location AS venue_location,
                    COALESCE(r.confirmed_count, 0) AS confirmed_registrations
                FROM events e
                JOIN venues v ON v.id = e.venue_id
                LEFT JOIN (
                    SELECT event_id, COUNT(*) AS confirmed_count
                    FROM registrations
                    WHERE status = 'confirmed'
                    GROUP BY event_id
                ) r ON r.event_id = e.id
                WHERE 1=1
            """
            params: list[Any] = []

            if query:
                pattern = f"%{query.strip().lower()}%"
                sql += " AND (LOWER(e.title) LIKE ? OR LOWER(e.description) LIKE ?)"
                params.extend([pattern, pattern])
            if category:
                sql += " AND LOWER(e.category) = ?"
                params.append(category.strip().lower())
            if status:
                sql += " AND e.status = ?"
                params.append(status)
            if venue_id is not None:
                sql += " AND e.venue_id = ?"
                params.append(venue_id)
            if start_date:
                sql += " AND e.end_time >= ?"
                params.append(_parse_filter_date(start_date, is_end=False))
            if end_date:
                sql += " AND e.start_time <= ?"
                params.append(_parse_filter_date(end_date, is_end=True))

            sql += " ORDER BY e.start_time ASC LIMIT ?"
            params.append(limit)

            with get_db_connection() as conn:
                rows = conn.execute(sql, params).fetchall()

            events = []
            for row in rows:
                item = dict(row)
                item["available_seats"] = max(
                    0, int(item["capacity"]) - int(item["confirmed_registrations"])
                )
                events.append(item)

            return {"success": True, "data": {"count": len(events), "events": events}}
        except ValueError as exc:
            return {"success": False, "error": f"Invalid filter format: {exc}"}
        except Exception as exc:
            logger.exception("Unexpected error in search_events")
            return {"success": False, "error": f"Database error searching events: {exc}"}


@tool(args_schema=CreateEventInput)
def create_event(
    title: str,
    venue_id: int,
    start_time: str,
    end_time: str,
    capacity: int,
    description: str = "",
    category: str = "general",
    organizer: str = "Event Team",
) -> dict[str, Any]:
    """Create a new event after validating venue availability, capacity, and time bounds."""
    with log_execution(
        logger,
        "tool.create_event",
        title=title,
        venue_id=venue_id,
        start_time=start_time,
        end_time=end_time,
    ):
        try:
            norm_start, norm_end = _parse_time_window(start_time, end_time)
        except ValueError as exc:
            return {"success": False, "error": str(exc)}

        try:
            with get_db_connection(immediate=True) as conn:
                venue_row = conn.execute(
                    "SELECT * FROM venues WHERE id = ?", (venue_id,)
                ).fetchone()
                venue = row_to_dict(venue_row)
                if not venue:
                    return {"success": False, "error": f"Venue {venue_id} does not exist."}
                if not venue["is_active"]:
                    return {"success": False, "error": f"Venue '{venue['name']}' is inactive."}
                if capacity > int(venue["capacity"]):
                    return {
                        "success": False,
                        "error": (
                            f"Requested capacity ({capacity}) exceeds venue "
                            f"'{venue['name']}' capacity ({venue['capacity']})."
                        ),
                    }

                conflicts = find_venue_conflicts(conn, venue_id, norm_start, norm_end)
                if conflicts:
                    return {
                        "success": False,
                        "error": (
                            f"Venue '{venue['name']}' is already booked during the requested window."
                        ),
                        "data": {"conflicts": conflicts},
                    }

                now = utc_now_iso()
                cursor = conn.execute(
                    """
                    INSERT INTO events (
                        title, description, venue_id, start_time, end_time,
                        capacity, status, category, organizer, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 'scheduled', ?, ?, ?, ?)
                    """,
                    (
                        title.strip(),
                        description.strip(),
                        venue_id,
                        norm_start,
                        norm_end,
                        capacity,
                        category.strip().lower(),
                        organizer.strip(),
                        now,
                        now,
                    ),
                )
                event_id = cursor.lastrowid
                created = dict(
                    conn.execute(
                        """
                        SELECT e.*, v.name AS venue_name, v.location AS venue_location
                        FROM events e
                        JOIN venues v ON v.id = e.venue_id
                        WHERE e.id = ?
                        """,
                        (event_id,),
                    ).fetchone()
                )
                created["confirmed_registrations"] = 0
                created["available_seats"] = capacity

            return {"success": True, "data": {"event": created}}
        except Exception as exc:
            logger.exception("Unexpected error in create_event")
            return {"success": False, "error": f"Failed to create event: {exc}"}


@tool(args_schema=UpdateEventInput)
def update_event(
    event_id: int,
    title: str | None = None,
    description: str | None = None,
    venue_id: int | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    capacity: int | None = None,
    category: str | None = None,
    organizer: str | None = None,
) -> dict[str, Any]:
    """Update an existing scheduled event while preserving venue and capacity constraints."""
    with log_execution(logger, "tool.update_event", event_id=event_id):
        try:
            with get_db_connection(immediate=True) as conn:
                existing_row = conn.execute(
                    "SELECT * FROM events WHERE id = ?", (event_id,)
                ).fetchone()
                if not existing_row:
                    return {"success": False, "error": f"Event {event_id} not found."}

                existing = dict(existing_row)
                if existing["status"] == "cancelled":
                    return {
                        "success": False,
                        "error": f"Event {event_id} is cancelled and cannot be updated.",
                    }

                new_venue_id = venue_id if venue_id is not None else int(existing["venue_id"])
                new_start = start_time if start_time is not None else existing["start_time"]
                new_end = end_time if end_time is not None else existing["end_time"]
                new_capacity = capacity if capacity is not None else int(existing["capacity"])

                try:
                    norm_start, norm_end = _parse_time_window(new_start, new_end)
                except ValueError as exc:
                    return {"success": False, "error": str(exc)}

                venue = row_to_dict(
                    conn.execute("SELECT * FROM venues WHERE id = ?", (new_venue_id,)).fetchone()
                )
                if not venue:
                    return {"success": False, "error": f"Venue {new_venue_id} does not exist."}
                if not venue["is_active"]:
                    return {"success": False, "error": f"Venue '{venue['name']}' is inactive."}
                if new_capacity > int(venue["capacity"]):
                    return {
                        "success": False,
                        "error": (
                            f"Updated capacity ({new_capacity}) exceeds venue "
                            f"'{venue['name']}' capacity ({venue['capacity']})."
                        ),
                    }

                confirmed_count = get_confirmed_registration_count(conn, event_id)
                if new_capacity < confirmed_count:
                    return {
                        "success": False,
                        "error": (
                            f"Cannot reduce capacity to {new_capacity}; "
                            f"{confirmed_count} participants are already registered."
                        ),
                    }

                conflicts = find_venue_conflicts(
                    conn,
                    new_venue_id,
                    norm_start,
                    norm_end,
                    exclude_event_id=event_id,
                )
                if conflicts:
                    return {
                        "success": False,
                        "error": (
                            f"Venue '{venue['name']}' has conflicting bookings for the new time."
                        ),
                        "data": {"conflicts": conflicts},
                    }

                now = utc_now_iso()
                conn.execute(
                    """
                    UPDATE events
                    SET title = ?, description = ?, venue_id = ?, start_time = ?,
                        end_time = ?, capacity = ?, category = ?, organizer = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        title.strip() if title is not None else existing["title"],
                        description.strip() if description is not None else existing["description"],
                        new_venue_id,
                        norm_start,
                        norm_end,
                        new_capacity,
                        category.strip().lower() if category is not None else existing["category"],
                        organizer.strip() if organizer is not None else existing["organizer"],
                        now,
                        event_id,
                    ),
                )

                updated = dict(
                    conn.execute(
                        """
                        SELECT e.*, v.name AS venue_name, v.location AS venue_location
                        FROM events e
                        JOIN venues v ON v.id = e.venue_id
                        WHERE e.id = ?
                        """,
                        (event_id,),
                    ).fetchone()
                )
                updated["confirmed_registrations"] = confirmed_count
                updated["available_seats"] = max(0, new_capacity - confirmed_count)

            return {"success": True, "data": {"event": updated}}
        except Exception as exc:
            logger.exception("Unexpected error in update_event")
            return {"success": False, "error": f"Failed to update event: {exc}"}


@tool(args_schema=CancelEventInput)
def cancel_event(event_id: int, reason: str | None = None) -> dict[str, Any]:
    """Cancel an event and automatically cancel all active registrations for it."""
    with log_execution(logger, "tool.cancel_event", event_id=event_id):
        try:
            with get_db_connection(immediate=True) as conn:
                event_row = conn.execute(
                    "SELECT * FROM events WHERE id = ?", (event_id,)
                ).fetchone()
                if not event_row:
                    return {"success": False, "error": f"Event {event_id} not found."}

                event = dict(event_row)
                if event["status"] == "cancelled":
                    return {
                        "success": False,
                        "error": f"Event {event_id} ('{event['title']}') is already cancelled.",
                    }

                now = utc_now_iso()
                conn.execute(
                    "UPDATE events SET status = 'cancelled', updated_at = ? WHERE id = ?",
                    (now, event_id),
                )
                reg_cursor = conn.execute(
                    """
                    UPDATE registrations
                    SET status = 'cancelled', cancelled_at = ?
                    WHERE event_id = ? AND status = 'confirmed'
                    """,
                    (now, event_id),
                )
                cancelled_regs = reg_cursor.rowcount

            return {
                "success": True,
                "data": {
                    "event_id": event_id,
                    "title": event["title"],
                    "status": "cancelled",
                    "reason": reason or "Cancelled by organizer",
                    "cancelled_registrations_count": cancelled_regs,
                    "cancelled_at": now,
                },
            }
        except Exception as exc:
            logger.exception("Unexpected error in cancel_event")
            return {"success": False, "error": f"Failed to cancel event: {exc}"}


@tool(args_schema=GetEventDetailsInput)
def get_event_details(event_id: int) -> dict[str, Any]:
    """Retrieve full metadata, venue information, capacity counts, and participant list for an event."""
    with log_execution(logger, "tool.get_event_details", event_id=event_id):
        try:
            with get_db_connection() as conn:
                row = conn.execute(
                    """
                    SELECT
                        e.*,
                        v.name AS venue_name,
                        v.location AS venue_location,
                        v.capacity AS venue_capacity,
                        v.amenities AS venue_amenities,
                        v.hourly_rate AS venue_hourly_rate
                    FROM events e
                    JOIN venues v ON v.id = e.venue_id
                    WHERE e.id = ?
                    """,
                    (event_id,),
                ).fetchone()
                if not row:
                    return {"success": False, "error": f"Event {event_id} not found."}

                event = dict(row)
                if isinstance(event.get("venue_amenities"), str):
                    try:
                        event["venue_amenities"] = json.loads(event["venue_amenities"])
                    except json.JSONDecodeError:
                        pass

                registrations = [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT id, participant_name, participant_email, ticket_type, status, registered_at
                        FROM registrations
                        WHERE event_id = ? AND status = 'confirmed'
                        ORDER BY registered_at ASC
                        """,
                        (event_id,),
                    ).fetchall()
                ]

                confirmed_count = len(registrations)
                event["confirmed_registrations"] = confirmed_count
                event["available_seats"] = max(0, int(event["capacity"]) - confirmed_count)

            return {
                "success": True,
                "data": {
                    "event": event,
                    "participants": registrations,
                },
            }
        except Exception as exc:
            logger.exception("Unexpected error in get_event_details")
            return {"success": False, "error": f"Failed to retrieve event details: {exc}"}
