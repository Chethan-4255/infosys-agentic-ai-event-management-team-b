"""Password hashing and JWT access tokens.

Usage:
    from core.security import create_access_token, hash_password, verify_password

    password_hash = hash_password("S3cure!pass")
    verify_password("S3cure!pass", password_hash)   # True
    token = create_access_token(user_id=1, role="USER")
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

from core.config import get_settings

# Cost factor for bcrypt. Each step up doubles the time needed to hash one password.
BCRYPT_ROUNDS = 12
# bcrypt only reads the first 72 bytes of a password, so longer ones are rejected.
MAX_PASSWORD_BYTES = 72


class InvalidTokenError(Exception):
    """Raised when an access token is missing required data, tampered with, or expired."""


def hash_password(password: str) -> str:
    """Return a salted bcrypt hash of the password, safe to store in the database."""
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_BYTES} bytes long.")
    return bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Return True when the password matches the stored hash."""
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except ValueError:
        # The stored value is not a valid bcrypt hash.
        return False


def create_access_token(
    user_id: int,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT that identifies a user.

    The token carries the user id in ``sub``, the role, and an expiry time. The
    lifetime defaults to ``ACCESS_TOKEN_EXPIRE_MINUTES`` from settings.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    lifetime = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Check a token's signature and expiry and return its payload.

    Raises:
        InvalidTokenError: if the token is malformed, signed with another key, or expired.
    """
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
