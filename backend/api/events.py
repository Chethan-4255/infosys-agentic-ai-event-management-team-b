"""Event endpoints: create, search, view, update, and cancel.

Anyone can search and view events, without logging in. Only an ADMIN can create,
update, or cancel one.
"""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Annotated

from fastapi import APIRouter, Query, status

from api.deps import AdminUser, DbSession
from models import Event
from schemas.event import (
    EventCancelled,
    EventCreate,
    EventList,
    EventRead,
    EventStatusName,
    EventUpdate,
)
from services import event_service
from services.event_service import CancelledEvent

router = APIRouter(prefix="/api/events", tags=["Events"])


@router.post(
    "",
    response_model=EventRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "The venue is inactive or too small for the event."},
        404: {"description": "The venue does not exist."},
        409: {"description": "The venue is already booked during the requested time."},
    },
)
def create_event(data: EventCreate, admin: AdminUser, db: DbSession) -> Event:
    """Create a scheduled event. ADMIN only."""
    return event_service.create_event(db, data, created_by=admin.id)


@router.get("", response_model=EventList)
def list_events(
    db: DbSession,
    query: Annotated[
        str | None, Query(max_length=200, description="Keyword in the title or description.")
    ] = None,
    category: Annotated[str | None, Query(max_length=50)] = None,
    event_status: Annotated[EventStatusName | None, Query(alias="status")] = None,
    venue_id: Annotated[int | None, Query(ge=1)] = None,
    location: Annotated[
        str | None,
        Query(max_length=200, description="City or venue name, matched in the venue."),
    ] = None,
    start_date: Annotated[
        date | None, Query(description="Only events on or after this date (YYYY-MM-DD).")
    ] = None,
    end_date: Annotated[
        date | None, Query(description="Only events on or before this date (YYYY-MM-DD).")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EventList:
    """Search events. Every filter is optional; results are ordered by start time. Public."""
    from_time = (
        datetime.combine(start_date, time.min, tzinfo=timezone.utc) if start_date else None
    )
    to_time = datetime.combine(end_date, time.max, tzinfo=timezone.utc) if end_date else None
    events = event_service.search_events(
        db,
        query=query,
        category=category,
        status=event_status,
        venue_id=venue_id,
        location=location,
        from_time=from_time,
        to_time=to_time,
        limit=limit,
    )
    return EventList(count=len(events), events=[EventRead.model_validate(e) for e in events])


@router.get(
    "/{event_id}",
    response_model=EventRead,
    responses={404: {"description": "The event does not exist."}},
)
def get_event(event_id: int, db: DbSession) -> Event:
    """Return one event with its venue and seat counts. Public."""
    return event_service.get_event(db, event_id)


@router.put(
    "/{event_id}",
    response_model=EventRead,
    responses={
        404: {"description": "The event or the new venue does not exist."},
        409: {"description": "The event is cancelled, or the change breaks a booking rule."},
    },
)
def update_event(event_id: int, data: EventUpdate, _admin: AdminUser, db: DbSession) -> Event:
    """Update the fields that are sent. ADMIN only."""
    return event_service.update_event(db, event_id, data)


@router.delete(
    "/{event_id}",
    response_model=EventCancelled,
    responses={
        404: {"description": "The event does not exist."},
        409: {"description": "The event is already cancelled."},
    },
)
def cancel_event(
    event_id: int,
    _admin: AdminUser,
    db: DbSession,
    reason: Annotated[str | None, Query(max_length=500, description="Why it is cancelled.")] = None,
) -> CancelledEvent:
    """Cancel an event and all of its registrations. The event is kept, not deleted. ADMIN only."""
    return event_service.cancel_event(db, event_id, reason)
