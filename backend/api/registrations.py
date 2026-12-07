"""Registration endpoints: register for an event, cancel, and list registrations.

A logged-in user registers and cancels for themselves and sees their own list.
Only an ADMIN can see who is registered for an event.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from api.deps import AdminUser, CurrentUser, DbSession
from models import Registration
from schemas.registration import ParticipantRead, RegistrationCreate, RegistrationRead
from services import registration_service

router = APIRouter(tags=["Registrations"])


@router.post(
    "/api/events/{event_id}/register",
    response_model=RegistrationRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "The ticket type is not one of the event's, or none was chosen."},
        404: {"description": "The event does not exist."},
        409: {
            "description": (
                "The event is full, the ticket type is sold out, the event is not "
                "scheduled, or you are already registered."
            )
        },
    },
)
def register_for_event(
    event_id: int,
    user: CurrentUser,
    db: DbSession,
    data: RegistrationCreate | None = None,
) -> Registration:
    """Register the logged-in user for an event.

    The body is needed only when the event has more than one ticket type.
    """
    return registration_service.register_user_for_event(
        db,
        user,
        event_id,
        ticket_type=data.ticket_type if data else None,
        ticket_type_id=data.ticket_type_id if data else None,
    )


@router.delete(
    "/api/events/{event_id}/register",
    response_model=RegistrationRead,
    responses={404: {"description": "The event does not exist or you are not registered."}},
)
def cancel_my_registration(event_id: int, user: CurrentUser, db: DbSession) -> Registration:
    """Cancel the logged-in user's registration for an event."""
    return registration_service.cancel_registration(db, user, event_id)


@router.get(
    "/api/events/{event_id}/registrations",
    response_model=list[ParticipantRead],
    responses={404: {"description": "The event does not exist."}},
)
def list_event_registrations(
    event_id: int,
    _admin: AdminUser,
    db: DbSession,
    include_cancelled: Annotated[
        bool, Query(description="Also return cancelled registrations.")
    ] = False,
) -> list[Registration]:
    """List the participants of an event. ADMIN only."""
    return registration_service.list_event_registrations(db, event_id, include_cancelled)


@router.get("/api/registrations/me", response_model=list[RegistrationRead])
def list_my_registrations(user: CurrentUser, db: DbSession) -> list[Registration]:
    """List the logged-in user's registrations, newest first, including cancelled ones."""
    return registration_service.list_user_registrations(db, user.id)
