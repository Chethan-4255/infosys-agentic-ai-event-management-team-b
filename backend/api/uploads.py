"""Image upload endpoints.

    POST /api/uploads/images   ADMIN only. Converts the picture to WebP and stores it.
    GET  /uploads/{key}        Public. Serves images kept on the local disk (development).

Creating an event with a picture takes two requests: upload the picture here, then
send the returned ``url`` as ``image_url`` to POST or PUT /api/events.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse

from api.deps import AdminUser
from core.config import get_settings
from observability.logger import get_logger
from schemas.upload import UploadedImage
from services import image_service
from services.image_service import WEBP_CONTENT_TYPE, StoredImage
from services.storage import (
    CACHE_CONTROL,
    ImageStorage,
    LocalImageStorage,
    StorageError,
    get_image_storage,
)

logger = get_logger("api.uploads")

router = APIRouter(tags=["Uploads"])

Storage = Annotated[ImageStorage, Depends(get_image_storage)]


@router.post(
    "/api/uploads/images",
    response_model=UploadedImage,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "The file is not an accepted image, or it is too large."},
        502: {"description": "The image could not be saved to storage."},
    },
)
def upload_image(
    file: UploadFile, request: Request, _admin: AdminUser, storage: Storage
) -> StoredImage:
    """Store a picture for an event and return its address. ADMIN only.

    Send the file as multipart form data in a field named ``file``. JPEG, PNG, WebP
    and GIF are accepted. The stored copy is always WebP, at most 1600 px on its
    longest side.
    """
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    # One byte more than the limit is enough to know the file is too large,
    # without loading all of a huge upload into memory.
    data = file.file.read(max_bytes + 1)
    try:
        stored = image_service.store_event_image(storage, data, max_bytes)
    except StorageError as exc:
        logger.error("Image upload failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The image could not be saved. Try again in a moment.",
        ) from exc

    if stored.url.startswith("/"):
        # Local storage returns a path on this server. The frontend runs on another
        # address, so it needs the full URL to show the image.
        full_url = f"{str(request.base_url).rstrip('/')}{stored.url}"
        stored = StoredImage(
            url=full_url,
            key=stored.key,
            width=stored.width,
            height=stored.height,
            size_bytes=stored.size_bytes,
            content_type=stored.content_type,
        )
    return stored


@router.get(
    "/uploads/{key:path}",
    response_class=FileResponse,
    responses={404: {"description": "No uploaded image has this name."}},
)
def read_uploaded_image(key: str, storage: Storage) -> FileResponse:
    """Return an image that was saved on the local disk.

    With Cloudflare R2 the images are served by R2 itself, so this always answers 404.
    """
    path = storage.find(key) if isinstance(storage, LocalImageStorage) else None
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
    return FileResponse(
        path, media_type=WEBP_CONTENT_TYPE, headers={"Cache-Control": CACHE_CONTROL}
    )
