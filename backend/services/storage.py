"""Where uploaded images are kept: Cloudflare R2, or a local folder for development.

Both backends offer the same ``save`` method, so the rest of the code does not care
which one is in use:

    storage = get_image_storage()
    url = storage.save("events/2027/01/abc.webp", data, "image/webp")

R2 is used when every ``R2_*`` setting has a value. Otherwise files go to the folder
named by ``UPLOAD_DIR`` and the API serves them itself at ``/uploads/...``.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from core.config import Settings, get_settings
from observability.logger import get_logger

logger = get_logger("services.storage")

LOCAL_URL_PREFIX = "/uploads"
# Uploaded images never change (every upload gets a new name), so browsers and
# Cloudflare's cache may keep them for a year.
CACHE_CONTROL = "public, max-age=31536000, immutable"
# The only keys this application creates. Checking the shape also keeps a request
# for /uploads/../something from reaching any other file on disk.
IMAGE_KEY_PATTERN = re.compile(r"^[a-z]+/\d{4}/\d{2}/[0-9a-f]{32}\.webp$")


class StorageError(Exception):
    """The storage service could not save a file."""


class ImageStorage(Protocol):
    """What every storage backend provides."""

    name: str

    def save(self, key: str, data: bytes, content_type: str) -> str:
        """Store the bytes under ``key`` and return the address the file is served from."""
        ...


class LocalImageStorage:
    """Keeps images in a folder on the server. For development and tests.

    Hosts such as Render give each deploy a fresh disk, so files saved here are lost
    on the next deploy. Use R2 for anything that has to last.
    """

    name = "local"

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def save(self, key: str, data: bytes, content_type: str) -> str:
        """Write the file and return its path on this server, e.g. ``/uploads/events/…``."""
        path = self.root / key
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        except OSError as exc:
            raise StorageError(f"Could not write {key} to {self.root}: {exc}") from exc
        return f"{LOCAL_URL_PREFIX}/{key}"

    def find(self, key: str) -> Path | None:
        """Return the stored file for ``key``, or None when there is no such upload."""
        if not IMAGE_KEY_PATTERN.fullmatch(key):
            return None
        path = self.root / key
        return path if path.is_file() else None


class R2ImageStorage:
    """Keeps images in a Cloudflare R2 bucket, through R2's S3-compatible API."""

    name = "r2"

    def __init__(self, client: Any, bucket: str, public_base_url: str) -> None:
        self._client = client
        self.bucket = bucket
        self.public_base_url = public_base_url.rstrip("/")

    def save(self, key: str, data: bytes, content_type: str) -> str:
        """Upload the file and return its public address."""
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl=CACHE_CONTROL,
            )
        except Exception as exc:  # boto3 raises many error types; all mean "not saved".
            raise StorageError(f"Could not upload {key} to R2 bucket {self.bucket}: {exc}") from exc
        return f"{self.public_base_url}/{key}"


def create_r2_client(settings: Settings) -> Any:
    """Build the S3 client that talks to this account's R2 endpoint."""
    # Imported here because boto3 is slow to load and only needed when R2 is in use.
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name="auto",
        config=Config(
            signature_version="s3v4",
            connect_timeout=5,
            read_timeout=30,
            retries={"max_attempts": 3, "mode": "standard"},
            # Newer boto3 versions add a checksum header to every upload by default.
            # R2 only needs it where the S3 API requires one.
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def build_image_storage(settings: Settings) -> ImageStorage:
    """Return R2 storage when it is configured, otherwise the local folder."""
    if settings.r2_is_configured:
        return R2ImageStorage(
            client=create_r2_client(settings),
            bucket=settings.r2_bucket,
            public_base_url=settings.r2_public_base_url,
        )
    return LocalImageStorage(settings.upload_dir)


@lru_cache(maxsize=1)
def get_image_storage() -> ImageStorage:
    """Return the shared storage backend, created on first use."""
    storage = build_image_storage(get_settings())
    logger.info("Image uploads use %s storage", storage.name)
    return storage


def warn_if_uploads_will_not_last(settings: Settings | None = None) -> bool:
    """Log a warning at startup when production would keep uploads on the local disk.

    Returns True when the warning was logged.
    """
    settings = settings or get_settings()
    if settings.app_env != "production" or settings.r2_is_configured:
        return False
    logger.warning(
        "Cloudflare R2 is not configured, so uploaded images are saved to the local "
        "folder '%s'. On Render that folder is emptied on every deploy and restart. "
        "Set R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET and "
        "R2_PUBLIC_BASE_URL to keep uploads.",
        settings.upload_dir,
    )
    return True
