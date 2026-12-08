"""Authorized HTTP entry points for course-note background jobs."""

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import HTTPException, Query
from fastapi.routing import APIRouter
from starlette import status

from backend.core.celery_app import app
from backend.core.logger import logger
from backend.courses.exceptions import CourseNoteNotFoundError
from backend.database import SessionDep
from backend.processing.exceptions import LectureProcessingRunNotFoundError
from backend.processing.lifecycle import (
    ProcessingConflict,
    request_stop,
    reserve_run,
    task_ids,
)
from backend.processing.models import (
    LectureProcessingInput,
    LectureProcessingStatusRead,
    ProcessingRun,
    ProcessingRunRead,
    ProcessingStage,
    ProcessingStatus,
    ProcessingUpdate,
)
from backend.processing.repository.processing_run_repository import (
    ProcessingRunRepository,
)
from backend.processing.service.processing_service import ProcessingRunService
from backend.processing.tasks import embed_documents, process_lecture_file
from backend.web.courses.dependencies import (
    CourseNoteProcessingServiceDep,
    OwnedCourseNoteDep,
    ReadableCourseNoteDep,
)

router = APIRouter(prefix="/courses/notes/{course_id}/{note_id}", tags=["processing"])


@router.get("/runs", response_model=list[ProcessingRunRead])
async def list_processing_runs(
    note_id: UUID,
    service: CourseNoteProcessingServiceDep,
    _note: ReadableCourseNoteDep,
    order: Literal["newest", "oldest"] = "newest",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    statuses: Annotated[list[ProcessingStatus] | None, Query()] = None,
) -> list[ProcessingRun]:
    return await service.list_runs(note_id, order=order, limit=limit, statuses=statuses)


@router.get("/runs/{run_id}", response_model=ProcessingRunRead)
async def get_processing_run(
    note_id: UUID,
    run_id: UUID,
    service: CourseNoteProcessingServiceDep,
    _note: ReadableCourseNoteDep,
) -> ProcessingRun:
    try:
        return await service.get_run(note_id, run_id)
    except (CourseNoteNotFoundError, LectureProcessingRunNotFoundError) as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/status", response_model=LectureProcessingStatusRead)
async def get_processing_status(
    note_id: UUID,
    service: CourseNoteProcessingServiceDep,
    _note: ReadableCourseNoteDep,
) -> LectureProcessingStatusRead:
    return await service.get_processing_status(note_id)


def _submit(
    session: SessionDep, note: OwnedCourseNoteDep, *, reembed: bool
) -> dict[str, Any]:
    if note.file is None:
        raise HTTPException(404, "This note has no source file.")
    if not reembed and note.file.content_type != "application/pdf":
        raise HTTPException(406, "Only PDF files can be extracted.")
    try:
        run = reserve_run(session, note.id, reembed=reembed)
    except ProcessingConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    payload = LectureProcessingInput(
        course_id=note.course_id, note_id=note.id, file_id=note.file_id
    )
    operation = "reembed" if run.task_type == "lecture_embedding" else "extract"
    task = embed_documents if operation == "reembed" else process_lecture_file
    try:
        task.apply_async(
            args=[payload.model_dump(mode="json"), str(run.id)],
            task_id=str(run.celery_task_id),
        )
    except Exception as exc:
        ProcessingRunService(session, ProcessingRunRepository(session)).update_run(
            run.id,
            ProcessingUpdate(
                status=ProcessingStatus.FAILURE,
                stage=ProcessingStage.VALIDATING,
                error_type=type(exc).__name__,
                error_message="Could not queue this job. Please retry later.",
            ),
        )
        raise HTTPException(503, "Could not queue this job. Please try again.") from exc
    return {
        "course_id": note.course_id,
        "note_id": note.id,
        "task_id": str(run.celery_task_id),
        "run_id": str(run.id),
        "operation": operation,
        "summary": "Re-embedding saved notes"
        if operation == "reembed"
        else "Extracting and embedding lecture",
    }


@router.post("/extract", status_code=status.HTTP_202_ACCEPTED)
@router.post("/process", status_code=status.HTTP_202_ACCEPTED, deprecated=True)
def start_lecture_processing(
    session: SessionDep, note: OwnedCourseNoteDep
) -> dict[str, Any]:
    return _submit(session, note, reembed=False)


@router.post("/reembed", status_code=status.HTTP_202_ACCEPTED)
def start_reembedding(session: SessionDep, note: OwnedCourseNoteDep) -> dict[str, Any]:
    return _submit(session, note, reembed=True)


@router.post(
    "/runs/{run_id}/cancel",
    response_model=LectureProcessingStatusRead,
    status_code=status.HTTP_202_ACCEPTED,
)
async def cancel_processing_run(
    note_id: UUID,
    run_id: UUID,
    session: SessionDep,
    _note: OwnedCourseNoteDep,
    service: CourseNoteProcessingServiceDep,
) -> LectureProcessingStatusRead:
    try:
        run = request_stop(session, note_id, run_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    try:
        app.control.revoke(task_ids(run), terminate=False)
    except Exception:
        # The durable database fence is authoritative even if broker reporting fails.
        logger.warning(
            "Could not revoke cancelled tasks: run_id=%s", run_id, exc_info=True
        )
    return await service.get_processing_status(note_id)
