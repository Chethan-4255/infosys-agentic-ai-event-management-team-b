"""Venue availability checking tools."""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from database.db import (
    find_venue_conflicts,
    get_db_connection,
    normalize_iso_datetime,
    row_to_dict,
)
from observability.logger import get_logger, log_execution

logger = get_logger("tools.venues")


class CheckVenueAvailabilityInput(BaseModel):
    """Input schema for checking venue availability in a time window."""

    start_time: str = Field(
        ...,
        description="Desired start time in ISO-8601 format (e.g., 2026-12-10T09:00:00Z).",
    )
    end_time: str = Field(
        ...,
        description="Desired end time in ISO-8601 format (e.g., 2026-12-10T17:00:00Z).",
    )
    min_capacity: int = Field(
        default=1,
        ge=1,
        description="Minimum required venue capacity.",
    )
    venue_id: int | None = Field(
        default=None,
        ge=1,
        description="Optional specific venue ID to check; if omitted, all matching venues are checked.",
    )


@tool(args_schema=CheckVenueAvailabilityInput)
def check_venue_availability(
    start_time: str,
    end_time: str,
    min_capacity: int = 1,
    venue_id: int | None = None,
) -> dict[str, Any]:
    """Check whether a specific venue or any active venues are available for a time window."""
    with log_execution(
        logger,
        "tool.check_venue_availability",
        start_time=start_time,
        end_time=end_time,
        min_capacity=min_capacity,
        venue_id=venue_id,
    ):
        try:
            norm_start = normalize_iso_datetime(start_time)
            norm_end = normalize_iso_datetime(end_time)
            if norm_end <= norm_start:
                return {"success": False, "error": "end_time must be strictly after start_time."}
        except ValueError as exc:
            return {"success": False, "error": f"Invalid datetime format: {exc}"}

        try:
            with get_db_connection() as conn:
                if venue_id is not None:
                    venue = row_to_dict(
                        conn.execute("SELECT * FROM venues WHERE id = ?", (venue_id,)).fetchone()
                    )
                    if not venue:
                        return {"success": False, "error": f"Venue {venue_id} does not exist."}
                    if not venue["is_active"]:
                        return {
                            "success": True,
                            "data": {
                                "available": False,
                                "reason": f"Venue '{venue['name']}' is currently inactive.",
                                "venue": venue,
                                "conflicts": [],
                            },
                        }
                    if int(venue["capacity"]) < min_capacity:
                        return {
                            "success": True,
                            "data": {
                                "available": False,
                                "reason": (
                                    f"Venue capacity ({venue['capacity']}) is below "
                                    f"required capacity ({min_capacity})."
                                ),
                                "venue": venue,
                                "conflicts": [],
                            },
                        }

                    conflicts = find_venue_conflicts(conn, venue_id, norm_start, norm_end)
                    return {
                        "success": True,
                        "data": {
                            "available": len(conflicts) == 0,
                            "requested_window": {"start_time": norm_start, "end_time": norm_end},
                            "venue": venue,
                            "conflicts": conflicts,
                        },
                    }

                rows = conn.execute(
                    """
                    SELECT * FROM venues
                    WHERE is_active = 1 AND capacity >= ?
                    ORDER BY capacity ASC
                    """,
                    (min_capacity,),
                ).fetchall()

                available_venues: list[dict[str, Any]] = []
                unavailable_venues: list[dict[str, Any]] = []

                for row in rows:
                    venue = row_to_dict(row)
                    assert venue is not None
                    conflicts = find_venue_conflicts(conn, int(venue["id"]), norm_start, norm_end)
                    if conflicts:
                        unavailable_venues.append({**venue, "conflicts": conflicts})
                    else:
                        available_venues.append(venue)

            return {
                "success": True,
                "data": {
                    "requested_window": {"start_time": norm_start, "end_time": norm_end},
                    "min_capacity": min_capacity,
                    "available_venues": available_venues,
                    "unavailable_venues": unavailable_venues,
                },
            }
        except Exception as exc:
            logger.exception("Unexpected error in check_venue_availability")
            return {"success": False, "error": f"Failed to check venue availability: {exc}"}
