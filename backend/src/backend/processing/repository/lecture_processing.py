from collections.abc import Sequence
from typing import Literal
from uuid import UUID

from sqlmodel import Session, col, select

from backend.courses.models import CourseNote
from backend.processing.models import (
    LectureProcessingRun,
    ProcessingRun,
    ProcessingStatus,
)
from backend.processing.repository.run_association_repository import (
    RunAssociationRepository,
)


class LectureProcessingRepository(RunAssociationRepository[CourseNote]):
    """Associate processing runs with course notes and query their history."""

    def __init__(self, session: Session) -> None:
        super().__init__(session)

    @property
    def name(self) -> str:
        return "course note"

    def get_target(self, target_id: UUID) -> CourseNote | None:
        return self._session.get(CourseNote, target_id, populate_existing=True)

    def link(self, run_id: UUID, target_id: UUID) -> LectureProcessingRun:
        association = LectureProcessingRun(run_id=run_id, note_id=target_id)
        self._session.add(association)
        return association

    def get_association(
        self, run_id: UUID, target_id: UUID
    ) -> LectureProcessingRun | None:
        statement = (
            select(LectureProcessingRun)
            .where(
                LectureProcessingRun.run_id == run_id,
                LectureProcessingRun.note_id == target_id,
            )
            .execution_options(populate_existing=True)
        )
        return self._session.exec(statement).one_or_none()

    def get_by_run_id(self, run_id: UUID) -> ProcessingRun | None:
        statement = (
            select(ProcessingRun)
            .join(
                LectureProcessingRun,
                col(LectureProcessingRun.run_id) == ProcessingRun.id,
            )
            .where(ProcessingRun.id == run_id)
            .execution_options(populate_existing=True)
        )
        return self._session.exec(statement).one_or_none()

    def get_active(self, target_id: UUID) -> ProcessingRun | None:
        return self.get_latest_active(target_id)

    def get_by_note_and_run(self, note_id: UUID, run_id: UUID) -> ProcessingRun | None:
        """Return the run only if it belongs to the requested note."""
        stmt = (
            select(ProcessingRun)
            .join(
                LectureProcessingRun,
                col(LectureProcessingRun.run_id) == ProcessingRun.id,
            )
            .where(
                LectureProcessingRun.note_id == note_id,
                ProcessingRun.id == run_id,
            )
        )
        return self._session.exec(
            stmt.execution_options(populate_existing=True)
        ).one_or_none()

    def list_by_note(
        self,
        note_id: UUID,
        *,
        order: Literal["newest", "oldest"] = "newest",
        limit: int | None = None,
        statuses: Sequence[ProcessingStatus] | None = None,
    ) -> Sequence[ProcessingRun]:
        """Filter before ordering and limiting; an empty status list matches nothing."""
        if limit is not None and limit < 1:
            raise ValueError("Limit must be at least 1")

        stmt = (
            select(ProcessingRun)
            .join(
                LectureProcessingRun,
                col(LectureProcessingRun.run_id) == ProcessingRun.id,
            )
            .where(LectureProcessingRun.note_id == note_id)
        )
        if statuses is not None:
            stmt = stmt.where(col(ProcessingRun.status).in_(statuses))

        if order == "newest":
            stmt = stmt.order_by(
                col(ProcessingRun.created_at).desc(),
                col(ProcessingRun.id).desc(),
            )
        elif order == "oldest":
            stmt = stmt.order_by(
                col(ProcessingRun.created_at).asc(),
                col(ProcessingRun.id).asc(),
            )
        else:
            raise ValueError(f"Unsupported order: {order}")

        if limit is not None:
            stmt = stmt.limit(limit)
        return self._session.exec(stmt.execution_options(populate_existing=True)).all()

    def get_latest(self, target_id: UUID) -> ProcessingRun | None:
        """Return the most recently created run for the note."""
        runs = self.list_by_note(target_id, limit=1)
        return runs[0] if runs else None

    def get_latest_successful(self, note_id: UUID) -> ProcessingRun | None:
        """Return the newest successful run, even if a later run failed."""
        runs = self.list_by_note(note_id, statuses=[ProcessingStatus.SUCCESS], limit=1)
        return runs[0] if runs else None

    def get_latest_active(self, note_id: UUID) -> ProcessingRun | None:
        """Return the newest pending, running, or retrying run for the note."""
        runs = self.list_by_note(
            note_id,
            statuses=[
                ProcessingStatus.PENDING,
                ProcessingStatus.RECEIVED,
                ProcessingStatus.STARTED,
                ProcessingStatus.PROGRESS,
                ProcessingStatus.RETRY,
            ],
            limit=1,
        )
        return runs[0] if runs else None
