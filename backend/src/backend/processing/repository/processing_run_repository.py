from uuid import UUID

from sqlmodel import Session, select

from backend.processing.models import ProcessingRun, ProcessingUpdate


class ProcessingRunRepository:
    """Synchronous run persistence within a caller-owned transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, record: ProcessingRun) -> ProcessingRun:
        self._session.add(record)
        self._session.flush()
        self._session.refresh(record)
        return record

    def get(self, run_id: UUID) -> ProcessingRun | None:
        return self._session.get(ProcessingRun, run_id)

    def require_run(self, run_id: UUID) -> ProcessingRun:
        run = self.get(run_id)
        if run is None:
            raise LookupError(f"Processing run '{run_id}' not found")
        return run

    def update(self, record: ProcessingRun, update: ProcessingUpdate) -> ProcessingRun:
        record.sqlmodel_update(update.model_dump(exclude_unset=True))
        self._session.add(record)
        self._session.flush()
        self._session.refresh(record)
        return record

    def get_by_celery_id(self, celery_task_id: UUID) -> ProcessingRun | None:
        statement = select(ProcessingRun).where(
            ProcessingRun.celery_task_id == celery_task_id
        )
        return self._session.exec(statement).one_or_none()
