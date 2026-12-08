"""Database-backed target contract unrelated to lecture processing."""

from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel, col, select

from backend.processing.models import ProcessingRun
from backend.processing.repository.run_association_repository import (
    RunAssociationRepository,
)
from backend.processing.service.processing_service import ACTIVE_STATUSES


class ProcessingTestTarget(SQLModel, table=True):
    __tablename__ = "processing_test_target"  # type: ignore
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    label: str = "original"


class ProcessingTestLink(SQLModel, table=True):
    __tablename__ = "processing_test_link"  # type: ignore
    run_id: UUID = Field(primary_key=True, foreign_key="processing_run.id")
    target_id: UUID = Field(foreign_key="processing_test_target.id")


class FakeAssociation(RunAssociationRepository[ProcessingTestTarget]):
    """A test target contract backed by actual rows and foreign keys."""

    @property
    def name(self):
        return "test target"

    def get_target(self, target_id):
        return self._session.get(ProcessingTestTarget, target_id)

    def link(self, run_id, target_id):
        link = ProcessingTestLink(run_id=run_id, target_id=target_id)
        self._session.add(link)
        return link

    def get_association(self, run_id, target_id):
        return self._session.exec(
            select(ProcessingTestLink).where(
                ProcessingTestLink.run_id == run_id,
                ProcessingTestLink.target_id == target_id,
            )
        ).one_or_none()

    def _runs(self, target_id):
        return (
            select(ProcessingRun)
            .join(ProcessingTestLink)
            .where(ProcessingTestLink.target_id == target_id)
        )

    def get_by_run_id(self, run_id):
        return self._session.exec(
            select(ProcessingRun)
            .join(ProcessingTestLink)
            .where(ProcessingRun.id == run_id)
        ).one_or_none()

    def get_latest(self, target_id):
        # The contract permits cached records; the service must not assume freshness.
        return self._session.exec(
            self._runs(target_id)
            .order_by(
                col(ProcessingRun.created_at).desc(), col(ProcessingRun.id).desc()
            )
            .limit(1)
        ).first()

    def get_active(self, target_id):
        return self._session.exec(
            self._runs(target_id).where(col(ProcessingRun.status).in_(ACTIVE_STATUSES))
        ).first()
