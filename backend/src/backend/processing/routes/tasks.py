from typing import Annotated

from celery.result import AsyncResult
from fastapi import Depends
from fastapi.routing import APIRouter

from backend.core.celery_app import app
from backend.database import SessionDep
from backend.processing.models import ProcessingRun, ProcessingStatus, TaskResponse
from backend.processing.repository.processing_run_repository import (
    ProcessingRunRepository,
)


def get_service(session: SessionDep) -> ProcessingRunRepository:
    return ProcessingRunRepository(session)


ServiceDep = Annotated[ProcessingRunRepository, Depends(get_service)]

router = APIRouter(prefix="/tasks", tags=["tasks"])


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
def get_task_details(
    service: ServiceDep, task_id: str
) -> tuple[TaskResponse, ProcessingRun | None]:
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
