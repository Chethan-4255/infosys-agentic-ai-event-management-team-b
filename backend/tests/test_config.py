"""Unit tests for the central settings in core/config.py."""

from __future__ import annotations

from typing import Iterator

import pytest
from pydantic import ValidationError

from core.config import (
    DEFAULT_CORS_ORIGINS,
    DEFAULT_DATABASE_URL,
    DEV_JWT_SECRET,
    Settings,
    get_settings,
)

SETTING_ENV_VARS = (
    "APP_ENV",
    "DATABASE_URL",
    "JWT_SECRET_KEY",
    "JWT_ALGORITHM",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "CORS_ORIGINS",
)


@pytest.fixture()
def clean_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    """Remove settings variables from the environment so tests start from defaults."""
    for name in SETTING_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def load_settings() -> Settings:
    """Build Settings from environment variables only, ignoring any local .env file."""
    return Settings(_env_file=None)


def test_defaults_are_safe_for_local_development(clean_env: pytest.MonkeyPatch) -> None:
    settings = load_settings()

    assert settings.app_env == "development"
    assert settings.database_url == DEFAULT_DATABASE_URL
    assert settings.jwt_secret_key == DEV_JWT_SECRET
    assert settings.jwt_algorithm == "HS256"
    assert settings.access_token_expire_minutes == 1440
    assert settings.cors_origins == DEFAULT_CORS_ORIGINS


def test_environment_variables_override_defaults(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("DATABASE_URL", "sqlite:///./test.db")
    clean_env.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")

    settings = load_settings()

    assert settings.database_url == "sqlite:///./test.db"
    assert settings.access_token_expire_minutes == 30


def test_blank_environment_variable_falls_back_to_default(
    clean_env: pytest.MonkeyPatch,
) -> None:
    clean_env.setenv("DATABASE_URL", "")

    assert load_settings().database_url == DEFAULT_DATABASE_URL


def test_cors_origins_are_split_on_commas(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("CORS_ORIGINS", "http://localhost:3000, https://events.example.com ,")

    assert load_settings().cors_origins == [
        "http://localhost:3000",
        "https://events.example.com",
    ]


def test_token_lifetime_must_be_positive(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "0")

    with pytest.raises(ValidationError):
        load_settings()


def test_production_rejects_placeholder_secret(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("APP_ENV", "production")

    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        load_settings()


def test_production_rejects_short_secret(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("APP_ENV", "production")
    clean_env.setenv("JWT_SECRET_KEY", "too-short")

    with pytest.raises(ValidationError, match="at least 32 characters"):
        load_settings()


def test_production_accepts_strong_secret(clean_env: pytest.MonkeyPatch) -> None:
    strong_secret = "a" * 64
    clean_env.setenv("APP_ENV", "production")
    clean_env.setenv("JWT_SECRET_KEY", strong_secret)

    assert load_settings().jwt_secret_key == strong_secret


def test_get_settings_returns_one_cached_instance(clean_env: pytest.MonkeyPatch) -> None:
    first = get_settings()
    clean_env.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "5")

    assert get_settings() is first

    get_settings.cache_clear()
    assert get_settings().access_token_expire_minutes == 5
