"""Venue availability checking tools.

The tool is a thin wrapper: it parses the LLM's inputs, calls the venue service
(the same code the REST API uses), and returns ``{"success": ..., "data"/"error": ...}``.
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from database.session import session_scope
from observability.logger import get_logger, log_execution
from services import venue_service
from services.exceptions import ServiceError
from tools.serializers import booking_to_dict, error_result, parse_iso_datetime, venue_to_dict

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
            start, end = venue_service.validate_time_window(
                parse_iso_datetime(start_time), parse_iso_datetime(end_time)
            )
            requested_window = {
                "start_time": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "end_time": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            with session_scope() as session:
                if venue_id is not None:
                    result = venue_service.check_venue_availability(
                        session, venue_id, start, end, min_capacity
                    )
                    data: dict[str, Any] = {
                        "available": result.available,
                        "requested_window": requested_window,
                        "venue": venue_to_dict(result.venue),
                        "conflicts": [booking_to_dict(event) for event in result.conflicts],
                    }
                    if result.reason:
                        data["reason"] = result.reason
                    return {"success": True, "data": data}

                available_venues: list[dict[str, Any]] = []
                unavailable_venues: list[dict[str, Any]] = []
                for result in venue_service.find_available_venues(
                    session, start, end, min_capacity
                ):
                    venue = venue_to_dict(result.venue)
                    if result.available:
                        available_venues.append(venue)
                    else:
                        conflicts = [booking_to_dict(event) for event in result.conflicts]
                        unavailable_venues.append({**venue, "conflicts": conflicts})
            return {
                "success": True,
                "data": {
                    "requested_window": requested_window,
                    "min_capacity": min_capacity,
                    "available_venues": available_venues,
                    "unavailable_venues": unavailable_venues,
                },
            }
        except (ServiceError, ValueError) as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in check_venue_availability")
            return {"success": False, "error": f"Failed to check venue availability: {exc}"}
