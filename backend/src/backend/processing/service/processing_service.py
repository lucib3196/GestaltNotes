from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import Protocol
from uuid import UUID
from typing import Optional
from sqlmodel import Session

from backend.processing.models import ProcessingRun, ProcessingUpdate
from backend.processing.repository.processing_run_repository import (
    ProcessingRunRepository,
)


class RunAssociation(Protocol):
    run_id: UUID


class ProcessingRunService:
    def __init__(self, session: Session, runs: ProcessingRunRepository) -> None:
        self._session = session
        self._runs = runs

    async def create(
        self,
        run: ProcessingRun,
        make_association: Optional[Callable[[UUID], RunAssociation]] = None,
    ):
        with self._commit_or_rollback():
            run = await self._runs.create(run)
            if make_association:
                association = make_association(run.id)
                self._session.add(association)
            self._session.flush()
        return run

    async def get(self, run_id: UUID) -> ProcessingRun | None:
        return await self._runs.get(run_id)

    async def update_run(self, run_id: UUID, update: ProcessingUpdate) -> ProcessingRun:
        with self._commit_or_rollback():
            run = await self._runs.require_run(run_id)
            return await self._runs.update(run, update)

    @contextmanager
    def _commit_or_rollback(self) -> Generator[None]:
        try:
            yield
            self._session.commit()
        except BaseException:
            self._session.rollback()
            raise
