from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import blake2b
from uuid import UUID, uuid4

from sqlalchemy import text, update
from sqlmodel import Session, col

from backend.processing.exceptions import ProcessingConflict, RunStopped
from backend.processing.models import (
    ProcessingRun,
    ProcessingStage,
    ProcessingStatus,
    ProcessingUpdate,
)
from backend.processing.repository.processing_run_repository import (
    ProcessingRunRepository,
)
from backend.processing.repository.run_association_repository import (
    RunAssociationRepository,
)

ACTIVE_STATUSES = (
    ProcessingStatus.PENDING,
    ProcessingStatus.RECEIVED,
    ProcessingStatus.STARTED,
    ProcessingStatus.PROGRESS,
    ProcessingStatus.RETRY,
)
TERMINAL_STATUSES = (
    ProcessingStatus.SUCCESS,
    ProcessingStatus.FAILURE,
    ProcessingStatus.REVOKED,
)


class ProcessingRunService:
    """Manage processing runs and cancellation for one target type.

    Run mutations own commits and rollbacks. Both repositories must use
    the supplied session. The caller owns transactions inside idle_target().
    """

    def __init__(
        self,
        session: Session,
        runs: ProcessingRunRepository,
        association: RunAssociationRepository,
    ) -> None:
        self._session = session
        self._runs = runs
        self._association = association

    # Public operations

    @contextmanager
    def idle_target(self, target_id: UUID) -> Generator[None]:
        """Protect an idle target while the caller modifies it.

        The caller must commit or roll back its changes before leaving the scope.
        """
        with self._lock(target_id):
            if self._association.get_target(target_id) is None:
                raise LookupError(f"{self._association.name} not found")

            if self._association.get_active(target_id) is not None:
                raise ProcessingConflict(
                    "Processing is active. Stop it before modifying this item."
                )

            latest = self._association.get_latest(target_id)
            if latest is not None:
                self._session.refresh(latest)
                if self.write_unresolved(latest):
                    raise ProcessingConflict(
                        "A previous write is still being resolved. Try again later."
                    )

            yield

    def run(self, target_id: UUID, *, task_type: str) -> ProcessingRun:
        with self._lock(target_id):
            try:
                target = self._association.get_target(target_id)
                if target is None:
                    raise LookupError(f"Failed to retrieve {self._association.name}")
                if self._association.get_active(target_id) is not None:
                    raise ProcessingConflict("There is already an active run")
                latest = self._association.get_latest(target_id)
                if latest is not None:
                    self._session.refresh(latest)
                if latest is not None and self.write_unresolved(latest):
                    raise ProcessingConflict(
                        "A previous operation is still being resolved. "
                        "Check status before retrying."
                    )
                run = ProcessingRun(
                    celery_task_id=uuid4(),
                    task_type=task_type,
                    status=ProcessingStatus.PENDING,
                    stage=ProcessingStage.VALIDATING,
                )
                self._session.add(run)
                self._session.flush()
                self._association.link(run.id, target_id)
                self._session.commit()
                self._session.refresh(run)
                return run
            except BaseException:
                self._session.rollback()
                raise

    def update(self, run_id: UUID, update_data: ProcessingUpdate) -> ProcessingRun:
        with self._commit_or_rollback():
            run = self._runs.require_run(run_id)
            # The database checks this condition so a concurrent stop wins.
            statement = (
                update(ProcessingRun)
                .where(
                    col(ProcessingRun.id) == run_id,
                    col(ProcessingRun.status).in_(ACTIVE_STATUSES),
                    col(ProcessingRun.cancellation_requested_at).is_(None),
                )
                .values(**update_data.model_dump(exclude_unset=True))
                .execution_options(synchronize_session=False)
            )
            self._session.execute(statement)
            self._session.flush()
            self._session.refresh(run)
            return run

    def stop(self, run_id: UUID, *, target_id: UUID) -> ProcessingRun:
        """Request cancellation and confirm it when the target is safe to stop."""
        run = self._require_run(run_id, target_id=target_id)
        run = self._request_stop(run)
        return self._confirm_stop(run, target_id=target_id)

    def require_live(self, run_id: UUID, target_id: UUID) -> ProcessingRun:
        try:
            run = self._require_run(run_id, target_id=target_id)
        except LookupError:
            raise RunStopped() from None
        if run.status in TERMINAL_STATUSES or run.cancellation_requested_at is not None:
            raise RunStopped()
        return run

    @contextmanager
    def write_scope(
        self,
        run_id: UUID,
        *,
        target_id: UUID,
        safe_after: datetime,
    ) -> Generator[None]:
        """Protect a write and retain its deadline if completion is uncertain."""
        if safe_after.tzinfo is None or safe_after.utcoffset() is None:
            raise ValueError("safe_after must include a timezone")

        with self._lock(target_id):
            run = self.require_live(run_id, target_id)
            if self.write_unresolved(run):
                raise ProcessingConflict("A previous write is still being resolved.")
            if safe_after <= datetime.now(UTC):
                raise ValueError("safe_after must be in the future")

            with self._commit_or_rollback():
                run.write_safe_after = safe_after
                self._session.add(run)

            yield

            # Cancellation must not prevent clearing a completed write's marker.
            run = self._require_run(run_id, target_id=target_id)
            with self._commit_or_rollback():
                run.write_safe_after = None
                self._session.add(run)

    # Cancellation steps

    def _request_stop(self, run: ProcessingRun) -> ProcessingRun:
        """Persist cancellation intent without waiting for the mutation lock."""
        if self._is_settled(run):
            return run
        if run.cancellation_requested_at is None:
            with self._commit_or_rollback():
                run.cancellation_requested_at = datetime.now(UTC)
                self._session.add(run)
        return run

    def _confirm_stop(self, run: ProcessingRun, *, target_id: UUID) -> ProcessingRun:
        """Confirm cancellation, or return the still-pending stop request."""
        if self._is_settled(run):
            return run
        try:
            with self._lock(target_id):
                self._session.refresh(run)
                if self._is_settled(run):
                    return run
                if (
                    run.cancellation_requested_at is not None
                    and not self.write_unresolved(run)
                ):
                    with self._commit_or_rollback():
                        run.status = ProcessingStatus.REVOKED
                        run.error_type = None
                        run.error_message = None
                        self._session.add(run)
                return run
        except ProcessingConflict:
            self._session.refresh(run)
            return run

    # Record and state helpers

    def _require_run(self, run_id: UUID, *, target_id: UUID) -> ProcessingRun:
        run = self._runs.get(run_id)
        association = self._association.get_association(run_id, target_id)
        if run is None or association is None:
            raise LookupError(
                f"Processing run not found for this {self._association.name}"
            )
        self._session.refresh(run)
        return run

    def _is_settled(self, run: ProcessingRun) -> bool:
        return run.status in TERMINAL_STATUSES and not self.write_unresolved(run)

    @staticmethod
    def write_unresolved(run: ProcessingRun) -> bool:
        deadline = run.write_safe_after
        if deadline is None:
            return False
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=UTC)
        return deadline > datetime.now(UTC)

    # Lock and transaction helpers

    @contextmanager
    def _lock(self, target_id: UUID) -> Generator[None]:
        bind = self._session.get_bind()
        key = int.from_bytes(
            blake2b(target_id.bytes, digest_size=8).digest(), "big", signed=True
        )
        with bind.connect() as connection:  # type: ignore
            acquired_lock = connection.execute(
                text("SELECT pg_try_advisory_lock(:key)"), {"key": key}
            ).scalar()
            if not acquired_lock:
                raise ProcessingConflict(
                    f"An operation on {self._association.name} is still running. "
                    "Check status and try again."
                )
            try:
                yield
            finally:
                connection.execute(
                    text("SELECT pg_advisory_unlock(:key)"), {"key": key}
                )

    @contextmanager
    def _commit_or_rollback(self) -> Generator[None]:
        try:
            yield
            self._session.commit()
        except BaseException:
            self._session.rollback()
            raise
