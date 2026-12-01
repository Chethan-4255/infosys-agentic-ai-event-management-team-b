"""Participant registration and cancellation tools.

Each tool is a thin wrapper: it finds the participant's user account by email, calls
the registration service (the same code the REST API uses), and returns
``{"success": ..., "data"/"error": ...}``.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from database.session import session_scope
from models import User
from observability.logger import get_logger, log_execution
from services import event_service, registration_service
from services.auth_service import get_user_by_email
from services.exceptions import NotFoundError, ServiceError
from tools.serializers import error_result, registration_to_dict

logger = get_logger("tools.registrations")

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


class RegisterParticipantInput(BaseModel):
    """Input schema for registering a participant for an event."""

    event_id: int = Field(..., ge=1, description="ID of the event to register for.")
    participant_name: str = Field(
        ...,
        min_length=1,
        max_length=150,
        description="Full name of the participant.",
    )
    participant_email: str = Field(
        ...,
        min_length=3,
        max_length=254,
        description="Participant email address.",
    )
    ticket_type: Literal["standard", "vip", "speaker", "student"] = Field(
        default="standard",
        description="Ticket tier for the participant.",
    )

    @field_validator("participant_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Invalid participant email address format.")
        return cleaned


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
        description="Event ID (used together with participant_email if registration_id is omitted).",
    )
    participant_email: str | None = Field(
        default=None,
        description="Participant email (used together with event_id if registration_id is omitted).",
    )

    @model_validator(mode="after")
    def validate_lookup_keys(self) -> "CancelRegistrationInput":
        if self.registration_id is None and (self.event_id is None or not self.participant_email):
            raise ValueError(
                "Provide either registration_id or both event_id and participant_email."
            )
        return self


def _find_participant(session: Session, email: str) -> User:
    """Return the user account for this email, since registrations belong to accounts."""
    user = get_user_by_email(session, email)
    if user is None:
        raise NotFoundError(
            f"No account found for {email.strip().lower()}. "
            "The participant must create an account before registering."
        )
    return user


@tool(args_schema=RegisterParticipantInput)
def register_participant(
    event_id: int,
    participant_name: str,
    participant_email: str,
    ticket_type: Literal["standard", "vip", "speaker", "student"] = "standard",
) -> dict[str, Any]:
    """Register a participant for a scheduled event if seats are available.

    The participant is identified by ``participant_email``, which must belong to an
    existing user account. ``participant_name`` is only used for logging.
    """
    normalized_email = participant_email.strip().lower()
    with log_execution(
        logger,
        "tool.register_participant",
        event_id=event_id,
        participant_email=normalized_email,
        ticket_type=ticket_type,
    ):
        try:
            with session_scope() as session:
                user = _find_participant(session, normalized_email)
                registration = registration_service.register_user_for_event(
                    session, user, event_id, ticket_type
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
    """Cancel an active participant registration by registration ID or (event ID + email)."""
    with log_execution(
        logger,
        "tool.cancel_registration",
        registration_id=registration_id,
        event_id=event_id,
        participant_email=participant_email,
    ):
        try:
            with session_scope() as session:
                if registration_id is not None:
                    registration = registration_service.cancel_registration_by_id(
                        session, registration_id
                    )
                else:
                    assert event_id is not None and participant_email is not None
                    user = _find_participant(session, participant_email)
                    registration = registration_service.cancel_registration(
                        session, user, event_id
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
