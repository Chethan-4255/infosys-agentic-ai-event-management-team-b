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

# Hosting providers hand out URLs that start with one of these. SQLAlchemy would read
# them as the old psycopg2 driver, which is not installed, so they are rewritten.
POSTGRES_URL_PREFIXES = ("postgres://", "postgresql://")
PSYCOPG_URL_PREFIX = "postgresql+psycopg://"


def normalize_database_url(url: str) -> str:
    """Point a plain PostgreSQL URL at the psycopg 3 driver this project installs.

    Supabase, Render and most other hosts give a URL such as
    ``postgresql://user:pass@host:5432/db``. Other URLs are returned unchanged.
    """
    cleaned = url.strip()
    for prefix in POSTGRES_URL_PREFIXES:
        if cleaned.startswith(prefix):
            return PSYCOPG_URL_PREFIX + cleaned[len(prefix):]
    return cleaned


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

    geocoding_enabled: bool = Field(
        default=True,
        description="Look up a new venue's map position from its address (OpenStreetMap Nominatim).",
    )
    chat_limit_window_hours: int = Field(
        default=6,
        ge=1,
        le=72,
        description="Length of the window the chat message limits are counted over, in hours.",
    )
    chat_limit_per_user: int = Field(
        default=50,
        ge=1,
        description="Messages one logged-in attendee may send to the assistant per window. Hosts have no limit.",
    )
    chat_limit_per_guest: int = Field(
        default=20,
        ge=1,
        description="Messages one visitor who is not logged in may send per window, counted by IP address.",
    )
    chat_limit_all_guests: int = Field(
        default=300,
        ge=1,
        description="Messages all visitors who are not logged in may send together per window.",
    )

    max_upload_mb: int = Field(
        default=8,
        ge=1,
        le=50,
        description="Largest image upload accepted, in megabytes.",
    )
    upload_dir: str = Field(
        default="data/uploads",
        description="Folder for uploaded images when Cloudflare R2 is not configured.",
    )
    r2_account_id: str = Field(default="", description="Cloudflare account ID that owns the bucket.")
    r2_access_key_id: str = Field(default="", description="Access key ID of the R2 API token.")
    r2_secret_access_key: str = Field(default="", description="Secret key of the R2 API token.")
    r2_bucket: str = Field(default="", description="Name of the R2 bucket that stores images.")
    r2_public_base_url: str = Field(
        default="",
        description="Public address of the bucket, e.g. https://pub-xxxx.r2.dev or a custom domain.",
    )

    @property
    def r2_is_configured(self) -> bool:
        """True when every Cloudflare R2 setting has a value."""
        return all(
            (
                self.r2_account_id,
                self.r2_access_key_id,
                self.r2_secret_access_key,
                self.r2_bucket,
                self.r2_public_base_url,
            )
        )

    @field_validator("database_url")
    @classmethod
    def use_the_psycopg_driver(cls, value: str) -> str:
        """Accept the ``postgres://`` and ``postgresql://`` URLs that hosts hand out."""
        return normalize_database_url(value)

    @field_validator(
        "r2_account_id",
        "r2_access_key_id",
        "r2_secret_access_key",
        "r2_bucket",
        "r2_public_base_url",
    )
    @classmethod
    def trim_r2_value(cls, value: str) -> str:
        """Remove stray spaces and a trailing slash pasted with a value."""
        return value.strip().rstrip("/")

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
