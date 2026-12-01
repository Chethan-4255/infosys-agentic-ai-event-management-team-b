"""Authentication endpoints: register, log in, and read the current user."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from api.deps import CurrentUser, DbSession
from models import User
from observability.logger import get_logger
from schemas.auth import TokenResponse, UserLogin, UserRead, UserRegister
from services.auth_service import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    InvalidCredentialsError,
    authenticate_user,
    build_token_response,
    register_user,
)

logger = get_logger("api.auth")

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "An account with this email already exists."}},
)
def register(data: UserRegister, db: DbSession) -> TokenResponse:
    """Create a USER account and return an access token, so the user is logged in at once."""
    try:
        user = register_user(db, data)
    except EmailAlreadyRegisteredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc
    return build_token_response(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"description": "Incorrect email or password."},
        403: {"description": "The account has been deactivated."},
    },
)
def login(data: UserLogin, db: DbSession) -> TokenResponse:
    """Check the email and password and return an access token."""
    try:
        user = authenticate_user(db, data.email, data.password)
    except InvalidCredentialsError as exc:
        logger.warning("Failed login attempt")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InactiveUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        ) from exc
    return build_token_response(user)


@router.get("/me", response_model=UserRead)
def read_current_user(user: CurrentUser) -> User:
    """Return the profile of the user who owns the access token."""
    return user
