"""Participant registration tools: register, cancel, and list the user's registrations.

Each tool is a thin wrapper: it works out which user account the request is for,
calls the registration service (the same code the REST API uses), and returns
``{"success": ..., "data"/"error": ...}``.

Who a tool acts for:
- With no email, it acts for the logged-in user ("register me").
- With an email, only an admin may act for that other account.
"""

from __future__ import annotations

import re
from typing import Any

from langchain_core.tools import tool
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from agent.context import AgentUser, require_agent_user
from database.session import session_scope
from models import User
from observability.logger import get_logger, log_execution
from services import event_service, registration_service
from services.auth_service import get_user_by_email
from services.exceptions import NotFoundError, PermissionDeniedError, ServiceError
from tools.serializers import error_result, my_registration_to_dict, registration_to_dict

logger = get_logger("tools.registrations")

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def _clean_optional_email(value: str | None) -> str | None:
    """Lower-case an email if one was given, and reject it if it is not a valid address."""
    if value is None or not value.strip():
        return None
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid participant email address format.")
    return cleaned


class RegisterParticipantInput(BaseModel):
    """Input schema for registering a participant for an event."""

    event_id: int = Field(..., ge=1, description="ID of the event to register for.")
    participant_name: str | None = Field(
        default=None,
        max_length=150,
        description="Optional. Not needed: the name comes from the user account.",
    )
    participant_email: str | None = Field(
        default=None,
        max_length=254,
        description=(
            "Leave empty to register the logged-in user. "
            "Only an admin may give another account's email."
        ),
    )
    ticket_type: str | None = Field(
        default=None,
        max_length=60,
        description=(
            "Name of one of the event's ticket types, such as 'VIP'. Needed only when the "
            "event has more than one ticket type; leave empty otherwise."
        ),
    )

    @field_validator("participant_email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _clean_optional_email(value)


class CancelRegistrationInput(BaseModel):
    """Input schema for cancelling a participant registration."""

    registration_id: int | None = Field(
        default=None,
        ge=1,
        description="Registration ID to cancel.",
    )
    event_id: int | None = Field(
        default=None,
        ge=1,
        description="Event ID, used when registration_id is not known.",
    )
    participant_email: str | None = Field(
        default=None,
        description=(
            "Leave empty to cancel the logged-in user's registration. "
            "Only an admin may give another account's email."
        ),
    )

    @field_validator("participant_email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _clean_optional_email(value)

    @model_validator(mode="after")
    def validate_lookup_keys(self) -> "CancelRegistrationInput":
        if self.registration_id is None and self.event_id is None:
            raise ValueError("Provide either registration_id or event_id.")
        return self


def _resolve_participant(session: Session, actor: AgentUser, email: str | None) -> User:
    """Return the account a registration tool should act for.

    Raises:
        PermissionDeniedError: a regular user named somebody else's email.
        NotFoundError: there is no account for the email.
    """
    normalized = email.strip().lower() if email else None
    if normalized is None or normalized == actor.email.lower():
        user = session.get(User, actor.id)
        if user is None:
            raise NotFoundError("Your account could not be found.")
        return user

    if not actor.is_admin:
        raise PermissionDeniedError(
            "You can only register or cancel for yourself. An admin is needed to act for "
            "another participant."
        )
    user = get_user_by_email(session, normalized)
    if user is None:
        raise NotFoundError(
            f"No account found for {normalized}. "
            "The participant must create an account before registering."
        )
    return user


@tool(args_schema=RegisterParticipantInput)
def register_participant(
    event_id: int,
    participant_name: str | None = None,
    participant_email: str | None = None,
    ticket_type: str | None = None,
) -> dict[str, Any]:
    """Register a participant for a scheduled event if seats are available.

    With no ``participant_email`` the logged-in user is registered, so "register me"
    needs only the ``event_id``. An admin may pass another account's email instead.
    """
    with log_execution(
        logger,
        "tool.register_participant",
        event_id=event_id,
        participant_email=participant_email,
        ticket_type=ticket_type,
    ):
        try:
            actor = require_agent_user()
            with session_scope() as session:
                participant = _resolve_participant(session, actor, participant_email)
                registration = registration_service.register_user_for_event(
                    session, participant, event_id, ticket_type=ticket_type
                )
                event = event_service.get_event(session, event_id)
                data = {
                    "registration": registration_to_dict(registration),
                    "event_title": event.title,
                    "remaining_seats": event.available_seats,
                }
            return {"success": True, "data": data}
        except ServiceError as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in register_participant")
            return {"success": False, "error": f"Failed to register participant: {exc}"}


@tool(args_schema=CancelRegistrationInput)
def cancel_registration(
    registration_id: int | None = None,
    event_id: int | None = None,
    participant_email: str | None = None,
) -> dict[str, Any]:
    """Cancel an active registration by registration ID, or by event ID for the logged-in user.

    A regular user can cancel only their own registration. An admin may cancel any
    registration by ID, or another account's registration by event ID and email.
    """
    with log_execution(
        logger,
        "tool.cancel_registration",
        registration_id=registration_id,
        event_id=event_id,
        participant_email=participant_email,
    ):
        try:
            actor = require_agent_user()
            with session_scope() as session:
                if registration_id is not None:
                    registration = registration_service.cancel_registration_by_id(
                        session,
                        registration_id,
                        owner_id=None if actor.is_admin else actor.id,
                    )
                else:
                    assert event_id is not None
                    participant = _resolve_participant(session, actor, participant_email)
                    registration = registration_service.cancel_registration(
                        session, participant, event_id
                    )
                event = registration.event
                data = {
                    "registration_id": registration.id,
                    "event_id": registration.event_id,
                    "event_title": event.title,
                    "participant_email": registration.participant_email,
                    "status": registration.status,
                    "cancelled_at": registration_to_dict(registration)["cancelled_at"],
                    "remaining_seats": event.available_seats,
                }
            return {"success": True, "data": data}
        except ServiceError as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in cancel_registration")
            return {"success": False, "error": f"Failed to cancel registration: {exc}"}


@tool
def list_my_registrations() -> dict[str, Any]:
    """List the logged-in user's registrations, newest first, including cancelled ones.

    Each one has the event title, start and end time, venue name, and status.
    """
    with log_execution(logger, "tool.list_my_registrations"):
        try:
            actor = require_agent_user()
            with session_scope() as session:
                found = [
                    my_registration_to_dict(registration)
                    for registration in registration_service.list_user_registrations(
                        session, actor.id
                    )
                ]
            return {"success": True, "data": {"count": len(found), "registrations": found}}
        except ServiceError as exc:
            return error_result(exc)
        except Exception as exc:
            logger.exception("Unexpected error in list_my_registrations")
            return {"success": False, "error": f"Failed to list registrations: {exc}"}
