"""Venue endpoints: create, list, view, update, and check availability.

Anyone can view venues and check availability, without logging in. Only an ADMIN
can create or update a venue, or see inactive ones.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Query, status

from api.deps import AdminUser, DbSession, OptionalUser
from models import Venue
from schemas.venue import VenueAvailabilityRead, VenueCreate, VenueRead, VenueUpdate
from services import venue_service
from services.venue_service import VenueAvailability

router = APIRouter(prefix="/api/venues", tags=["Venues"])

StartTime = Annotated[
    datetime, Query(description="Start of the window, ISO-8601, e.g. 2027-01-15T10:00:00Z.")
]
EndTime = Annotated[
    datetime, Query(description="End of the window, ISO-8601, e.g. 2027-01-15T14:00:00Z.")
]
MinCapacity = Annotated[int, Query(ge=1, description="Smallest capacity the venue must have.")]


@router.post(
    "",
    response_model=VenueRead,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "A venue with this name already exists."}},
)
def create_venue(data: VenueCreate, _admin: AdminUser, db: DbSession) -> Venue:
    """Create a venue. ADMIN only."""
    return venue_service.create_venue(db, data)


@router.get("", response_model=list[VenueRead])
def list_venues(
    user: OptionalUser,
    db: DbSession,
    include_inactive: Annotated[
        bool, Query(description="Also return inactive venues. Only honoured for admins.")
    ] = False,
) -> list[Venue]:
    """List venues ordered by name. Public."""
    is_admin = user is not None and user.is_admin
    return venue_service.list_venues(db, include_inactive=include_inactive and is_admin)


# Declared before "/{venue_id}" so that "availability" is not read as a venue id.
@router.get("/availability", response_model=list[VenueAvailabilityRead])
def list_venue_availability(
    db: DbSession,
    start_time: StartTime,
    end_time: EndTime,
    min_capacity: MinCapacity = 1,
) -> list[VenueAvailability]:
    """Check every active venue that is large enough for the requested time window. Public."""
    return venue_service.find_available_venues(db, start_time, end_time, min_capacity)


@router.get(
    "/{venue_id}",
    response_model=VenueRead,
    responses={404: {"description": "The venue does not exist."}},
)
def get_venue(venue_id: int, db: DbSession) -> Venue:
    """Return one venue. Public."""
    return venue_service.get_venue(db, venue_id)


@router.get(
    "/{venue_id}/availability",
    response_model=VenueAvailabilityRead,
    responses={404: {"description": "The venue does not exist."}},
)
def get_venue_availability(
    venue_id: int,
    db: DbSession,
    start_time: StartTime,
    end_time: EndTime,
    min_capacity: MinCapacity = 1,
) -> VenueAvailability:
    """Check whether one venue is free for the requested time window. Public."""
    return venue_service.check_venue_availability(
        db, venue_id, start_time, end_time, min_capacity
    )


@router.put(
    "/{venue_id}",
    response_model=VenueRead,
    responses={
        404: {"description": "The venue does not exist."},
        409: {"description": "The name is taken or the capacity is below an upcoming event."},
    },
)
def update_venue(venue_id: int, data: VenueUpdate, _admin: AdminUser, db: DbSession) -> Venue:
    """Update the fields that are sent. ADMIN only."""
    return venue_service.update_venue(db, venue_id, data)
