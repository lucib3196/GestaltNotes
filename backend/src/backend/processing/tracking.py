from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

from celery import Task
from celery.exceptions import Ignore, Reject, Retry

from backend.core.logger import logger
from backend.database.config import open_session

from .lifecycle import confirm_stop, require_live_run
from .models import (
    LectureProcessingRun,
    ProcessingStage,
    ProcessingStatus,
    ProcessingUpdate,
)
from .resources import processing_run_scope


def update_run(
    run_id: UUID,
    status: ProcessingStatus,
    stage: ProcessingStage,
    *,
    exc: Exception | None = None,
) -> None:
    """Record an interruption without replacing the original exception."""
    try:
        with processing_run_scope() as service:
            service.update_run(
                run_id,
                ProcessingUpdate(
                    status=status,
                    stage=stage,
                    error_type=type(exc).__name__ if exc else None,
                    error_message=(
                        f"Processing failed during {stage.value}" if exc else None
                    ),
                ),
            )
    except Exception:
        logger.exception(
            "Could not record processing interruption: run_id=%s status=%s",
            run_id,
            status,
        )


def publish_progress(
    task: Task,
    run_id: UUID,
    state: ProcessingStatus,
    stage: ProcessingStage,
) -> None:
    """Publish progress without failing the task if reporting is unavailable."""
    try:
        task.update_state(
            state=state,
            meta={"run_id": str(run_id), "stage": stage.value},
        )
    except Exception:
        logger.warning(
            "Could not publish processing progress: run_id=%s task_id=%s stage=%s",
            run_id,
            task.request.id,
            stage.value,
            exc_info=True,
        )


def check_run(run_id: UUID) -> None:
    with open_session() as session:
        association = session.get(LectureProcessingRun, run_id)
        if association is None:
            from .lifecycle import RunStopped

            raise RunStopped()
        confirm_stop(session, association.note_id, run_id)
        require_live_run(session, run_id, association.note_id)


@contextmanager
def processing_state(
    *,
    task: Task,
    run_id: UUID,
    stage: ProcessingStage,
    final_stage: bool = False,
) -> Generator[None]:

    check_run(run_id)
    update_run(run_id, status=ProcessingStatus.PROGRESS, stage=stage)
    publish_progress(task, run_id, ProcessingStatus.PROGRESS, stage)
    try:
        yield

        check_run(run_id)
        if final_stage:
            update_run(run_id, status=ProcessingStatus.SUCCESS, stage=stage)

    except (Ignore, Reject):
        raise

    except Retry:
        update_run(run_id, status=ProcessingStatus.RETRY, stage=stage)

        raise

    except Exception as exc:
        update_run(run_id, status=ProcessingStatus.FAILURE, stage=stage, exc=exc)
        raise
