"""User management endpoints. Every endpoint here is ADMIN only."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from api.deps import AdminUser, DbSession
from models import User
from schemas.auth import UserRead
from schemas.user import RoleName, UserCreate, UserUpdate
from services import user_service

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("", response_model=list[UserRead])
def list_users(
    _admin: AdminUser,
    db: DbSession,
    search: Annotated[
        str | None, Query(max_length=200, description="Part of a name or email.")
    ] = None,
    role: Annotated[RoleName | None, Query()] = None,
    is_active: Annotated[
        bool | None, Query(description="True for active accounts, false for suspended ones.")
    ] = None,
) -> list[User]:
    """List users ordered by name. Every filter is optional."""
    return user_service.list_users(db, search=search, role=role, is_active=is_active)


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "An account with this email already exists."}},
)
def create_user(data: UserCreate, admin: AdminUser, db: DbSession) -> User:
    """Create an account, choosing its role. This is how another admin is added."""
    return user_service.create_user(db, data, actor=admin)


@router.get(
    "/{user_id}",
    response_model=UserRead,
    responses={404: {"description": "The user does not exist."}},
)
def get_user(user_id: int, _admin: AdminUser, db: DbSession) -> User:
    """Return one user."""
    return user_service.get_user(db, user_id)


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    responses={
        404: {"description": "The user does not exist."},
        409: {"description": "An admin cannot suspend or demote their own account."},
    },
)
def update_user(user_id: int, data: UserUpdate, admin: AdminUser, db: DbSession) -> User:
    """Change a user's name, role, or active status. Suspended users cannot log in."""
    return user_service.update_user(db, user_id, data, actor=admin)
