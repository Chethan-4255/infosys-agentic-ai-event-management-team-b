"""API tests for /api/auth and for the login and admin dependencies."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.deps import require_admin
from core import security
from core.security import create_access_token
from models import User, UserRole
from tests.factories import auth_headers, make_user

VALID_PASSWORD = "S3cure!pass"
REGISTRATION = {"name": "Alice Smith", "email": "alice@example.com", "password": VALID_PASSWORD}


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use a low bcrypt cost so the tests run fast."""
    monkeypatch.setattr(security, "BCRYPT_ROUNDS", 4)


# --- POST /api/auth/register ---------------------------------------------------------


def test_register_creates_a_user_and_returns_a_token(client: TestClient) -> None:
    response = client.post("/api/auth/register", json=REGISTRATION)

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["name"] == "Alice Smith"
    assert body["user"]["role"] == "USER"
    assert "password" not in response.text


def test_register_token_works_on_protected_endpoints(client: TestClient) -> None:
    token = client.post("/api/auth/register", json=REGISTRATION).json()["access_token"]

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"


def test_register_cannot_be_used_to_become_admin(client: TestClient, db_session: Session) -> None:
    response = client.post("/api/auth/register", json={**REGISTRATION, "role": "ADMIN"})

    assert response.status_code == 201
    assert response.json()["user"]["role"] == "USER"
    assert db_session.scalars(select(User.role)).all() == ["USER"]


def test_register_rejects_a_duplicate_email(client: TestClient) -> None:
    client.post("/api/auth/register", json=REGISTRATION)

    response = client.post(
        "/api/auth/register", json={**REGISTRATION, "email": "ALICE@example.com"}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "An account with this email already exists."


def test_register_rejects_a_weak_password_with_a_clear_message(client: TestClient) -> None:
    response = client.post("/api/auth/register", json={**REGISTRATION, "password": "weakpass"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "Validation error"
    assert "uppercase letter" in body["details"][0]["msg"]


@pytest.mark.parametrize(
    "changes",
    [{"email": "not-an-email"}, {"name": "   "}, {"password": ""}],
)
def test_register_rejects_invalid_input(client: TestClient, changes: dict[str, str]) -> None:
    response = client.post("/api/auth/register", json={**REGISTRATION, **changes})

    assert response.status_code == 422


# --- POST /api/auth/login ------------------------------------------------------------


def test_login_returns_a_token_for_correct_credentials(client: TestClient) -> None:
    client.post("/api/auth/register", json=REGISTRATION)

    response = client.post(
        "/api/auth/login", json={"email": "Alice@Example.com", "password": VALID_PASSWORD}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "alice@example.com"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200


def test_login_gives_the_same_error_for_wrong_password_and_unknown_email(
    client: TestClient,
) -> None:
    client.post("/api/auth/register", json=REGISTRATION)

    wrong_password = client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": "Wrong!pass1"}
    )
    unknown_email = client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": VALID_PASSWORD}
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["detail"] == "Incorrect email or password."


def test_login_is_refused_for_a_deactivated_account(
    client: TestClient, db_session: Session
) -> None:
    client.post("/api/auth/register", json=REGISTRATION)
    user = db_session.scalars(select(User)).one()
    user.is_active = False
    db_session.commit()

    response = client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": VALID_PASSWORD}
    )

    assert response.status_code == 403


# --- GET /api/auth/me and get_current_user -------------------------------------------


def test_me_returns_the_profile_without_the_password_hash(
    client: TestClient, db_session: Session
) -> None:
    user = make_user(db_session, name="Bob Jones", email="bob@example.com")
    db_session.commit()

    response = client.get("/api/auth/me", headers=auth_headers(user))

    assert response.status_code == 200
    assert response.json()["name"] == "Bob Jones"
    assert set(response.json()) == {"id", "name", "email", "role", "is_active", "created_at"}


def test_me_requires_a_token(client: TestClient) -> None:
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_me_rejects_a_token_that_is_not_valid(client: TestClient) -> None:
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired access token."


def test_me_rejects_an_expired_token(client: TestClient, db_session: Session) -> None:
    user = make_user(db_session)
    db_session.commit()
    expired = create_access_token(user.id, user.role, expires_delta=timedelta(seconds=-1))

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401


def test_me_rejects_a_token_for_a_user_who_was_deleted(
    client: TestClient, db_session: Session
) -> None:
    user = make_user(db_session)
    db_session.commit()
    headers = auth_headers(user)
    db_session.delete(user)
    db_session.commit()

    response = client.get("/api/auth/me", headers=headers)

    assert response.status_code == 401


def test_me_is_refused_for_a_deactivated_account(client: TestClient, db_session: Session) -> None:
    user = make_user(db_session, is_active=False)
    db_session.commit()

    response = client.get("/api/auth/me", headers=auth_headers(user))

    assert response.status_code == 403


# --- require_admin -------------------------------------------------------------------


def test_require_admin_lets_an_admin_through(db_session: Session) -> None:
    admin = make_user(db_session, role=UserRole.ADMIN.value)

    assert require_admin(admin) is admin


def test_require_admin_refuses_a_normal_user(db_session: Session) -> None:
    user = make_user(db_session)

    with pytest.raises(HTTPException) as error:
        require_admin(user)

    assert error.value.status_code == 403


# --- shared validation error format --------------------------------------------------


def test_blank_chat_message_returns_422_not_a_server_error(
    client: TestClient, db_session: Session
) -> None:
    user = make_user(db_session)
    db_session.commit()

    response = client.post("/api/chat", json={"message": "   "}, headers=auth_headers(user))

    assert response.status_code == 422
    assert response.json()["error"] == "Validation error"
