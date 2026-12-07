"""Turns an uploaded picture into a WebP file and hands it to image storage.

Every upload is re-encoded here before it is stored, so the bucket only ever holds
WebP files that this code produced:

    1. the bytes are checked to be a real image of an accepted type
    2. the picture is turned upright using its EXIF orientation
    3. it is shrunk so its longest side is at most 1600 px
    4. it is saved as WebP, without the camera metadata the original carried
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from database.types import utc_now
from observability.logger import get_logger
from services.exceptions import InvalidInputError
from services.storage import ImageStorage

logger = get_logger("services.images")

WEBP_CONTENT_TYPE = "image/webp"
WEBP_QUALITY = 82
MAX_SIDE_PX = 1600
# A picture larger than this is refused before it is decoded, so a tiny file that
# claims an enormous size cannot use up the server's memory.
MAX_PIXELS = 40_000_000
# Pillow reports some phone JPEGs as MPO (a JPEG with a second picture attached).
ACCEPTED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP", "GIF"}
ACCEPTED_FORMATS_TEXT = "JPEG, PNG, WebP or GIF"


@dataclass(frozen=True)
class ProcessedImage:
    """A picture after conversion, ready to be stored."""

    data: bytes
    width: int
    height: int
    content_type: str = WEBP_CONTENT_TYPE

    @property
    def size_bytes(self) -> int:
        return len(self.data)


@dataclass(frozen=True)
class StoredImage:
    """Where a converted picture was stored, plus what the client needs to show it."""

    url: str
    key: str
    width: int
    height: int
    size_bytes: int
    content_type: str


def convert_to_webp(data: bytes, max_bytes: int) -> ProcessedImage:
    """Check an uploaded file and return it as a WebP picture.

    Animated pictures keep their first frame only.

    Raises:
        InvalidInputError: the file is empty, larger than ``max_bytes``, not an image,
            or an image type that is not accepted.
    """
    if not data:
        raise InvalidInputError("The uploaded file is empty.")
    if len(data) > max_bytes:
        limit_mb = max_bytes / (1024 * 1024)
        raise InvalidInputError(f"The image is larger than the {limit_mb:g} MB limit.")

    _check_is_image(data)
    try:
        # verify() leaves the image unusable, so it is opened a second time to read it.
        image = Image.open(BytesIO(data))
        image.seek(0)
        image = ImageOps.exif_transpose(image)
        has_transparency = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
        image = image.convert("RGBA" if has_transparency else "RGB")
        image.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX), Image.Resampling.LANCZOS)

        output = BytesIO()
        # No exif or icc_profile argument is passed, so the WebP carries no metadata.
        image.save(output, format="WEBP", quality=WEBP_QUALITY, method=4)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise InvalidInputError("The image is damaged and could not be read.") from exc

    return ProcessedImage(data=output.getvalue(), width=image.width, height=image.height)


def _check_is_image(data: bytes) -> None:
    """Raise InvalidInputError unless the bytes are an intact image of an accepted type."""
    try:
        with Image.open(BytesIO(data)) as image:
            image_format = image.format
            width, height = image.size
            if image_format in ACCEPTED_FORMATS and width * height <= MAX_PIXELS:
                image.verify()
    except UnidentifiedImageError as exc:
        raise InvalidInputError(
            f"The file is not an image. Upload a {ACCEPTED_FORMATS_TEXT} file."
        ) from exc
    except Image.DecompressionBombError as exc:
        raise InvalidInputError(
            f"The image is too large. Upload one with at most {MAX_PIXELS // 1_000_000} "
            "million pixels."
        ) from exc
    except (OSError, ValueError, SyntaxError) as exc:
        raise InvalidInputError("The image is damaged and could not be read.") from exc

    if image_format not in ACCEPTED_FORMATS:
        raise InvalidInputError(
            f"{image_format} images are not supported. Upload a {ACCEPTED_FORMATS_TEXT} file."
        )
    if width * height > MAX_PIXELS:
        raise InvalidInputError(
            f"The image is too large ({width} x {height} px). "
            f"Upload one with at most {MAX_PIXELS // 1_000_000} million pixels."
        )


def new_image_key(folder: str = "events") -> str:
    """Return a fresh storage key such as ``events/2027/01/3f9a0c…e2.webp``.

    The name is random, never the name the client sent, so an upload cannot
    overwrite another file or choose where it is stored.
    """
    now = utc_now()
    return f"{folder}/{now:%Y}/{now:%m}/{secrets.token_hex(16)}.webp"


def store_event_image(storage: ImageStorage, data: bytes, max_bytes: int) -> StoredImage:
    """Convert an uploaded picture to WebP and save it in the given storage.

    Raises:
        InvalidInputError: the file is not an acceptable image (see ``convert_to_webp``).
        StorageError: the storage service could not save the file.
    """
    image = convert_to_webp(data, max_bytes)
    key = new_image_key()
    url = storage.save(key, image.data, image.content_type)
    logger.info(
        "Stored image %s (%dx%d, %d bytes) in %s storage",
        key, image.width, image.height, image.size_bytes, storage.name,
    )
    return StoredImage(
        url=url,
        key=key,
        width=image.width,
        height=image.height,
        size_bytes=image.size_bytes,
        content_type=image.content_type,
    )
