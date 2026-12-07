from celery.result import AsyncResult
from fastapi import UploadFile
from fastapi.routing import APIRouter
from fastapi import Depends
from typing import Annotated
from backend.core.celery_app import app
from backend.processing.models import ProcessingStatus, TaskResponse
from backend.processing.tasks import extract_content
from backend.storage.schema import FileUpload

from backend.database import SessionDep
from backend.processing.service.processing_service import ProcessingRunService
from backend.processing.repository.processing_run_repository import (
    ProcessingRunRepository,
)



def get_service(session: SessionDep) -> ProcessingRunRepository:
    return ProcessingRunRepository(session)


ServiceDep = Annotated[ProcessingRunRepository, Depends(get_service)]

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post(
    "/extract-content",
    response_model=TaskResponse,
    status_code=202,
)
def start_content_extraction(file: UploadFile) -> TaskResponse:
    try:
        upload = FileUpload(
            filename=file.filename or "upload",
            data=file.file.read(),
            content_type=file.content_type,
        )
        task = extract_content.delay(upload.model_dump())
    finally:
        file.file.close()

    return TaskResponse(
        task_id=task.id,
        status=ProcessingStatus.PENDING,
    )


@router.get("/{task_id}", response_model=TaskResponse)
def get_task_status(task_id: str) -> TaskResponse:
    """Inspect a single Celery task for debugging, not lecture-run progress."""
    task = AsyncResult(task_id, app=app)
    state = task.state
    return TaskResponse(
        task_id=task_id,
        status=ProcessingStatus(state),
        result=task.result if state == ProcessingStatus.SUCCESS else None,
        progress=task.info if state == ProcessingStatus.PROGRESS else None,
        error=str(task.result) if state == ProcessingStatus.FAILURE else None,
    )


@router.get(
    "/{task_id}/details",
)
async def get_task_status(service: ServiceDep, task_id: str):
    """Inspect a single Celery task for debugging, not lecture-run progress."""
    task = AsyncResult(task_id, app=app)
    state = task.state
    return TaskResponse(
        task_id=task_id,
        status=ProcessingStatus(state),
        result=task.result if state == ProcessingStatus.SUCCESS else None,
        progress=task.info if state == ProcessingStatus.PROGRESS else None,
        error=str(task.result) if state == ProcessingStatus.FAILURE else None,
    ), service.get_by_celery_id(task_id)
