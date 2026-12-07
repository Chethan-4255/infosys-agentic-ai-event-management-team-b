"""Shared FastAPI dependencies: database session, logged-in user, and admin check.

Usage in an endpoint:
    from api.deps import AdminUser, CurrentUser, DbSession, OptionalUser

    @router.get("/api/registrations/me")
    def my_registrations(user: CurrentUser, db: DbSession): ...      # any logged-in user

    @router.post("/api/venues")
    def create_venue(data: VenueCreate, admin: AdminUser, db: DbSession): ...   # ADMIN only

    @router.get("/api/venues")
    def list_venues(user: OptionalUser, db: DbSession): ...          # public; user may be None
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from core.security import InvalidTokenError, decode_access_token
from database.session import get_db
from models import User

# Reads the "Authorization: Bearer <token>" header. auto_error is off so a missing
# header gives our own 401 response instead of FastAPI's default one.
bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Paste the access_token returned by POST /api/auth/login.",
)

DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized(detail: str) -> HTTPException:
    """Build a 401 response that tells the client to send a bearer token."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User:
    """Return the user identified by the request's access token.

    Raises:
        HTTPException 401: no token, an invalid or expired token, or the user no longer exists.
        HTTPException 403: the account has been deactivated.
    """
    if credentials is None:
        raise _unauthorized("Not authenticated. Log in and send the access token.")

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (InvalidTokenError, ValueError) as exc:
        raise _unauthorized("Invalid or expired access token.") from exc

    user = db.get(User, user_id)
    if user is None:
        raise _unauthorized("Invalid or expired access token.")
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_optional_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User | None:
    """Return the logged-in user, or None when the request carries no access token.

    For endpoints that are open to visitors but behave differently for a logged-in
    user. A token that is sent must still be valid.

    Raises:
        HTTPException 401: an invalid or expired token, or the user no longer exists.
        HTTPException 403: the account has been deactivated.
    """
    if credentials is None:
        return None
    return get_current_user(credentials, db)


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def require_admin(user: CurrentUser) -> User:
    """Return the logged-in user only if they have the ADMIN role.

    Raises:
        HTTPException 403: the user is logged in but is not an admin.
    """
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access is required for this action.",
        )
    return user


AdminUser = Annotated[User, Depends(require_admin)]
