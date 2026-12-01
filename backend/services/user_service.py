"""Business logic for admin user management: list, create, and update accounts.

Every change is written to the audit log together with the admin who made it.
"""

from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.security import hash_password
from models import User, UserRole
from observability.logger import get_logger
from schemas.user import UserCreate, UserUpdate
from services.audit_service import record_audit
from services.auth_service import get_user_by_email
from services.exceptions import ConflictError, NotFoundError

logger = get_logger("services.users")


def list_users(
    session: Session,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
) -> list[User]:
    """Return users ordered by name. ``search`` matches part of the name or email."""
    statement = select(User).order_by(User.name, User.id)
    if search and search.strip():
        keyword = search.strip().lower()
        statement = statement.where(
            or_(
                func.lower(User.name).contains(keyword, autoescape=True),
                User.email.contains(keyword, autoescape=True),
            )
        )
    if role:
        statement = statement.where(User.role == role)
    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
    return list(session.scalars(statement).all())


def get_user(session: Session, user_id: int) -> User:
    """Return one user.

    Raises:
        NotFoundError: no user has this id.
    """
    user = session.get(User, user_id)
    if user is None:
        raise NotFoundError(f"User {user_id} not found.")
    return user


def create_user(session: Session, data: UserCreate, actor: User) -> User:
    """Create an account with the role the admin chose.

    Raises:
        ConflictError: the email already has an account.
    """
    if get_user_by_email(session, data.email) is not None:
        raise ConflictError("An account with this email already exists.")

    user = User(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        raise ConflictError("An account with this email already exists.") from exc

    record_audit(session, actor.id, "user.create", "user", user.id, {"role": user.role})
    session.commit()
    logger.info("Admin %s created user %s with role %s", actor.id, user.id, user.role)
    return user


def update_user(session: Session, user_id: int, data: UserUpdate, actor: User) -> User:
    """Change a user's name, role, or active status.

    An admin cannot suspend their own account or remove their own admin role, so
    the application can never be left without an admin who is able to log in.

    Raises:
        NotFoundError: no user has this id.
        ConflictError: the admin tried to lock themselves out.
    """
    user = get_user(session, user_id)
    changes = data.model_dump(exclude_unset=True, exclude_none=True)

    if user.id == actor.id:
        if changes.get("is_active") is False:
            raise ConflictError("You cannot suspend your own account.")
        if changes.get("role", UserRole.ADMIN.value) != UserRole.ADMIN.value:
            raise ConflictError("You cannot remove your own admin role.")

    changed: dict[str, dict[str, object]] = {}
    for field_name, new_value in changes.items():
        old_value = getattr(user, field_name)
        if old_value != new_value:
            changed[field_name] = {"old": old_value, "new": new_value}
            setattr(user, field_name, new_value)

    if changed:
        record_audit(session, actor.id, "user.update", "user", user.id, changed)
    session.commit()
    logger.info("Admin %s updated user %s (%s)", actor.id, user.id, ", ".join(sorted(changed)))
    return user
