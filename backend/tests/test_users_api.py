"""API tests for the admin-only /api/users endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import security
from models import AuditLog, User, UserRole
from tests.factories import auth_headers, make_user

NEW_USER = {"name": "Priya Nair", "email": "priya@example.com", "password": "S3cure!pass"}


@pytest.fixture(autouse=True)
def fast_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use a low bcrypt cost so the tests run fast."""
    monkeypatch.setattr(security, "BCRYPT_ROUNDS", 4)


@pytest.fixture()
def admin(db_session: Session) -> User:
    user = make_user(db_session, name="Admin", email="admin@example.com", role=UserRole.ADMIN.value)
    db_session.commit()
    return user


@pytest.fixture()
def user(db_session: Session) -> User:
    account = make_user(db_session, name="Rahul Verma", email="rahul@example.com")
    db_session.commit()
    return account


# --- access control -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "url"),
    [("get", "/api/users"), ("get", "/api/users/1"), ("post", "/api/users"), ("patch", "/api/users/1")],
)
def test_user_management_is_for_admins_only(
    client: TestClient, user: User, method: str, url: str
) -> None:
    as_user = client.request(method, url, json={}, headers=auth_headers(user))
    logged_out = client.request(method, url, json={})

    assert as_user.status_code == 403
    assert logged_out.status_code == 401


# --- GET /api/users -------------------------------------------------------------------


def test_admin_can_list_and_filter_users(
    client: TestClient, admin: User, user: User, db_session: Session
) -> None:
    make_user(db_session, name="Sneha Rao", email="sneha@example.com", is_active=False)
    db_session.commit()
    headers = auth_headers(admin)

    def names(**params: object) -> list[str]:
        response = client.get("/api/users", params=params, headers=headers)
        assert response.status_code == 200
        return [row["name"] for row in response.json()]

    assert names() == ["Admin", "Rahul Verma", "Sneha Rao"]
    assert names(search="rahul") == ["Rahul Verma"]
    assert names(search="SNEHA@example") == ["Sneha Rao"]
    assert names(role="ADMIN") == ["Admin"]
    assert names(is_active=False) == ["Sneha Rao"]
    assert names(role="USER", is_active=True) == ["Rahul Verma"]


def test_list_never_returns_password_hashes(client: TestClient, admin: User) -> None:
    response = client.get("/api/users", headers=auth_headers(admin))

    assert set(response.json()[0]) == {"id", "name", "email", "role", "is_active", "created_at"}


def test_admin_can_get_one_user(client: TestClient, admin: User, user: User) -> None:
    found = client.get(f"/api/users/{user.id}", headers=auth_headers(admin))
    missing = client.get("/api/users/999", headers=auth_headers(admin))

    assert found.json()["email"] == "rahul@example.com"
    assert missing.status_code == 404
    assert missing.json()["detail"] == "User 999 not found."


# --- POST /api/users ------------------------------------------------------------------


def test_admin_can_create_a_user_who_can_then_log_in(client: TestClient, admin: User) -> None:
    created = client.post("/api/users", json=NEW_USER, headers=auth_headers(admin))
    login = client.post(
        "/api/auth/login", json={"email": NEW_USER["email"], "password": NEW_USER["password"]}
    )

    assert created.status_code == 201
    assert created.json()["role"] == "USER"
    assert login.status_code == 200


def test_admin_can_create_another_admin(client: TestClient, admin: User) -> None:
    response = client.post(
        "/api/users", json={**NEW_USER, "role": "ADMIN"}, headers=auth_headers(admin)
    )

    assert response.status_code == 201
    assert response.json()["role"] == "ADMIN"


def test_create_rejects_duplicates_and_invalid_input(
    client: TestClient, admin: User, user: User
) -> None:
    headers = auth_headers(admin)

    duplicate = client.post(
        "/api/users", json={**NEW_USER, "email": "RAHUL@example.com"}, headers=headers
    )
    weak = client.post("/api/users", json={**NEW_USER, "password": "weakpass"}, headers=headers)
    bad_role = client.post("/api/users", json={**NEW_USER, "role": "OWNER"}, headers=headers)

    assert duplicate.status_code == 409
    assert weak.status_code == 422
    assert bad_role.status_code == 422


# --- PATCH /api/users/{id} ------------------------------------------------------------


def test_admin_can_promote_a_user(client: TestClient, admin: User, user: User) -> None:
    response = client.patch(
        f"/api/users/{user.id}", json={"role": "ADMIN"}, headers=auth_headers(admin)
    )

    assert response.status_code == 200
    assert response.json()["role"] == "ADMIN"
    assert response.json()["name"] == "Rahul Verma"


def test_suspended_user_is_locked_out_until_reactivated(
    client: TestClient, admin: User, user: User
) -> None:
    user_headers = auth_headers(user)

    client.patch(f"/api/users/{user.id}", json={"is_active": False}, headers=auth_headers(admin))
    while_suspended = client.get("/api/auth/me", headers=user_headers)
    client.patch(f"/api/users/{user.id}", json={"is_active": True}, headers=auth_headers(admin))
    after_reactivation = client.get("/api/auth/me", headers=user_headers)

    assert while_suspended.status_code == 403
    assert after_reactivation.status_code == 200


def test_admin_cannot_lock_themselves_out(client: TestClient, admin: User) -> None:
    headers = auth_headers(admin)

    suspend = client.patch(f"/api/users/{admin.id}", json={"is_active": False}, headers=headers)
    demote = client.patch(f"/api/users/{admin.id}", json={"role": "USER"}, headers=headers)
    rename = client.patch(f"/api/users/{admin.id}", json={"name": "Team Admin"}, headers=headers)

    assert suspend.status_code == 409
    assert demote.status_code == 409
    assert rename.status_code == 200
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "ADMIN"


def test_update_rejects_unknown_users_and_invalid_values(
    client: TestClient, admin: User, user: User
) -> None:
    headers = auth_headers(admin)

    assert client.patch("/api/users/999", json={"role": "ADMIN"}, headers=headers).status_code == 404
    assert (
        client.patch(f"/api/users/{user.id}", json={"role": "OWNER"}, headers=headers).status_code
        == 422
    )
    assert (
        client.patch(f"/api/users/{user.id}", json={"name": "  "}, headers=headers).status_code
        == 422
    )


# --- audit log ------------------------------------------------------------------------


def test_user_changes_are_written_to_the_audit_log(
    client: TestClient, admin: User, user: User, db_session: Session
) -> None:
    headers = auth_headers(admin)
    created_id = client.post("/api/users", json=NEW_USER, headers=headers).json()["id"]
    client.patch(f"/api/users/{user.id}", json={"role": "ADMIN", "is_active": False}, headers=headers)
    client.patch(f"/api/users/{user.id}", json={"role": "ADMIN"}, headers=headers)

    logs = db_session.scalars(select(AuditLog).order_by(AuditLog.id)).all()

    assert [(log.action, log.entity_id, log.user_id) for log in logs] == [
        ("user.create", created_id, admin.id),
        ("user.update", user.id, admin.id),
    ]
    assert logs[1].details == {
        "role": {"old": "USER", "new": "ADMIN"},
        "is_active": {"old": True, "new": False},
    }
