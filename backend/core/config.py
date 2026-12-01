"""Central application settings loaded from environment variables and ``backend/.env``.

Usage:
    from core.config import get_settings

    settings = get_settings()
    database_url = settings.database_url
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Placeholder secret so the app starts on a fresh clone. Never valid in production.
DEV_JWT_SECRET = "dev-only-secret-change-me-before-deploying"
MIN_JWT_SECRET_LENGTH = 32

DEFAULT_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/event_management"
DEFAULT_CORS_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]


class Settings(BaseSettings):
    """Typed configuration shared by the database, authentication, and API layers.

    Each field is read from the environment variable with the same name in upper
    case (for example ``database_url`` comes from ``DATABASE_URL``). Values in
    ``backend/.env`` are used when the variable is not set in the shell.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    app_env: Literal["development", "test", "production"] = Field(
        default="development",
        description="Deployment environment. Production enforces a strong JWT secret.",
    )
    database_url: str = Field(
        default=DEFAULT_DATABASE_URL,
        description="SQLAlchemy connection URL for the application database.",
    )
    jwt_secret_key: str = Field(
        default=DEV_JWT_SECRET,
        description="Secret used to sign JWT access tokens. Keep it out of git.",
    )
    jwt_algorithm: str = Field(
        default="HS256",
        description="Signing algorithm for JWT access tokens.",
    )
    access_token_expire_minutes: int = Field(
        default=1440,
        ge=1,
        description="Lifetime of an access token in minutes (default 24 hours).",
    )
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: list(DEFAULT_CORS_ORIGINS),
        description="Frontend origins allowed to call the API, comma-separated in .env.",
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_comma_separated_origins(cls, value: Any) -> Any:
        """Accept ``"http://a.com, http://b.com"`` from .env and turn it into a list."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def require_strong_secret_in_production(self) -> "Settings":
        """Refuse to start in production with the placeholder or a short JWT secret."""
        if self.app_env != "production":
            return self
        if self.jwt_secret_key == DEV_JWT_SECRET:
            raise ValueError("JWT_SECRET_KEY must be set to a real secret in production.")
        if len(self.jwt_secret_key) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(
                f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_LENGTH} characters in production."
            )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the shared Settings instance, reading the environment only once.

    Tests that change environment variables should call ``get_settings.cache_clear()``.
    """
    return Settings()
