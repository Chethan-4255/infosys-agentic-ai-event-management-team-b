"""Errors raised by the service layer.

Services raise these instead of HTTP errors so the same logic works for both callers:
the REST API turns them into status codes, and the agent tools turn them into a
``{"success": False, "error": "..."}`` result.

    NotFoundError      -> 404  the row does not exist
    ConflictError      -> 409  the request clashes with existing data (double booking, duplicate)
    InvalidInputError  -> 400  the values are well-formed but break a business rule
"""

from __future__ import annotations


class ServiceError(Exception):
    """Base class for expected business errors. ``message`` is safe to show to the user."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(ServiceError):
    """The requested venue, event, or registration does not exist."""


class ConflictError(ServiceError):
    """The request clashes with existing data, such as a venue that is already booked."""


class InvalidInputError(ServiceError):
    """The request breaks a business rule, such as an event that ends before it starts."""
