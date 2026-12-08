from datetime import timedelta
from uuid import uuid4

import pytest
from sqlmodel import Session

from backend.processing.exceptions import ProcessingConflict
from backend.processing.models import ProcessingRun, ProcessingStatus, ProcessingUpdate
from backend.processing.service.processing_service import (
    ACTIVE_STATUSES,
    TERMINAL_STATUSES,
)
from tests.integration.processing.fakes import ProcessingTestTarget


def test_idle_target_holds_lock_and_prevents_processing_until_exit(
    service, target, processing_lock
):
    with service.idle_target(target.id):
        assert target.id in processing_lock.held
        with pytest.raises(ProcessingConflict, match="locked"):
            service.run(target.id, task_type="generic_test")

    assert target.id not in processing_lock.held
    assert (
        service.run(target.id, task_type="generic_test").status
        == ProcessingStatus.PENDING
    )


def test_idle_target_allows_caller_to_commit_changes(
    service, target, db_session, test_engine
):
    with service.idle_target(target.id):
        target.label = "changed"
        db_session.add(target)
        db_session.commit()

    with Session(test_engine) as observer:
        saved = observer.get(ProcessingTestTarget, target.id)
        assert saved is not None
        assert saved.label == "changed"


def test_idle_target_does_not_commit_caller_changes(
    service, target, db_session, test_engine
):
    with service.idle_target(target.id):
        target.label = "uncommitted"
        db_session.add(target)
        db_session.flush()

    with Session(test_engine) as observer:
        saved = observer.get(ProcessingTestTarget, target.id)
        assert saved is not None
        assert saved.label == "original"
    db_session.rollback()


def test_idle_target_rejects_missing_target_and_releases_lock(service, processing_lock):
    target_id = uuid4()
    with (
        pytest.raises(LookupError, match="test target not found"),
        service.idle_target(target_id),
    ):
        pytest.fail("A missing target must not enter the guarded body")

    assert target_id not in processing_lock.held


@pytest.mark.parametrize(
    "status", ACTIVE_STATUSES, ids=lambda status: status.value.lower()
)
def test_idle_target_rejects_active_run_without_cancelling_it(
    service, target, status, test_engine, processing_lock
):
    run = service.run(target.id, task_type="generic_test")
    service.update(run.id, ProcessingUpdate(status=status))

    with (
        pytest.raises(ProcessingConflict, match="Processing is active"),
        service.idle_target(target.id),
    ):
        pytest.fail("An active run must prevent target mutation")

    assert target.id not in processing_lock.held
    with Session(test_engine) as observer:
        saved = observer.get(ProcessingRun, run.id)
        assert saved is not None
        assert saved.status == status
        assert saved.cancellation_requested_at is None


@pytest.mark.parametrize(
    "status", TERMINAL_STATUSES, ids=lambda status: status.value.lower()
)
def test_idle_target_allows_settled_terminal_history(service, target, status):
    run = service.run(target.id, task_type="generic_test")
    service.update(run.id, ProcessingUpdate(status=status))

    with service.idle_target(target.id):
        assert run.status == status


def test_idle_target_rejects_unresolved_write(
    service, target, db_session, frozen_time, processing_lock
):
    run = service.run(target.id, task_type="generic_test")
    service.update(run.id, ProcessingUpdate(status=ProcessingStatus.FAILURE))
    run.write_safe_after = frozen_time.value + timedelta(minutes=1)
    db_session.add(run)
    db_session.commit()

    with (
        pytest.raises(ProcessingConflict, match="still being resolved"),
        service.idle_target(target.id),
    ):
        pytest.fail("An unresolved write must prevent target mutation")

    assert target.id not in processing_lock.held


def test_idle_target_allows_expired_write_deadline(
    service, target, db_session, frozen_time
):
    run = service.run(target.id, task_type="generic_test")
    service.update(run.id, ProcessingUpdate(status=ProcessingStatus.FAILURE))
    run.write_safe_after = frozen_time.value - timedelta(seconds=1)
    db_session.add(run)
    db_session.commit()

    with service.idle_target(target.id):
        assert run.write_safe_after is not None


def test_idle_target_refreshes_deadline_changed_by_another_session(
    service, target, test_engine, frozen_time
):
    cached = service.run(target.id, task_type="generic_test")
    service.update(cached.id, ProcessingUpdate(status=ProcessingStatus.FAILURE))
    with Session(test_engine) as writer:
        changed = writer.get(ProcessingRun, cached.id)
        assert changed is not None
        changed.write_safe_after = frozen_time.value + timedelta(minutes=1)
        writer.add(changed)
        writer.commit()

    assert cached.write_safe_after is None
    with (
        pytest.raises(ProcessingConflict, match="still being resolved"),
        service.idle_target(target.id),
    ):
        pytest.fail("A fresh write deadline must prevent target mutation")


def test_idle_target_rejects_contention(service, target, processing_lock):
    with (
        processing_lock.hold(target.id),
        pytest.raises(ProcessingConflict, match="locked"),
        service.idle_target(target.id),
    ):
        pytest.fail("A busy lock must prevent target mutation")


def test_idle_target_does_not_block_other_targets(service, target, db_session):
    other = ProcessingTestTarget()
    db_session.add(other)
    db_session.commit()
    service.run(other.id, task_type="generic_test")

    with service.idle_target(target.id):
        pass


@pytest.mark.parametrize("exception", [RuntimeError, KeyboardInterrupt])
def test_idle_target_releases_lock_but_leaves_rollback_to_caller(
    service, target, db_session, test_engine, processing_lock, exception
):
    with (
        pytest.raises(exception, match="mutation failed"),
        service.idle_target(target.id),
    ):
        target.label = "uncommitted"
        db_session.add(target)
        db_session.flush()
        raise exception("mutation failed")

    assert target.id not in processing_lock.held
    assert db_session.in_transaction()
    with Session(test_engine) as observer:
        saved = observer.get(ProcessingTestTarget, target.id)
        assert saved is not None
        assert saved.label == "original"
    db_session.rollback()
