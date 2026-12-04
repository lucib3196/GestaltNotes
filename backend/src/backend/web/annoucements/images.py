"""Shared download response for access-checked announcement attachments."""

from uuid import UUID

from fastapi import HTTPException
from fastapi.responses import Response
from sqlmodel import Session

from backend.announcements.images import IMAGE_EXTENSIONS, is_announcement_image_key
from backend.announcements.models import AnnouncementImageLink
from backend.storage.exceptions import FileNotFoundError
from backend.storage.services.file_service import FileService


async def announcement_image_response(
    session: Session, files: FileService, announcement_id: UUID, file_id: UUID
) -> Response:
    """Verify the image belongs to an already access-checked announcement."""
    if session.get(AnnouncementImageLink, (announcement_id, file_id)) is None:
        raise HTTPException(404, "Attachment not found")
    try:
        file = await files.get_file(file_id)
        if (
            not is_announcement_image_key(file.storage_key)
            or file.content_type not in IMAGE_EXTENSIONS
        ):
            raise HTTPException(404, "Attachment not found")
        _, data = await files.download_file(file_id)
    except FileNotFoundError as exc:
        raise HTTPException(404, "Attachment not found") from exc
    return Response(
        content=data,
        media_type=file.content_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
