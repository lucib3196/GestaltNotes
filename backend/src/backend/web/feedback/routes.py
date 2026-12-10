from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from backend.core.pagination import PaginationOptions
from backend.feedback.models import (
    FeedbackCategory,
    FeedbackCreate,
    FeedbackFilters,
    FeedbackRead,
    FeedbackSummary,
)
from backend.storage.schema import FileUpload
from backend.web.accounts.dependencies import AdminDep, CurrentUserDep
from backend.web.storage.dependency import FileServiceDep

from .dependencies import FeedbackListServiceDep, FeedbackServiceDep

router = APIRouter(prefix="/feedback", tags=["feedback"])
admin_router = APIRouter(
    prefix="/admin/feedback",
    tags=["feedback management"],
)

FiltersDep = Annotated[FeedbackFilters, Depends()]
PaginationDep = Annotated[PaginationOptions, Depends()]


@router.post("", response_model=FeedbackRead, status_code=201)
async def create_feedback(
    data: FeedbackCreate,
    service: FeedbackServiceDep,
    user: CurrentUserDep,
) -> FeedbackRead:
    return await service.create(user.id, data)


@router.get("", response_model=list[FeedbackSummary])
async def list_my_feedback(
    service: FeedbackListServiceDep,
    user: CurrentUserDep,
    filters: FiltersDep,
    pagination: PaginationDep,
) -> list[FeedbackSummary]:
    return await service.list_feedback_for_user(user.id, filters, pagination)


@router.get("/{feedback_id}", response_model=FeedbackRead)
async def get_my_feedback(
    feedback_id: UUID,
    service: FeedbackServiceDep,
    user: CurrentUserDep,
) -> FeedbackRead:
    try:
        return await service.get_feedback_by_user(user.id, feedback_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Feedback not found") from exc


@router.delete("/{feedback_id}", status_code=204)
async def delete_my_feedback(
    feedback_id: UUID,
    service: FeedbackServiceDep,
    user: CurrentUserDep,
) -> Response:
    try:
        await service.delete_by_user(user.id, feedback_id)
    except ValueError as exc:
        raise HTTPException(404, "Feedback not found") from exc
    return Response(status_code=204)


@admin_router.get("", response_model=list[FeedbackSummary])
async def list_all_feedback(
    service: FeedbackListServiceDep,
    _admin: AdminDep,
    filters: FiltersDep,
    pagination: PaginationDep,
    created_by: UUID | None = None,
) -> list[FeedbackSummary]:
    return await service.list_feedback(filters, pagination, created_by=created_by)


@admin_router.get("/{feedback_id}", response_model=FeedbackRead)
async def get_feedback(
    feedback_id: UUID,
    service: FeedbackServiceDep,
    _admin: AdminDep,
) -> FeedbackRead:
    try:
        return await service.get_feedback(feedback_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Feedback not found") from exc


@router.post("/with-images", response_model=FeedbackRead, status_code=201)
async def create_feedback_with_images(
    service: FeedbackServiceDep,
    user: CurrentUserDep,
    description: Annotated[str, Form(min_length=1, max_length=10000)],
    category: Annotated[FeedbackCategory, Form()] = FeedbackCategory.OTHER,
    allow_follow_up: Annotated[bool, Form()] = False,
    images: Annotated[list[UploadFile] | None, File()] = None,
) -> FeedbackRead:
    files = images or []
    uploads: list[FileUpload] = []
    max_bytes = 5 * 1024 * 1024
    try:
        if not description.strip():
            raise HTTPException(422, "Description is required")
        if len(files) > 5:
            raise HTTPException(422, "Attach up to 5 images")
        for image in files:
            if image.content_type not in {"image/png", "image/jpeg", "image/webp"}:
                raise HTTPException(422, "Unsupported image type")
            data = await image.read(max_bytes + 1)
            if not data or len(data) > max_bytes:
                raise HTTPException(422, "Images must be between 1 byte and 5 MB")
            uploads.append(
                FileUpload(
                    filename=image.filename or "screenshot",
                    content_type=image.content_type,
                    data=data,
                )
            )
        return await service.create(
            user.id,
            FeedbackCreate(
                category=category,
                description=description.strip(),
                allow_follow_up=allow_follow_up,
            ),
            uploads,
        )
    finally:
        for image in files:
            await image.close()


async def attachment_response(
    feedback: FeedbackRead,
    file_id: UUID,
    files: FileServiceDep,
) -> Response:
    if not any(item.id == file_id for item in feedback.attachments):
        raise HTTPException(404, "Attachment not found")
    file, data = await files.download_file(file_id)
    return Response(
        content=data,
        media_type=file.content_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{feedback_id}/attachments/{file_id}")
async def get_my_attachment(
    feedback_id: UUID,
    file_id: UUID,
    service: FeedbackServiceDep,
    user: CurrentUserDep,
    files: FileServiceDep,
) -> Response:
    feedback = await get_my_feedback(feedback_id, service, user)
    return await attachment_response(feedback, file_id, files)


@admin_router.get("/{feedback_id}/attachments/{file_id}")
async def get_admin_attachment(
    feedback_id: UUID,
    file_id: UUID,
    service: FeedbackServiceDep,
    admin: AdminDep,
    files: FileServiceDep,
) -> Response:
    feedback = await get_feedback(feedback_id, service, admin)
    return await attachment_response(feedback, file_id, files)
