"""Errors raised by the service layer.

Services raise these instead of HTTP errors so the same logic works for both callers:
the REST API turns them into status codes, and the agent tools turn them into a
``{"success": False, "error": "..."}`` result.

    NotFoundError      -> 404  the row does not exist
    ConflictError      -> 409  the request clashes with existing data (double booking, duplicate)
    InvalidInputError  -> 400  the values are well-formed but break a business rule
    PermissionDeniedError -> 403  the user is not allowed to do this
"""

from __future__ import annotations

from typing import Any


class ServiceError(Exception):
    """Base class for expected business errors.

    ``message`` is safe to show to the user. ``details`` holds optional extra data
    that is ready to be sent as JSON, such as the bookings that caused a conflict.
    """

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(ServiceError):
    """The requested venue, event, or registration does not exist."""


class ConflictError(ServiceError):
    """The request clashes with existing data, such as a venue that is already booked."""


class InvalidInputError(ServiceError):
    """The request breaks a business rule, such as an event that ends before it starts."""


class PermissionDeniedError(ServiceError):
    """The user is not logged in or is not allowed to perform this action."""
