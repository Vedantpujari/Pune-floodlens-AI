"""Object storage and privacy-preserving image sanitization service."""

from __future__ import annotations

import hashlib
import io
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import get_settings
from app.services.image_features import compute_color_histogram, compute_dhash

ALLOWED_FORMATS = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "WEBP": ("image/webp", "webp"),
}


@dataclass
class StoredImageResult:
    storage_key: str
    content_type: str
    file_size_bytes: int
    sha256_hash: str
    width: int
    height: int
    exif_stripped: bool
    phash: str
    color_histogram: list[float]


def _storage_root() -> Path:
    settings = get_settings()
    root = Path(settings.upload_storage_dir)
    if not root.is_absolute():
        backend_root = Path(__file__).resolve().parents[2]
        root = (backend_root / root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_and_store_image(
    raw_bytes: bytes,
    report_id: uuid.UUID,
) -> StoredImageResult:
    """Validate image bytes, strip EXIF/privacy metadata, and write to object storage."""
    settings = get_settings()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {settings.max_upload_mb} MB.",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                    detail="Unsupported image format. Allowed formats: JPEG, PNG, WEBP.",
                )
            content_type, ext = ALLOWED_FORMATS[fmt]

            # Apply orientation before stripping EXIF so photos render upright
            transposed = ImageOps.exif_transpose(img)
            if fmt == "JPEG" and transposed.mode not in ("RGB", "L"):
                transposed = transposed.convert("RGB")
            elif fmt in ("PNG", "WEBP") and transposed.mode == "P":
                transposed = transposed.convert("RGBA")

            width, height = transposed.size
            if width > 4096 or height > 4096:
                transposed.thumbnail((4096, 4096), Image.Resampling.LANCZOS)
                width, height = transposed.size

            # Create a fresh image buffer without EXIF / GPS / device tags
            out_buf = io.BytesIO()
            save_kwargs = {"quality": 88} if fmt in ("JPEG", "WEBP") else {"optimize": True}
            transposed.save(out_buf, format=fmt, **save_kwargs)
            clean_bytes = out_buf.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is not a valid image.",
        ) from exc

    sha256_hash = hashlib.sha256(clean_bytes).hexdigest()
    phash = compute_dhash(clean_bytes)
    color_histogram = compute_color_histogram(clean_bytes)
    storage_key = f"reports/{report_id}/{uuid.uuid4()}.{ext}"
    target_path = (_storage_root() / storage_key).resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(clean_bytes)

    return StoredImageResult(
        storage_key=storage_key,
        content_type=content_type,
        file_size_bytes=len(clean_bytes),
        sha256_hash=sha256_hash,
        width=width,
        height=height,
        exif_stripped=True,
        phash=phash,
        color_histogram=color_histogram,
    )


def resolve_storage_path(storage_key: str) -> Path:
    """Safely resolve a stored object key inside the storage root."""
    root = _storage_root()
    candidate = (root / storage_key).resolve()
    if root not in candidate.parents and candidate != root:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage key")
    if not candidate.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored media file missing")
    return candidate
