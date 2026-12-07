"""API tests for POST /api/uploads/images and GET /uploads/{key}."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from core.config import get_settings
from models import User, UserRole
from services.storage import (
    CACHE_CONTROL,
    IMAGE_KEY_PATTERN,
    LocalImageStorage,
    R2ImageStorage,
    get_image_storage,
)
from tests.factories import auth_headers, make_user

UPLOAD_URL = "/api/uploads/images"


def png_bytes(size: tuple[int, int] = (640, 360)) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, (20, 90, 160)).save(output, format="PNG")
    return output.getvalue()


def as_file(data: bytes, name: str = "poster.png", content_type: str = "image/png") -> dict:
    """Build the multipart ``file`` field the endpoint expects."""
    return {"file": (name, data, content_type)}


class FakeR2Client:
    """Stands in for the boto3 S3 client."""

    def __init__(self, error: Exception | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._error = error

    def put_object(self, **kwargs: Any) -> None:
        if self._error is not None:
            raise self._error
        self.calls.append(kwargs)


@pytest.fixture()
def upload_dir(tmp_path: Path, client: TestClient) -> Iterator[Path]:
    """Make the API keep uploads in a temporary folder for the length of a test."""
    folder = tmp_path / "uploads"
    client.app.dependency_overrides[get_image_storage] = lambda: LocalImageStorage(folder)
    yield folder
    client.app.dependency_overrides.pop(get_image_storage, None)


@pytest.fixture()
def admin(db_session: Session) -> User:
    user = make_user(db_session, email="admin@example.com", role=UserRole.ADMIN.value)
    db_session.commit()
    return user


@pytest.fixture()
def user(db_session: Session) -> User:
    account = make_user(db_session, email="user@example.com")
    db_session.commit()
    return account


def test_admin_can_upload_an_image(client: TestClient, admin: User, upload_dir: Path) -> None:
    response = client.post(UPLOAD_URL, files=as_file(png_bytes()), headers=auth_headers(admin))

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"url", "key", "width", "height", "size_bytes", "content_type"}
    assert IMAGE_KEY_PATTERN.fullmatch(body["key"])
    assert body["url"] == f"http://testserver/uploads/{body['key']}"
    assert (body["width"], body["height"]) == (640, 360)
    assert body["content_type"] == "image/webp"

    stored = (upload_dir / body["key"]).read_bytes()
    assert body["size_bytes"] == len(stored)
    assert Image.open(BytesIO(stored)).format == "WEBP"


def test_uploaded_image_can_be_read_back_without_logging_in(
    client: TestClient, admin: User, upload_dir: Path
) -> None:
    uploaded = client.post(
        UPLOAD_URL, files=as_file(png_bytes()), headers=auth_headers(admin)
    ).json()

    response = client.get(f"/uploads/{uploaded['key']}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"] == CACHE_CONTROL
    assert Image.open(BytesIO(response.content)).size == (640, 360)


def test_the_client_file_name_is_never_used(
    client: TestClient, admin: User, upload_dir: Path
) -> None:
    files = as_file(png_bytes(), name="../../evil name.php")

    body = client.post(UPLOAD_URL, files=files, headers=auth_headers(admin)).json()

    assert "evil" not in body["key"] and "evil" not in body["url"]
    assert [path.suffix for path in upload_dir.rglob("*") if path.is_file()] == [".webp"]


def test_upload_requires_a_token(client: TestClient, upload_dir: Path) -> None:
    response = client.post(UPLOAD_URL, files=as_file(png_bytes()))

    assert response.status_code == 401
    assert not upload_dir.exists()


def test_a_normal_user_cannot_upload(client: TestClient, user: User, upload_dir: Path) -> None:
    response = client.post(UPLOAD_URL, files=as_file(png_bytes()), headers=auth_headers(user))

    assert response.status_code == 403
    assert not upload_dir.exists()


def test_a_file_that_is_not_an_image_is_refused(
    client: TestClient, admin: User, upload_dir: Path
) -> None:
    files = as_file(b"just some text", name="notes.png")

    response = client.post(UPLOAD_URL, files=files, headers=auth_headers(admin))

    assert response.status_code == 400
    assert "not an image" in response.json()["detail"]
    assert not upload_dir.exists()


def test_a_file_over_the_size_limit_is_refused(
    client: TestClient, admin: User, upload_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    too_big = png_bytes() + b"\0" * (1024 * 1024)

    response = client.post(UPLOAD_URL, files=as_file(too_big), headers=auth_headers(admin))

    assert response.status_code == 400
    assert "1 MB limit" in response.json()["detail"]
    assert not upload_dir.exists()


def test_the_file_field_is_required(client: TestClient, admin: User, upload_dir: Path) -> None:
    response = client.post(UPLOAD_URL, headers=auth_headers(admin))

    assert response.status_code == 422


def test_reading_an_unknown_or_unsafe_key_gives_404(client: TestClient, upload_dir: Path) -> None:
    missing = "events/2027/01/" + "0" * 32 + ".webp"

    assert client.get(f"/uploads/{missing}").status_code == 404
    assert client.get("/uploads/events/2027/01/notes.txt").status_code == 404
    assert client.get("/uploads/%2e%2e/%2e%2e/pyproject.toml").status_code == 404


def test_with_r2_the_public_bucket_url_is_returned(client: TestClient, admin: User) -> None:
    r2_client = FakeR2Client()
    storage = R2ImageStorage(r2_client, bucket="event-images", public_base_url="https://img.example.com")
    client.app.dependency_overrides[get_image_storage] = lambda: storage
    try:
        response = client.post(UPLOAD_URL, files=as_file(png_bytes()), headers=auth_headers(admin))
        local_read = client.get(f"/uploads/{response.json()['key']}")
    finally:
        client.app.dependency_overrides.pop(get_image_storage, None)

    assert response.status_code == 201
    body = response.json()
    assert body["url"] == f"https://img.example.com/{body['key']}"
    assert r2_client.calls[0]["Bucket"] == "event-images"
    assert r2_client.calls[0]["Key"] == body["key"]
    assert r2_client.calls[0]["ContentType"] == "image/webp"
    # R2 serves the file itself, so this API has nothing to return for it.
    assert local_read.status_code == 404


def test_a_storage_failure_gives_502(client: TestClient, admin: User) -> None:
    storage = R2ImageStorage(
        FakeR2Client(error=RuntimeError("secret-internal-detail")),
        bucket="event-images",
        public_base_url="https://img.example.com",
    )
    client.app.dependency_overrides[get_image_storage] = lambda: storage
    try:
        response = client.post(UPLOAD_URL, files=as_file(png_bytes()), headers=auth_headers(admin))
    finally:
        client.app.dependency_overrides.pop(get_image_storage, None)

    assert response.status_code == 502
    assert "secret-internal-detail" not in response.text


def test_uploaded_url_can_be_saved_on_an_event(
    client: TestClient, admin: User, upload_dir: Path, db_session: Session
) -> None:
    from tests.factories import make_venue

    venue = make_venue(db_session)
    db_session.commit()
    uploaded = client.post(
        UPLOAD_URL, files=as_file(png_bytes()), headers=auth_headers(admin)
    ).json()

    created = client.post(
        "/api/events",
        json={
            "title": "Design Meetup",
            "venue_id": venue.id,
            "start_time": "2027-01-15T10:00:00Z",
            "end_time": "2027-01-15T12:00:00Z",
            "capacity": 30,
            "image_url": uploaded["url"],
        },
        headers=auth_headers(admin),
    )

    assert created.status_code == 201
    assert created.json()["image_url"] == uploaded["url"]
