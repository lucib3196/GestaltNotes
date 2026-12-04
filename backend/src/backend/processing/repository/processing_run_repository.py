from uuid import UUID
from uuid import UUID

from sqlmodel import Session, select

from backend.adapters import Repository
from backend.processing.models import (
    ProcessingRun,
)
from sqlmodel import Session, select




class ProcessingRunRepository(Repository[ProcessingRun, ProcessingRun]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, ProcessingRun)


class ProcessingRunRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_celery_id(self, celery_task_id: UUID) -> ProcessingRun | None:
        """Retrieve a processing run by its Celery task ID."""
        statement = select(ProcessingRun).where(
            ProcessingRun.celery_task_id == celery_task_id
        )
        return self._session.exec(statement).one_or_none()
