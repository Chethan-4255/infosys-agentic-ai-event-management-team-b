"""Business logic for user registration, login, and access tokens.

The API layer calls these functions and turns their exceptions into HTTP errors.
Nothing here knows about FastAPI, so the same logic can be used from scripts and tests.
"""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.config import get_settings
from core.security import create_access_token, hash_password, verify_password
from models import User, UserRole
from observability.logger import get_logger
from schemas.auth import TokenResponse, UserRead, UserRegister

logger = get_logger("services.auth")


class EmailAlreadyRegisteredError(Exception):
    """Raised when someone registers with an email that already has an account."""


class InvalidCredentialsError(Exception):
    """Raised when the email is unknown or the password is wrong."""


class InactiveUserError(Exception):
    """Raised when the account exists but has been deactivated by an admin."""


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    """Return a hash to compare against when the email is unknown.

    Checking a password takes noticeable time. If unknown emails returned at once,
    an attacker could tell which emails are registered just by timing the reply.
    """
    return hash_password("placeholder-password-for-unknown-emails")


def get_user_by_email(session: Session, email: str) -> User | None:
    """Return the user with this email (case-insensitive), or None."""
    return session.scalars(select(User).where(User.email == email.strip().lower())).first()


def register_user(session: Session, data: UserRegister) -> User:
    """Create a new account with the USER role.

    Raises:
        EmailAlreadyRegisteredError: if the email is already in use.
    """
    if get_user_by_email(session, data.email) is not None:
        raise EmailAlreadyRegisteredError(data.email)

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=UserRole.USER.value,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        # Two requests registered the same email at the same moment.
        session.rollback()
        raise EmailAlreadyRegisteredError(data.email) from exc

    logger.info("Registered user %s", user.id)
    return user


def authenticate_user(session: Session, email: str, password: str) -> User:
    """Return the user when the email and password are correct.

    Raises:
        InvalidCredentialsError: if the email is unknown or the password is wrong.
        InactiveUserError: if the credentials are right but the account is deactivated.
    """
    user = get_user_by_email(session, email)
    if user is None:
        verify_password(password, _dummy_password_hash())
        raise InvalidCredentialsError()
    if not verify_password(password, user.password_hash):
        raise InvalidCredentialsError()
    if not user.is_active:
        raise InactiveUserError()
    return user


def build_token_response(user: User) -> TokenResponse:
    """Create an access token for the user and wrap it with the public profile."""
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user_id=user.id, role=user.role),
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserRead.model_validate(user),
    )
