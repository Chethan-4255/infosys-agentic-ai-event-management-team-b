"""Response schema for image uploads."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class UploadedImage(BaseModel):
    """Response of POST /api/uploads/images."""

    model_config = ConfigDict(from_attributes=True)

    url: str = Field(..., description="Address of the stored image. Send it as an event's image_url.")
    key: str = Field(..., description="Name of the file in storage, e.g. events/2027/01/3f9a….webp.")
    width: int = Field(..., description="Width of the stored image in pixels.")
    height: int = Field(..., description="Height of the stored image in pixels.")
    size_bytes: int = Field(..., description="Size of the stored WebP file.")
    content_type: str = Field(..., description="Always image/webp.")
