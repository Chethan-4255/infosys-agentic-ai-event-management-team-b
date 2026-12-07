"""Tests for turning uploaded pictures into WebP and for the two storage backends."""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from core.config import Settings
from services.exceptions import InvalidInputError
from services.image_service import (
    MAX_SIDE_PX,
    WEBP_CONTENT_TYPE,
    convert_to_webp,
    new_image_key,
    store_event_image,
)
from services.storage import (
    CACHE_CONTROL,
    IMAGE_KEY_PATTERN,
    LocalImageStorage,
    R2ImageStorage,
    StorageError,
    build_image_storage,
    warn_if_uploads_will_not_last,
)

EIGHT_MB = 8 * 1024 * 1024
RED = (200, 30, 30)
BLUE = (30, 30, 200)


def image_bytes(
    image_format: str = "PNG",
    size: tuple[int, int] = (320, 200),
    mode: str = "RGB",
    color: Any = RED,
    **save_options: Any,
) -> bytes:
    """Build a small picture in memory and return it encoded in the given format."""
    output = BytesIO()
    Image.new(mode, size, color).save(output, format=image_format, **save_options)
    return output.getvalue()


def open_image(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


def close_to(pixel: tuple[int, ...], expected: tuple[int, int, int], tolerance: int = 12) -> bool:
    """WebP is lossy, so colours are compared with a little slack."""
    return all(abs(got - want) <= tolerance for got, want in zip(pixel[:3], expected))


class FakeR2Client:
    """Stands in for the boto3 S3 client and records what would be uploaded."""

    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._error = error

    def put_object(self, **kwargs: Any) -> dict[str, Any]:
        if self._error is not None:
            raise self._error
        self.calls.append(kwargs)
        return {"ETag": '"fake"'}


# --- convert_to_webp ------------------------------------------------------------------


@pytest.mark.parametrize("image_format", ["PNG", "JPEG", "WEBP", "GIF"])
def test_accepted_formats_come_out_as_webp(image_format: str) -> None:
    result = convert_to_webp(image_bytes(image_format), EIGHT_MB)

    converted = open_image(result.data)
    assert converted.format == "WEBP"
    assert result.content_type == WEBP_CONTENT_TYPE
    assert (result.width, result.height) == converted.size == (320, 200)
    assert result.size_bytes == len(result.data)
    assert close_to(converted.convert("RGB").getpixel((10, 10)), RED)


def test_transparency_is_kept() -> None:
    source = image_bytes("PNG", mode="RGBA", color=(0, 120, 255, 0))

    converted = open_image(convert_to_webp(source, EIGHT_MB).data)

    assert converted.mode == "RGBA"
    assert converted.getpixel((5, 5))[3] == 0


def test_large_pictures_are_shrunk_to_the_longest_side_limit() -> None:
    result = convert_to_webp(image_bytes("JPEG", size=(4000, 2000)), EIGHT_MB)

    assert (result.width, result.height) == (MAX_SIDE_PX, MAX_SIDE_PX // 2)
    assert open_image(result.data).size == (MAX_SIDE_PX, MAX_SIDE_PX // 2)


def test_tall_pictures_are_limited_by_their_height() -> None:
    result = convert_to_webp(image_bytes("PNG", size=(1000, 3200)), EIGHT_MB)

    assert (result.width, result.height) == (500, MAX_SIDE_PX)


def test_small_pictures_are_not_enlarged() -> None:
    result = convert_to_webp(image_bytes("PNG", size=(64, 48)), EIGHT_MB)

    assert (result.width, result.height) == (64, 48)


def test_exif_orientation_is_applied_and_metadata_is_dropped() -> None:
    # A wide picture, red on its left half and blue on its right, tagged
    # "rotate 90 degrees clockwise to view" (orientation 6), as a phone held upright does.
    picture = Image.new("RGB", (300, 100), RED)
    picture.paste(BLUE, (150, 0, 300, 100))
    exif = Image.Exif()
    exif[0x0112] = 6
    exif[0x010F] = "Test Camera Maker"
    output = BytesIO()
    picture.save(output, format="JPEG", exif=exif, quality=95)

    result = convert_to_webp(output.getvalue(), EIGHT_MB)

    converted = open_image(result.data)
    assert converted.size == (100, 300)
    upright = converted.convert("RGB")
    assert close_to(upright.getpixel((50, 30)), RED, tolerance=30)
    assert close_to(upright.getpixel((50, 270)), BLUE, tolerance=30)
    assert len(converted.getexif()) == 0
    assert b"Test Camera Maker" not in result.data


def test_animated_pictures_keep_only_the_first_frame() -> None:
    frames = [Image.new("RGB", (120, 80), color) for color in (RED, BLUE, (0, 200, 0))]
    output = BytesIO()
    frames[0].save(output, format="GIF", save_all=True, append_images=frames[1:], duration=100)

    converted = open_image(convert_to_webp(output.getvalue(), EIGHT_MB).data)

    assert getattr(converted, "n_frames", 1) == 1
    assert close_to(converted.convert("RGB").getpixel((10, 10)), RED, tolerance=30)


@pytest.mark.parametrize(
    "data",
    [
        b"this is definitely not a picture",
        b"%PDF-1.7 fake pdf body",
        b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
    ],
)
def test_files_that_are_not_images_are_rejected(data: bytes) -> None:
    with pytest.raises(InvalidInputError, match="not an image"):
        convert_to_webp(data, EIGHT_MB)


def test_an_empty_file_is_rejected() -> None:
    with pytest.raises(InvalidInputError, match="empty"):
        convert_to_webp(b"", EIGHT_MB)


def test_a_cut_off_image_is_rejected() -> None:
    whole = image_bytes("PNG", size=(400, 400))

    with pytest.raises(InvalidInputError, match="damaged"):
        convert_to_webp(whole[: len(whole) // 2], EIGHT_MB)


def test_unsupported_image_types_are_rejected() -> None:
    with pytest.raises(InvalidInputError, match="BMP images are not supported"):
        convert_to_webp(image_bytes("BMP"), EIGHT_MB)


def test_files_over_the_size_limit_are_rejected() -> None:
    data = image_bytes("PNG")

    with pytest.raises(InvalidInputError, match="larger than the 1 MB limit"):
        convert_to_webp(data + b"\0" * (1024 * 1024), 1024 * 1024)


def test_pictures_with_too_many_pixels_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("services.image_service.MAX_PIXELS", 10_000)

    with pytest.raises(InvalidInputError, match="too large"):
        convert_to_webp(image_bytes("PNG", size=(200, 200)), EIGHT_MB)


# --- storage keys ---------------------------------------------------------------------


def test_image_keys_are_random_and_dated() -> None:
    first, second = new_image_key(), new_image_key()

    assert re.fullmatch(r"events/\d{4}/\d{2}/[0-9a-f]{32}\.webp", first)
    assert IMAGE_KEY_PATTERN.fullmatch(first)
    assert first != second


# --- local storage --------------------------------------------------------------------


def test_local_storage_writes_the_file_and_returns_its_path(tmp_path: Path) -> None:
    storage = LocalImageStorage(tmp_path / "uploads")
    key = new_image_key()

    url = storage.save(key, b"webp-bytes", WEBP_CONTENT_TYPE)

    assert url == f"/uploads/{key}"
    assert (tmp_path / "uploads" / key).read_bytes() == b"webp-bytes"
    assert storage.find(key) == tmp_path / "uploads" / key


@pytest.mark.parametrize(
    "key",
    [
        "../secret.txt",
        "events/2027/01/../../../secret.txt",
        "events/2027/01/not-hex.webp",
        "events/2027/01/" + "a" * 32 + ".png",
        "/etc/passwd",
        "",
    ],
)
def test_local_storage_only_finds_keys_it_created(tmp_path: Path, key: str) -> None:
    (tmp_path / "secret.txt").write_text("keep out")
    storage = LocalImageStorage(tmp_path / "uploads")
    storage.save(new_image_key(), b"webp-bytes", WEBP_CONTENT_TYPE)

    assert storage.find(key) is None


def test_local_storage_returns_none_for_a_missing_file(tmp_path: Path) -> None:
    assert LocalImageStorage(tmp_path).find(new_image_key()) is None


# --- Cloudflare R2 storage ------------------------------------------------------------


def test_r2_storage_uploads_to_the_bucket_and_returns_the_public_url() -> None:
    client = FakeR2Client()
    storage = R2ImageStorage(client, bucket="event-images", public_base_url="https://img.example.com/")
    key = "events/2027/01/" + "ab" * 16 + ".webp"

    url = storage.save(key, b"webp-bytes", WEBP_CONTENT_TYPE)

    assert url == f"https://img.example.com/{key}"
    assert client.calls == [
        {
            "Bucket": "event-images",
            "Key": key,
            "Body": b"webp-bytes",
            "ContentType": "image/webp",
            "CacheControl": CACHE_CONTROL,
        }
    ]


def test_r2_storage_reports_a_failed_upload() -> None:
    storage = R2ImageStorage(
        FakeR2Client(error=RuntimeError("connection reset")),
        bucket="event-images",
        public_base_url="https://img.example.com",
    )

    with pytest.raises(StorageError, match="connection reset"):
        storage.save("events/2027/01/x.webp", b"data", WEBP_CONTENT_TYPE)


def test_store_event_image_converts_then_uploads() -> None:
    client = FakeR2Client()
    storage = R2ImageStorage(client, bucket="event-images", public_base_url="https://img.example.com")

    stored = store_event_image(storage, image_bytes("JPEG", size=(800, 600)), EIGHT_MB)

    upload = client.calls[0]
    assert IMAGE_KEY_PATTERN.fullmatch(stored.key)
    assert upload["Key"] == stored.key
    assert upload["ContentType"] == "image/webp"
    assert open_image(upload["Body"]).format == "WEBP"
    assert stored.url == f"https://img.example.com/{stored.key}"
    assert (stored.width, stored.height) == (800, 600)
    assert stored.size_bytes == len(upload["Body"])
    assert stored.content_type == "image/webp"


def test_nothing_is_uploaded_when_the_file_is_rejected() -> None:
    client = FakeR2Client()
    storage = R2ImageStorage(client, bucket="event-images", public_base_url="https://img.example.com")

    with pytest.raises(InvalidInputError):
        store_event_image(storage, b"not a picture", EIGHT_MB)

    assert client.calls == []


# --- choosing a backend ---------------------------------------------------------------

R2_SETTINGS = {
    "r2_account_id": "0123456789abcdef0123456789abcdef",
    "r2_access_key_id": "test-access-key",
    "r2_secret_access_key": "test-secret-key",
    "r2_bucket": "event-images",
    "r2_public_base_url": "https://img.example.com/",
}


def make_settings(**overrides: Any) -> Settings:
    """Build Settings from the given values only, ignoring the environment and .env."""
    blank_r2 = {name: "" for name in R2_SETTINGS}
    return Settings(_env_file=None, **{**blank_r2, **overrides})


def test_local_storage_is_used_when_r2_is_not_configured(tmp_path: Path) -> None:
    storage = build_image_storage(make_settings(upload_dir=str(tmp_path)))

    assert isinstance(storage, LocalImageStorage)
    assert storage.root == tmp_path


def test_local_storage_is_used_when_an_r2_setting_is_missing(tmp_path: Path) -> None:
    incomplete = {**R2_SETTINGS, "r2_secret_access_key": ""}

    storage = build_image_storage(make_settings(upload_dir=str(tmp_path), **incomplete))

    assert isinstance(storage, LocalImageStorage)


def test_r2_storage_is_used_when_every_r2_setting_is_present() -> None:
    settings = make_settings(**R2_SETTINGS)

    storage = build_image_storage(settings)

    assert isinstance(storage, R2ImageStorage)
    assert storage.bucket == "event-images"
    assert storage.public_base_url == "https://img.example.com"
    # Creating the client makes no network call, so its settings can be checked here.
    client = storage._client
    assert client.meta.endpoint_url == (
        "https://0123456789abcdef0123456789abcdef.r2.cloudflarestorage.com"
    )
    assert client.meta.region_name == "auto"


def test_production_without_r2_logs_a_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    messages: list[str] = []
    monkeypatch.setattr(
        "services.storage.logger.warning",
        lambda message, *args: messages.append(message % args),
    )
    production = {"app_env": "production", "jwt_secret_key": "s" * 48}

    assert warn_if_uploads_will_not_last(make_settings(**production)) is True
    assert "R2_BUCKET" in messages[0]

    assert warn_if_uploads_will_not_last(make_settings(**production, **R2_SETTINGS)) is False
    assert warn_if_uploads_will_not_last(make_settings()) is False
    assert len(messages) == 1
