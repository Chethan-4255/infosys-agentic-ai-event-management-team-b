"""Participant registration and cancellation tools."""

from __future__ import annotations

import re
from typing import Any, Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field, field_validator, model_validator

from database.db import get_confirmed_registration_count, get_db_connection, utc_now_iso
from observability.logger import get_logger, log_execution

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


@tool(args_schema=RegisterParticipantInput)
def register_participant(
    event_id: int,
    participant_name: str,
    participant_email: str,
    ticket_type: Literal["standard", "vip", "speaker", "student"] = "standard",
) -> dict[str, Any]:
    """Register a participant for a scheduled event if seats are available."""
    normalized_email = participant_email.strip().lower()
    with log_execution(
        logger,
        "tool.register_participant",
        event_id=event_id,
        participant_email=normalized_email,
        ticket_type=ticket_type,
    ):
        try:
            with get_db_connection(immediate=True) as conn:
                event_row = conn.execute(
                    "SELECT * FROM events WHERE id = ?", (event_id,)
                ).fetchone()
                if not event_row:
                    return {"success": False, "error": f"Event {event_id} not found."}

                event = dict(event_row)
                if event["status"] != "scheduled":
                    return {
                        "success": False,
                        "error": (
                            f"Cannot register for event {event_id} because its status is "
                            f"'{event['status']}'."
                        ),
                    }

                existing = conn.execute(
                    """
                    SELECT id FROM registrations
                    WHERE event_id = ? AND lower(participant_email) = ? AND status = 'confirmed'
                    """,
                    (event_id, normalized_email),
                ).fetchone()
                if existing:
                    return {
                        "success": False,
                        "error": (
                            f"{normalized_email} is already registered for event {event_id} "
                            f"(registration_id={existing['id']})."
                        ),
                    }

                confirmed_count = get_confirmed_registration_count(conn, event_id)
                if confirmed_count >= int(event["capacity"]):
                    return {
                        "success": False,
                        "error": (
                            f"Event '{event['title']}' is at full capacity "
                            f"({event['capacity']}/{event['capacity']})."
                        ),
                    }

                now = utc_now_iso()
                cursor = conn.execute(
                    """
                    INSERT INTO registrations (
                        event_id, participant_name, participant_email,
                        ticket_type, status, registered_at
                    )
                    VALUES (?, ?, ?, ?, 'confirmed', ?)
                    """,
                    (
                        event_id,
                        participant_name.strip(),
                        normalized_email,
                        ticket_type,
                        now,
                    ),
                )
                reg_id = cursor.lastrowid
                reg_row = dict(
                    conn.execute(
                        "SELECT * FROM registrations WHERE id = ?", (reg_id,)
                    ).fetchone()
                )
                remaining_seats = max(0, int(event["capacity"]) - (confirmed_count + 1))

            return {
                "success": True,
                "data": {
                    "registration": reg_row,
                    "event_title": event["title"],
                    "remaining_seats": remaining_seats,
                },
            }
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
            with get_db_connection(immediate=True) as conn:
                if registration_id is not None:
                    row = conn.execute(
                        "SELECT * FROM registrations WHERE id = ?", (registration_id,)
                    ).fetchone()
                else:
                    assert event_id is not None and participant_email is not None
                    row = conn.execute(
                        """
                        SELECT * FROM registrations
                        WHERE event_id = ? AND lower(participant_email) = ?
                        ORDER BY id DESC LIMIT 1
                        """,
                        (event_id, participant_email.strip().lower()),
                    ).fetchone()

                if not row:
                    return {"success": False, "error": "Matching registration not found."}

                reg = dict(row)
                if reg["status"] == "cancelled":
                    return {
                        "success": False,
                        "error": f"Registration {reg['id']} is already cancelled.",
                    }

                now = utc_now_iso()
                conn.execute(
                    """
                    UPDATE registrations
                    SET status = 'cancelled', cancelled_at = ?
                    WHERE id = ?
                    """,
                    (now, reg["id"]),
                )

                event_row = conn.execute(
                    "SELECT id, title, capacity FROM events WHERE id = ?",
                    (reg["event_id"],),
                ).fetchone()
                confirmed_count = get_confirmed_registration_count(conn, int(reg["event_id"]))
                remaining_seats = (
                    max(0, int(event_row["capacity"]) - confirmed_count) if event_row else None
                )

            return {
                "success": True,
                "data": {
                    "registration_id": reg["id"],
                    "event_id": reg["event_id"],
                    "event_title": event_row["title"] if event_row else None,
                    "participant_email": reg["participant_email"],
                    "status": "cancelled",
                    "cancelled_at": now,
                    "remaining_seats": remaining_seats,
                },
            }
        except Exception as exc:
            logger.exception("Unexpected error in cancel_registration")
            return {"success": False, "error": f"Failed to cancel registration: {exc}"}
