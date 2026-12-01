"""Tests for the registration and login logic in services/auth_service.py."""

from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import security
from core.config import get_settings
from core.security import decode_access_token, verify_password
from models import User, UserRole
from schemas.auth import UserRegister
from services.auth_service import (
    EmailAlreadyRegisteredError,
    InactiveUserError,
    InvalidCredentialsError,
    authenticate_user,
    build_token_response,
    get_user_by_email,
    register_user,
)

VALID_PASSWORD = "S3cure!pass"


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use a low bcrypt cost so the tests run fast."""
    monkeypatch.setattr(security, "BCRYPT_ROUNDS", 4)


def registration(**overrides: str) -> UserRegister:
    """Build a valid registration request, changing only the given fields."""
    values = {"name": "Alice Smith", "email": "alice@example.com", "password": VALID_PASSWORD}
    values.update(overrides)
    return UserRegister(**values)


def test_register_stores_a_hashed_password_and_user_role(db_session: Session) -> None:
    user = register_user(db_session, registration(email="Alice@Example.com", name="  Alice Smith "))

    stored = db_session.scalars(select(User)).one()
    assert stored.id == user.id
    assert stored.name == "Alice Smith"
    assert stored.email == "alice@example.com"
    assert stored.role == UserRole.USER.value
    assert stored.is_active is True
    assert stored.password_hash != VALID_PASSWORD
    assert verify_password(VALID_PASSWORD, stored.password_hash) is True


def test_register_rejects_an_email_that_is_already_used(db_session: Session) -> None:
    register_user(db_session, registration())

    with pytest.raises(EmailAlreadyRegisteredError):
        register_user(db_session, registration(email="ALICE@example.com", name="Other Alice"))

    assert len(db_session.scalars(select(User)).all()) == 1


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("Sh0rt!", "at least 8 characters"),
        ("nouppercase1!", "uppercase letter"),
        ("NoDigits!!", "one digit"),
        ("NoSpecial123", "special character"),
        ("A1!" + "a" * 80, "at most 72 bytes"),
    ],
)
def test_weak_passwords_are_rejected(password: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        registration(password=password)


@pytest.mark.parametrize("field, value", [("email", "not-an-email"), ("name", "   ")])
def test_invalid_email_or_blank_name_is_rejected(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        registration(**{field: value})


def test_login_returns_the_user_for_correct_credentials(db_session: Session) -> None:
    registered = register_user(db_session, registration())

    user = authenticate_user(db_session, "  ALICE@example.com ", VALID_PASSWORD)

    assert user.id == registered.id


def test_login_rejects_a_wrong_password(db_session: Session) -> None:
    register_user(db_session, registration())

    with pytest.raises(InvalidCredentialsError):
        authenticate_user(db_session, "alice@example.com", "Wrong!pass1")


def test_login_rejects_an_unknown_email(db_session: Session) -> None:
    with pytest.raises(InvalidCredentialsError):
        authenticate_user(db_session, "nobody@example.com", VALID_PASSWORD)


def test_login_rejects_a_deactivated_account(db_session: Session) -> None:
    user = register_user(db_session, registration())
    user.is_active = False
    db_session.commit()

    with pytest.raises(InactiveUserError):
        authenticate_user(db_session, "alice@example.com", VALID_PASSWORD)


def test_deactivated_account_with_wrong_password_looks_like_any_wrong_password(
    db_session: Session,
) -> None:
    user = register_user(db_session, registration())
    user.is_active = False
    db_session.commit()

    with pytest.raises(InvalidCredentialsError):
        authenticate_user(db_session, "alice@example.com", "Wrong!pass1")


def test_get_user_by_email_ignores_case_and_spaces(db_session: Session) -> None:
    registered = register_user(db_session, registration())

    assert get_user_by_email(db_session, " Alice@EXAMPLE.com ") == registered
    assert get_user_by_email(db_session, "nobody@example.com") is None


def test_token_response_carries_a_valid_token_and_no_password(db_session: Session) -> None:
    user = register_user(db_session, registration())

    response = build_token_response(user)

    payload = decode_access_token(response.access_token)
    assert payload["sub"] == str(user.id)
    assert payload["role"] == UserRole.USER.value
    assert response.token_type == "bearer"
    assert response.expires_in == get_settings().access_token_expire_minutes * 60
    assert response.user.email == "alice@example.com"
    assert "password" not in response.model_dump_json()
