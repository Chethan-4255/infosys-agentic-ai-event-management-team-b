"""Turns service-layer errors into HTTP responses.

Endpoints call a service and let its errors pass through. The handler here is
registered once on the app, so no endpoint needs its own try/except for them.
"""

from __future__ import annotations

from fastapi import Request, status
from fastapi.responses import JSONResponse

from services.exceptions import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionDeniedError,
    ServiceError,
)

STATUS_CODES: dict[type[ServiceError], int] = {
    NotFoundError: status.HTTP_404_NOT_FOUND,
    ConflictError: status.HTTP_409_CONFLICT,
    InvalidInputError: status.HTTP_400_BAD_REQUEST,
    PermissionDeniedError: status.HTTP_403_FORBIDDEN,
}


async def service_error_handler(_request: Request, exc: ServiceError) -> JSONResponse:
    """Return the error's message (and any details) with the status code for its type."""
    status_code = status.HTTP_400_BAD_REQUEST
    for error_type, code in STATUS_CODES.items():
        if isinstance(exc, error_type):
            status_code = code
            break
    return JSONResponse(status_code=status_code, content={"detail": exc.message, **exc.details})
