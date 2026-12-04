"""Validation and storage key rules for announcement images."""

from pathlib import PurePosixPath

ANNOUNCEMENT_IMAGE_PREFIX = "announcements/"
MAX_ANNOUNCEMENT_IMAGES = 5
MAX_ANNOUNCEMENT_IMAGE_BYTES = 5 * 1024 * 1024

IMAGE_EXTENSIONS = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
}


def is_announcement_image_key(storage_key: str) -> bool:
    """Return whether a key is in the announcement-only namespace."""
    return storage_key.lstrip("/").startswith(ANNOUNCEMENT_IMAGE_PREFIX)


def valid_image_signature(content_type: str, data: bytes) -> bool:
    """Require the uploaded image signature to match its declared MIME type."""
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def resolve_image_filename(filename: str | None, content_type: str) -> str:
    """Keep a bounded display name, never using it as an object key."""
    fallback = f"image.{IMAGE_EXTENSIONS[content_type]}"
    name = PurePosixPath((filename or "").replace("\\", "/")).name.strip()
    if not name or name in {".", ".."}:
        return fallback
    return "".join(char for char in name if char.isprintable())[:150] or fallback
