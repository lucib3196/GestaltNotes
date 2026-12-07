from uuid import UUID

from sqlmodel import Session, select

from backend.adapters import Repository
from backend.processing.models import ProcessingRun, ProcessingUpdate


class ProcessingRunRepository(Repository[ProcessingRun, ProcessingUpdate]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, ProcessingRun)

    def get_by_celery_id(self, celery_task_id: UUID) -> ProcessingRun | None:
        """Retrieve a processing run by its Celery task ID."""
        statement = select(ProcessingRun).where(
            ProcessingRun.celery_task_id == celery_task_id
        )
        return self._session.exec(statement).one_or_none()

    async def require_run(self, run_id: UUID) -> ProcessingRun:
        run = await self.get(run_id)
        if run is None:
            raise LookupError(f"Processing run '{run_id}' not found")
        return run
