"""Event management tools for searching, creating, updating, cancelling, and inspecting events.

Each tool is a thin wrapper: it parses the LLM's inputs, calls the event service
(the same code the REST API uses), and returns ``{"success": ..., "data"/"error": ...}``.
"""

from __future__ import annotations

from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field, ValidationError

from agent.context import get_agent_user, require_agent_admin
from database.session import session_scope
from observability.logger import get_logger, log_execution
from schemas.event import EventCreate, EventUpdate
from services import event_service, registration_service
from services.exceptions import ServiceError
from tools.serializers import (
    error_result,
    event_to_dict,
    parse_filter_date,
    parse_iso_datetime,
    registration_to_dict,
    venue_to_dict,
)

logger = get_logger("tools.events")

# Errors a tool reports back to the agent instead of crashing on.
EXPECTED_ERRORS = (ServiceError, ValidationError, ValueError)


class SearchEventsInput(BaseModel):
    """Input schema for searching events."""

    query: str | None = Field(
        default=None,
        description="Optional keyword matched against event title or description.",
    )
    category: str | None = Field(
        default=None,
        description="Optional event category filter (e.g., hackathon, ai-ml, workshop, conference).",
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
    location: str | None = Field(
        default=None,
        description=(
            "Optional city or venue name, for example 'Bengaluru'. "
            "Matched against the venue's name and location, ignoring case."
        ),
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
    image_url: str | None = Field(
        default=None,
        description="Optional cover image: an http(s) address or a site path starting with '/'.",
    )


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
    image_url: str | None = Field(
        default=None,
        description="New cover image address. Send an empty string to remove the image.",
    )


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
    location: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """Search for events using optional keyword, category, status, venue, city, and date filters."""
    with log_execution(
        logger,
        "tool.search_events",
        query=query,
        category=category,
        status=status,
        location=location,
    ):
        try:
            with session_scope() as session:
                events = event_service.search_events(
                    session,
                    query=query,
                    category=category,
                    status=status,
                    venue_id=venue_id,
                    location=location,
                    from_time=parse_filter_date(start_date) if start_date else None,
                    to_time=parse_filter_date(end_date, is_end=True) if end_date else None,
                    limit=limit,
                )
                found = [event_to_dict(event) for event in events]
            return {"success": True, "data": {"count": len(found), "events": found}}
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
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
    image_url: str | None = None,
) -> dict[str, Any]:
    """Create a new event after validating venue availability, capacity, and time bounds.

    Only an admin can create events.
    """
    with log_execution(
        logger,
        "tool.create_event",
        title=title,
        venue_id=venue_id,
        start_time=start_time,
        end_time=end_time,
    ):
        try:
            admin = require_agent_admin()
            data = EventCreate(
                title=title,
                venue_id=venue_id,
                start_time=parse_iso_datetime(start_time),
                end_time=parse_iso_datetime(end_time),
                capacity=capacity,
                description=description,
                category=category,
                organizer=organizer,
                image_url=image_url,
            )
            with session_scope() as session:
                event = event_service.create_event(session, data, created_by=admin.id)
                created = event_to_dict(event)
            return {"success": True, "data": {"event": created}}
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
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
    image_url: str | None = None,
) -> dict[str, Any]:
    """Update an existing scheduled event while preserving venue and capacity constraints.

    Only an admin can update events.
    """
    with log_execution(logger, "tool.update_event", event_id=event_id):
        try:
            require_agent_admin()
            changes: dict[str, Any] = {
                "title": title,
                "description": description,
                "venue_id": venue_id,
                "start_time": parse_iso_datetime(start_time) if start_time else None,
                "end_time": parse_iso_datetime(end_time) if end_time else None,
                "capacity": capacity,
                "category": category,
                "organizer": organizer,
                # An empty string is kept: the schema reads it as "remove the image".
                "image_url": image_url,
            }
            data = EventUpdate(**{key: value for key, value in changes.items() if value is not None})
            with session_scope() as session:
                event = event_service.update_event(session, event_id, data)
                updated = event_to_dict(event)
            return {"success": True, "data": {"event": updated}}
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in update_event")
            return {"success": False, "error": f"Failed to update event: {exc}"}


@tool(args_schema=CancelEventInput)
def cancel_event(event_id: int, reason: str | None = None) -> dict[str, Any]:
    """Cancel an event and automatically cancel all active registrations for it.

    Only an admin can cancel events.
    """
    with log_execution(logger, "tool.cancel_event", event_id=event_id):
        try:
            require_agent_admin()
            with session_scope() as session:
                cancelled = event_service.cancel_event(session, event_id, reason)
            return {
                "success": True,
                "data": {
                    "event_id": cancelled.event_id,
                    "title": cancelled.title,
                    "status": cancelled.status,
                    "reason": cancelled.reason,
                    "cancelled_registrations_count": cancelled.cancelled_registrations_count,
                    "cancelled_at": cancelled.cancelled_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
                },
            }
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in cancel_event")
            return {"success": False, "error": f"Failed to cancel event: {exc}"}


@tool(args_schema=GetEventDetailsInput)
def get_event_details(event_id: int) -> dict[str, Any]:
    """Retrieve full metadata, venue information, and seat counts for an event.

    The participant list (names and emails) is included only when an admin asks.
    """
    with log_execution(logger, "tool.get_event_details", event_id=event_id):
        try:
            with session_scope() as session:
                event = event_service.get_event(session, event_id)
                details = event_to_dict(event)
                venue = venue_to_dict(event.venue)
                details["venue_capacity"] = venue["capacity"]
                details["venue_amenities"] = venue["amenities"]
                details["venue_hourly_rate"] = venue["hourly_rate"]
                data: dict[str, Any] = {"event": details}
                user = get_agent_user()
                if user is not None and user.is_admin:
                    data["participants"] = [
                        registration_to_dict(registration)
                        for registration in registration_service.list_event_registrations(
                            session, event_id
                        )
                    ]
            return {"success": True, "data": data}
        except EXPECTED_ERRORS as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in get_event_details")
            return {"success": False, "error": f"Failed to retrieve event details: {exc}"}
