"""Request and response schemas for registration, login, and user profiles."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from core.security import MAX_PASSWORD_BYTES

MIN_PASSWORD_LENGTH = 8
SPECIAL_CHARACTERS = "!@#$%^&*()-_=+[]{};:'\",.<>/?\\|`~"


def validate_password_strength(value: str) -> str:
    """Return the password if it meets the password policy, otherwise raise ValueError.

    Shared by self-registration and by admins creating accounts.
    """
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_BYTES} bytes long.")
    if not any(char.isupper() for char in value):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not any(char.isdigit() for char in value):
        raise ValueError("Password must contain at least one digit.")
    if not any(char in SPECIAL_CHARACTERS for char in value):
        raise ValueError("Password must contain at least one special character.")
    return value


class UserRegister(BaseModel):
    """Body of POST /api/auth/register. New accounts always get the USER role."""

    name: str = Field(..., min_length=1, max_length=150, description="Full name of the user.")
    email: EmailStr = Field(..., description="Email address used to log in.")
    password: str = Field(
        ...,
        description=(
            "At least 8 characters with one uppercase letter, one digit, "
            "and one special character."
        ),
    )

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name must not be blank.")
        return cleaned

    @field_validator("password")
    @classmethod
    def password_must_be_strong(cls, value: str) -> str:
        return validate_password_strength(value)


class UserLogin(BaseModel):
    """Body of POST /api/auth/login."""

    email: EmailStr = Field(..., description="Email address the account was registered with.")
    password: str = Field(..., min_length=1, max_length=256, description="Account password.")


class UserRead(BaseModel):
    """A user as returned by the API. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """Returned after a successful registration or login."""

    access_token: str = Field(..., description="JWT to send as 'Authorization: Bearer <token>'.")
    token_type: str = Field(default="bearer")
    expires_in: int = Field(..., description="Seconds until the token expires.")
    user: UserRead
