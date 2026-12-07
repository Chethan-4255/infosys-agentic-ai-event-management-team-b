"""Venue tools: list, create, and update venues, and check their availability.

Each tool is a thin wrapper: it parses the LLM's inputs, calls the venue service
(the same code the REST API uses), and returns ``{"success": ..., "data"/"error": ...}``.
"""

from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field, ValidationError

from agent.context import require_agent_admin
from database.session import session_scope
from observability.logger import get_logger, log_execution
from schemas.venue import VenueCreate, VenueUpdate
from services import venue_service
from services.exceptions import ServiceError
from tools.serializers import booking_to_dict, error_result, parse_iso_datetime, venue_to_dict

logger = get_logger("tools.venues")

# Errors a tool reports back to the agent instead of crashing on.
EXPECTED_ERRORS = (ServiceError, ValidationError, ValueError)


class ListVenuesInput(BaseModel):
    """Input schema for listing venues."""

    city: str | None = Field(
        default=None,
        description=(
            "Optional city or venue name, for example 'Bengaluru'. "
            "Matched against the venue's name and location, ignoring case."
        ),
    )
    min_capacity: int | None = Field(
        default=None,
        ge=1,
        description="Optional smallest capacity the venue must have.",
    )


class CreateVenueInput(BaseModel):
    """Input schema for creating a venue."""

    name: str = Field(..., min_length=1, max_length=150, description="Unique venue name.")
    location: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Address ending with the city and state, e.g. 'Hosur Rd, Bengaluru, Karnataka'.",
    )
    capacity: int = Field(..., ge=1, description="Maximum number of people the venue holds.")
    amenities: list[str] = Field(
        default_factory=list,
        description="Facilities such as 'Wi-Fi', 'Projector', or 'Parking'.",
    )
    hourly_rate: float | None = Field(
        default=None,
        ge=0,
        description="Optional booking rate per hour. Leave empty when it is not known.",
    )


class UpdateVenueInput(BaseModel):
    """Input schema for updating an existing venue."""

    venue_id: int = Field(..., ge=1, description="ID of the venue to update.")
    name: str | None = Field(default=None, min_length=1, max_length=150)
    location: str | None = Field(default=None, min_length=1, max_length=255)
    capacity: int | None = Field(default=None, ge=1)
    amenities: list[str] | None = Field(
        default=None, description="The full new list of amenities; it replaces the old one."
    )
    is_active: bool | None = Field(
        default=None, description="False stops the venue from hosting new events."
    )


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


@tool(args_schema=ListVenuesInput)
def list_venues(city: str | None = None, min_capacity: int | None = None) -> dict[str, Any]:
    """List the active venues, optionally only those in a city or of at least a given capacity.

    Use this to find a venue's ID from its name or city.
    """
    with log_execution(logger, "tool.list_venues", city=city, min_capacity=min_capacity):
        try:
            with session_scope() as session:
                venues = venue_service.list_venues(
                    session, location=city, min_capacity=min_capacity
                )
                found = [venue_to_dict(venue) for venue in venues]
            return {"success": True, "data": {"count": len(found), "venues": found}}
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in list_venues")
            return {"success": False, "error": f"Failed to list venues: {exc}"}


@tool(args_schema=CreateVenueInput)
def create_venue(
    name: str,
    location: str,
    capacity: int,
    amenities: list[str] | None = None,
    hourly_rate: float | None = None,
) -> dict[str, Any]:
    """Create a new venue that events can be booked at.

    Only an admin can create venues.
    """
    with log_execution(logger, "tool.create_venue", name=name, capacity=capacity):
        try:
            require_agent_admin()
            data = VenueCreate(
                name=name,
                location=location,
                capacity=capacity,
                amenities=amenities or [],
                hourly_rate=hourly_rate or 0.0,
            )
            with session_scope() as session:
                created = venue_to_dict(venue_service.create_venue(session, data))
            return {"success": True, "data": {"venue": created}}
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in create_venue")
            return {"success": False, "error": f"Failed to create venue: {exc}"}


@tool(args_schema=UpdateVenueInput)
def update_venue(
    venue_id: int,
    name: str | None = None,
    location: str | None = None,
    capacity: int | None = None,
    amenities: list[str] | None = None,
    is_active: bool | None = None,
) -> dict[str, Any]:
    """Update the given fields of a venue, or switch it on or off with ``is_active``.

    Only an admin can update venues.
    """
    with log_execution(logger, "tool.update_venue", venue_id=venue_id):
        try:
            require_agent_admin()
            changes: dict[str, Any] = {
                "name": name,
                "location": location,
                "capacity": capacity,
                "amenities": amenities,
                "is_active": is_active,
            }
            data = VenueUpdate(**{key: value for key, value in changes.items() if value is not None})
            with session_scope() as session:
                updated = venue_to_dict(venue_service.update_venue(session, venue_id, data))
            return {"success": True, "data": {"venue": updated}}
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in update_venue")
            return {"success": False, "error": f"Failed to update venue: {exc}"}
