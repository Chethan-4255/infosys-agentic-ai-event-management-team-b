"""Unit tests for password hashing and JWT helpers in core/security.py."""

from __future__ import annotations

from datetime import timedelta
from typing import Iterator

import jwt
import pytest

from core import security
from core.config import get_settings
from core.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

TEST_SECRET = "test-secret-that-is-long-enough-for-hs256"


@pytest.fixture(autouse=True)
def security_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Use a known JWT secret and a low bcrypt cost so the tests run fast."""
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_SECRET)
    monkeypatch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setattr(security, "BCRYPT_ROUNDS", 4)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_hash_is_not_the_plain_password() -> None:
    password_hash = hash_password("S3cure!pass")

    assert password_hash != "S3cure!pass"
    assert password_hash.startswith("$2b$")


def test_same_password_hashes_differently_each_time() -> None:
    assert hash_password("S3cure!pass") != hash_password("S3cure!pass")


def test_verify_accepts_the_right_password_only() -> None:
    password_hash = hash_password("S3cure!pass")

    assert verify_password("S3cure!pass", password_hash) is True
    assert verify_password("s3cure!pass", password_hash) is False
    assert verify_password("", password_hash) is False


def test_verify_returns_false_for_a_value_that_is_not_a_hash() -> None:
    assert verify_password("S3cure!pass", "not-a-real-hash") is False


def test_passwords_longer_than_72_bytes_are_rejected() -> None:
    too_long = "a" * 73

    with pytest.raises(ValueError, match="at most 72 bytes"):
        hash_password(too_long)
    assert verify_password(too_long, hash_password("a" * 72)) is False


def test_production_cost_factor_is_at_least_12(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()

    assert security.BCRYPT_ROUNDS >= 12


def test_token_round_trip_keeps_user_id_and_role() -> None:
    token = create_access_token(user_id=42, role="ADMIN")

    payload = decode_access_token(token)

    assert payload["sub"] == "42"
    assert payload["role"] == "ADMIN"
    assert payload["exp"] - payload["iat"] == 30 * 60


def test_custom_lifetime_overrides_the_default() -> None:
    token = create_access_token(user_id=1, role="USER", expires_delta=timedelta(minutes=5))

    payload = decode_access_token(token)

    assert payload["exp"] - payload["iat"] == 5 * 60


def test_expired_token_is_rejected() -> None:
    token = create_access_token(user_id=1, role="USER", expires_delta=timedelta(seconds=-1))

    with pytest.raises(InvalidTokenError):
        decode_access_token(token)


def test_token_signed_with_another_secret_is_rejected() -> None:
    forged = jwt.encode({"sub": "1", "role": "ADMIN"}, "x" * 40, algorithm="HS256")

    with pytest.raises(InvalidTokenError):
        decode_access_token(forged)


def test_tampered_token_is_rejected() -> None:
    token = create_access_token(user_id=1, role="USER")
    header, payload, signature = token.split(".")
    tampered = f"{header}.{payload}x.{signature}"

    with pytest.raises(InvalidTokenError):
        decode_access_token(tampered)


def test_token_without_expiry_is_rejected() -> None:
    no_expiry = jwt.encode({"sub": "1", "role": "USER"}, TEST_SECRET, algorithm="HS256")

    with pytest.raises(InvalidTokenError):
        decode_access_token(no_expiry)


@pytest.mark.parametrize("garbage", ["", "not-a-token", "a.b.c"])
def test_garbage_is_rejected(garbage: str) -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token(garbage)
