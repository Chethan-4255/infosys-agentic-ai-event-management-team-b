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
    normalize_database_url,
)

SETTING_ENV_VARS = (
    "APP_ENV",
    "DATABASE_URL",
    "JWT_SECRET_KEY",
    "JWT_ALGORITHM",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "CORS_ORIGINS",
    "MAX_UPLOAD_MB",
    "UPLOAD_DIR",
    "R2_ACCOUNT_ID",
    "R2_ACCESS_KEY_ID",
    "R2_SECRET_ACCESS_KEY",
    "R2_BUCKET",
    "R2_PUBLIC_BASE_URL",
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


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            "postgres://user:pw@db.example.com:5432/app",
            "postgresql+psycopg://user:pw@db.example.com:5432/app",
        ),
        (
            "postgresql://postgres.abcd:pw@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
            "postgresql+psycopg://postgres.abcd:pw@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
        ),
        (
            "  postgresql://user:pw@host/app?sslmode=require  ",
            "postgresql+psycopg://user:pw@host/app?sslmode=require",
        ),
        (
            "postgresql+psycopg://user:pw@host/app",
            "postgresql+psycopg://user:pw@host/app",
        ),
        ("sqlite:///./data/local.db", "sqlite:///./data/local.db"),
        ("sqlite://", "sqlite://"),
    ],
)
def test_hosted_postgres_urls_are_pointed_at_psycopg(given: str, expected: str) -> None:
    assert normalize_database_url(given) == expected


def test_database_url_from_the_environment_is_normalised(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("DATABASE_URL", "postgres://user:pw@db.example.com:5432/app")

    assert load_settings().database_url == "postgresql+psycopg://user:pw@db.example.com:5432/app"


def test_uploads_default_to_local_disk_with_an_8_mb_limit(clean_env: pytest.MonkeyPatch) -> None:
    settings = load_settings()

    assert settings.max_upload_mb == 8
    assert settings.upload_dir == "data/uploads"
    assert settings.r2_is_configured is False


def test_r2_is_configured_only_when_every_value_is_set(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("R2_ACCOUNT_ID", "0123456789abcdef0123456789abcdef")
    clean_env.setenv("R2_ACCESS_KEY_ID", "test-access-key")
    clean_env.setenv("R2_SECRET_ACCESS_KEY", "test-secret-key")
    clean_env.setenv("R2_BUCKET", "event-images")
    assert load_settings().r2_is_configured is False

    clean_env.setenv("R2_PUBLIC_BASE_URL", " https://img.example.com/ ")
    settings = load_settings()

    assert settings.r2_is_configured is True
    assert settings.r2_public_base_url == "https://img.example.com"


def test_upload_limit_must_be_positive(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("MAX_UPLOAD_MB", "0")

    with pytest.raises(ValidationError):
        load_settings()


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
