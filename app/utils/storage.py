"""
File storage utilities for handling uploads.

For development: Uses local filesystem storage.
For production: Configure S3 or Cloudinary via environment variables.
"""

import os
import uuid
from pathlib import Path
from datetime import datetime

from fastapi import UploadFile, HTTPException, status

from app.config import settings

# Allowed image types
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

# Local storage directory (relative to project root)
UPLOAD_DIR = Path("uploads")
BUFFALO_PHOTOS_DIR = UPLOAD_DIR / "buffalo_photos"


def ensure_upload_dirs():
    """Create upload directories if they don't exist."""
    BUFFALO_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)


def get_file_extension(content_type: str) -> str:
    """Get file extension from content type."""
    extensions = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }
    return extensions.get(content_type, ".jpg")


async def validate_image(file: UploadFile) -> bytes:
    """Validate uploaded image file."""
    if not file.content_type or file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"Invalid file type. Allowed types: {', '.join(ALLOWED_IMAGE_TYPES)}",
                "code": "INVALID_FILE_TYPE",
            },
        )

    # Read file content
    content = await file.read()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"File too large. Maximum size: {MAX_FILE_SIZE // 1024 // 1024}MB",
                "code": "FILE_TOO_LARGE",
            },
        )

    # Reset file position for potential re-read
    await file.seek(0)

    return content


async def save_buffalo_photo(file: UploadFile, buffalo_id: uuid.UUID) -> str:
    """
    Save a buffalo photo and return the URL path.

    Args:
        file: The uploaded file
        buffalo_id: The buffalo event ID

    Returns:
        The URL path to access the photo
    """
    ensure_upload_dirs()

    # Validate the image
    content = await validate_image(file)

    # Generate unique filename
    extension = get_file_extension(file.content_type)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{buffalo_id}_{timestamp}{extension}"

    # Save file
    file_path = BUFFALO_PHOTOS_DIR / filename
    with open(file_path, "wb") as f:
        f.write(content)

    # Return the URL path (relative URL for serving)
    return f"/uploads/buffalo_photos/{filename}"


def delete_buffalo_photo(photo_url: str) -> bool:
    """
    Delete a buffalo photo from storage.

    Args:
        photo_url: The URL path of the photo

    Returns:
        True if deleted, False if not found
    """
    if not photo_url:
        return False

    # Extract filename from URL
    filename = photo_url.split("/")[-1]
    file_path = BUFFALO_PHOTOS_DIR / filename

    if file_path.exists():
        file_path.unlink()
        return True

    return False


def get_photo_full_url(photo_url: str | None, base_url: str = "") -> str | None:
    """
    Convert relative photo URL to full URL.

    Args:
        photo_url: The relative URL path
        base_url: The base URL of the server (e.g., http://localhost:8000)

    Returns:
        Full URL or None if no photo
    """
    if not photo_url:
        return None

    if photo_url.startswith("http"):
        return photo_url

    return f"{base_url}{photo_url}"
