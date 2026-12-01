"""Request schemas for admin user management. Responses use ``UserRead`` from schemas.auth."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from schemas.auth import validate_password_strength

RoleName = Literal["ADMIN", "USER"]


def _clean_name(value: str) -> str:
    """Trim a name and reject it if nothing is left."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Name must not be blank.")
    return cleaned


class UserCreate(BaseModel):
    """Body of POST /api/users. Unlike self-registration, an admin can choose the role."""

    name: str = Field(..., min_length=1, max_length=150, description="Full name of the user.")
    email: EmailStr = Field(..., description="Email address the user will log in with.")
    password: str = Field(..., description="Initial password. Same rules as registration.")
    role: RoleName = Field(default="USER", description="ADMIN or USER.")

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("password")
    @classmethod
    def password_must_be_strong(cls, value: str) -> str:
        return validate_password_strength(value)


class UserUpdate(BaseModel):
    """Body of PATCH /api/users/{id}. Only the fields that are sent are changed."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    role: RoleName | None = Field(default=None)
    is_active: bool | None = Field(
        default=None, description="False suspends the account: the user can no longer log in."
    )

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str | None) -> str | None:
        return None if value is None else _clean_name(value)
