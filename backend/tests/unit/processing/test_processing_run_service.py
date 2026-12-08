from datetime import UTC, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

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
from backend.processing.service.processing_service import (
    ACTIVE_STATUSES,
    TERMINAL_STATUSES,
    ProcessingRunService,
)
from tests.unit.processing.fakes import (
    FakeAssociation,
    ProcessingTestLink,
    ProcessingTestTarget,
)


def committed_run(engine, run_id):
    with Session(engine) as observer:
        return observer.get(ProcessingRun, run_id)


def test_run_commits_pending_record_and_target_link(
    service: ProcessingRunService, target, test_engine
):
    run = service.run(target.id, task_type="generic_test")
    with Session(test_engine) as observer:
        saved = observer.get(ProcessingRun, run.id)
        assert saved
        assert saved.status == ProcessingStatus.PENDING
        assert saved.stage == ProcessingStage.VALIDATING
        assert saved.task_type == "generic_test"
        assert saved.celery_task_id != saved.id
        assert observer.get(ProcessingTestLink, run.id).target_id == target.id


def test_missing_target_creates_nothing(service, test_engine):
    with pytest.raises(LookupError, match="retrieve test target"):
        service.run(uuid4(), task_type="generic_test")
    with Session(test_engine) as observer:
        assert observer.exec(select(ProcessingRun)).all() == []
        assert observer.exec(select(ProcessingTestLink)).all() == []


def test_association_failure_rolls_back_run_and_staged_link(
    service, association, target, db_session, test_engine, monkeypatch
):
    link = association.link

    def fail_after_flushing(run_id, target_id):
        link(run_id, target_id)
        db_session.flush()
        raise RuntimeError("association rejected")

    monkeypatch.setattr(association, "link", fail_after_flushing)
    with pytest.raises(RuntimeError, match="association rejected"):
        service.run(target.id, task_type="generic_test")
    with Session(test_engine) as observer:
        assert observer.exec(select(ProcessingRun)).all() == []
        assert observer.exec(select(ProcessingTestLink)).all() == []


def test_foreign_key_failure_rolls_back_pending_run(
    service, association, target, test_engine, monkeypatch
):
    link = association.link
    monkeypatch.setattr(
        association, "link", lambda run_id, _target_id: link(run_id, uuid4())
    )
    with pytest.raises(IntegrityError):
        service.run(target.id, task_type="generic_test")
    with Session(test_engine) as observer:
        assert observer.exec(select(ProcessingRun)).all() == []
        assert observer.exec(select(ProcessingTestLink)).all() == []


@pytest.mark.parametrize(
    "status", ACTIVE_STATUSES, ids=lambda status: status.value.lower()
)
def test_every_active_status_blocks_another_run(service, target, status, test_engine):
    first = service.run(target.id, task_type="generic_test")
    service.update(first.id, ProcessingUpdate(status=status))
    with pytest.raises(ProcessingConflict, match="active run"):
        service.run(target.id, task_type="generic_test")
    with Session(test_engine) as observer:
        assert [record.id for record in observer.exec(select(ProcessingRun)).all()] == [
            first.id
        ]


@pytest.mark.parametrize(
    "status", TERMINAL_STATUSES, ids=lambda status: status.value.lower()
)
def test_terminal_history_allows_a_new_run(service, target, status, test_engine):
    first = service.run(target.id, task_type="first")
    service.update(first.id, ProcessingUpdate(status=status))
    retried = service.run(target.id, task_type="retry")
    assert retried.id != first.id
    assert retried.celery_task_id != first.celery_task_id
    assert committed_run(test_engine, first.id).status == status
    assert committed_run(test_engine, retried.id).status == ProcessingStatus.PENDING


def test_active_run_for_another_target_does_not_block(service, target, db_session):
    first = service.run(target.id, task_type="generic_test")
    other = ProcessingTestTarget()
    db_session.add(other)
    db_session.commit()
    second = service.run(other.id, task_type="generic_test")
    assert first.id != second.id


def test_start_lock_contention_does_not_reserve_run(
    service, target, processing_lock, test_engine
):
    with (
        processing_lock.hold(target.id),
        pytest.raises(ProcessingConflict, match="locked"),
    ):
        service.run(target.id, task_type="generic_test")
    with Session(test_engine) as observer:
        assert observer.exec(select(ProcessingRun)).all() == []


def test_stop_commits_revocation_and_is_idempotent(
    service: ProcessingRunService, target, test_engine
):
    run = service.run(target.id, task_type="generic_test")
    stopped = service.stop(run.id, target_id=target.id)
    requested_at = stopped.cancellation_requested_at
    again = service.stop(run.id, target_id=target.id)
    assert again.status == ProcessingStatus.REVOKED
    assert again.cancellation_requested_at == requested_at
    saved = committed_run(test_engine, run.id)
    assert saved
    assert saved.status == ProcessingStatus.REVOKED
    assert saved.cancellation_requested_at is not None
    with pytest.raises(RunStopped):
        service.require_live(run.id, target.id)


def test_stop_request_persists_during_contention_and_later_confirms(
    service, target, processing_lock, test_engine
):
    run = service.run(target.id, task_type="generic_test")
    with processing_lock.hold(target.id):
        pending = service.stop(run.id, target_id=target.id)
        assert pending.status == ProcessingStatus.PENDING
        assert committed_run(test_engine, run.id).cancellation_requested_at is not None
    stopped = service.stop(run.id, target_id=target.id)
    assert stopped.status == ProcessingStatus.REVOKED


@pytest.mark.parametrize("missing", [False, True], ids=["wrong-target", "missing-run"])
def test_stop_cannot_cancel_unrelated_run(service, target, missing, test_engine):
    run = service.run(target.id, task_type="generic_test")
    with pytest.raises(LookupError, match="not found for this test target"):
        service.stop(
            uuid4() if missing else run.id, target_id=target.id if missing else uuid4()
        )
    assert committed_run(test_engine, run.id).cancellation_requested_at is None


@pytest.mark.parametrize("status", [ProcessingStatus.SUCCESS, ProcessingStatus.FAILURE])
def test_settled_terminal_run_is_unchanged_by_stop(
    service, target, status, test_engine
):
    run = service.run(target.id, task_type="generic_test")
    service.update(run.id, ProcessingUpdate(status=status))
    assert service.stop(run.id, target_id=target.id).status == status
    assert committed_run(test_engine, run.id).cancellation_requested_at is None


def test_require_live_checks_association_and_terminal_state(service, target):
    run = service.run(target.id, task_type="generic_test")
    assert service.require_live(run.id, target.id).id == run.id
    with pytest.raises(RunStopped):
        service.require_live(run.id, uuid4())
    with pytest.raises(RunStopped):
        service.require_live(uuid4(), target.id)
    service.update(run.id, ProcessingUpdate(status=ProcessingStatus.FAILURE))
    with pytest.raises(RunStopped):
        service.require_live(run.id, target.id)


def test_update_commits_stage_and_error_fields(service, target, test_engine):
    run = service.run(target.id, task_type="generic_test")
    updated = service.update(
        run.id,
        ProcessingUpdate(
            status=ProcessingStatus.PROGRESS,
            stage=ProcessingStage.INDEXING,
            error_type="Transient",
            error_message="retry later",
            attempt_count=2,
        ),
    )
    saved = committed_run(test_engine, run.id)
    assert saved
    assert updated.stage == saved.stage == ProcessingStage.INDEXING
    assert saved.status == ProcessingStatus.PROGRESS
    assert saved.error_type == "Transient"
    assert saved.error_message == "retry later"
    assert saved.attempt_count == 2
    service.update(run.id, ProcessingUpdate(stage=ProcessingStage.DOWNLOADING))
    preserved = committed_run(test_engine, run.id)
    assert preserved
    assert preserved.stage == ProcessingStage.DOWNLOADING
    assert preserved.status == ProcessingStatus.PROGRESS
    assert preserved.error_type == "Transient"
    assert preserved.error_message == "retry later"
    assert preserved.attempt_count == 2


@pytest.mark.parametrize("status", TERMINAL_STATUSES)
def test_late_update_cannot_reopen_terminal_run(service, target, status, test_engine):
    run = service.run(target.id, task_type="generic_test")
    service.update(run.id, ProcessingUpdate(status=status))
    updated = service.update(
        run.id,
        ProcessingUpdate(
            status=ProcessingStatus.PROGRESS, stage=ProcessingStage.INDEXING
        ),
    )
    assert updated.status == status
    saved = committed_run(test_engine, run.id)
    assert saved
    assert saved.status == status
    assert saved.stage == ProcessingStage.VALIDATING


def test_cancel_request_fences_updates_before_stop_is_confirmed(
    service, target, processing_lock, test_engine
):
    run = service.run(target.id, task_type="generic_test")
    with processing_lock.hold(target.id):
        service.stop(run.id, target_id=target.id)
        updated = service.update(
            run.id,
            ProcessingUpdate(
                status=ProcessingStatus.SUCCESS, stage=ProcessingStage.INDEXING
            ),
        )
        assert updated.status == ProcessingStatus.PENDING
        assert updated.cancellation_requested_at is not None
    saved = committed_run(test_engine, run.id)
    assert saved.stage == ProcessingStage.VALIDATING
    assert saved.status == ProcessingStatus.PENDING


def test_stale_session_refreshes_cancellation_and_cannot_overwrite_it(
    service, target, db_session, test_engine
):
    cached = service.run(target.id, task_type="generic_test")
    with Session(test_engine, expire_on_commit=False) as other:
        other_service = ProcessingRunService(
            other, ProcessingRunRepository(other), FakeAssociation(other)
        )
        other_service.stop(cached.id, target_id=target.id)
    assert cached.status == ProcessingStatus.PENDING
    with pytest.raises(RunStopped):
        service.require_live(cached.id, target.id)
    updated = service.update(
        cached.id, ProcessingUpdate(status=ProcessingStatus.SUCCESS)
    )
    assert updated.status == ProcessingStatus.REVOKED
    assert committed_run(test_engine, cached.id).status == ProcessingStatus.REVOKED


def test_missing_update_rolls_back_without_creating_record(service, test_engine):
    with pytest.raises(LookupError, match="not found"):
        service.update(uuid4(), ProcessingUpdate(status=ProcessingStatus.SUCCESS))
    with Session(test_engine) as observer:
        assert observer.exec(select(ProcessingRun)).all() == []


def test_write_scope_commits_deadline_then_clears_after_success(
    service, target, test_engine, frozen_time
):
    run = service.run(target.id, task_type="generic_test")
    deadline = frozen_time.value + timedelta(minutes=1)
    with service.write_scope(run.id, target_id=target.id, safe_after=deadline):
        saved = committed_run(test_engine, run.id)
        assert saved is not None
        assert saved.write_safe_after.replace(tzinfo=UTC) == deadline
    saved = committed_run(test_engine, run.id)
    assert saved.write_safe_after is None
    assert saved.status == ProcessingStatus.PENDING


@pytest.mark.parametrize("exception", [RuntimeError, KeyboardInterrupt])
def test_uncertain_write_retains_committed_marker_and_blocks_repeat_delivery(
    service, target, test_engine, frozen_time, exception
):
    run = service.run(target.id, task_type="generic_test")
    deadline = frozen_time.value + timedelta(minutes=1)
    with (
        pytest.raises(exception, match="uncertain"),
        service.write_scope(run.id, target_id=target.id, safe_after=deadline),
    ):
        raise exception("uncertain")
    assert committed_run(test_engine, run.id).write_safe_after is not None
    with (
        pytest.raises(ProcessingConflict, match="previous write"),
        service.write_scope(run.id, target_id=target.id, safe_after=deadline),
    ):
        pytest.fail("A repeated delivery must not enter the write body")


def test_write_scope_does_not_own_caller_body_transaction(
    service, target, db_session, test_engine, frozen_time
):
    run = service.run(target.id, task_type="generic_test")
    with (
        pytest.raises(RuntimeError, match="body failed"),
        service.write_scope(
            run.id,
            target_id=target.id,
            safe_after=frozen_time.value + timedelta(minutes=1),
        ),
    ):
        target.label = "uncommitted"
        db_session.add(target)
        db_session.flush()
        raise RuntimeError("body failed")
    assert db_session.in_transaction()
    with Session(test_engine) as observer:
        assert observer.get(ProcessingTestTarget, target.id).label == "original"
    db_session.rollback()
    assert committed_run(test_engine, run.id).write_safe_after is not None


@pytest.mark.parametrize("case", ["naive", "past", "present"])
def test_invalid_deadline_never_enters_write_body(
    service, target, test_engine, frozen_time, case
):
    run = service.run(target.id, task_type="generic_test")
    deadline = {
        "naive": (frozen_time.value + timedelta(minutes=1)).replace(tzinfo=None),
        "past": frozen_time.value - timedelta(seconds=1),
        "present": frozen_time.value,
    }[case]
    with (
        pytest.raises(ValueError, match=r"timezone|future"),
        service.write_scope(run.id, target_id=target.id, safe_after=deadline),
    ):
        pytest.fail("An invalid deadline must not enter the write body")
    assert committed_run(test_engine, run.id).write_safe_after is None


@pytest.mark.parametrize("minutes", [-480, 330])
def test_write_scope_accepts_future_deadline_with_offset(
    service, target, test_engine, frozen_time, minutes
):
    run = service.run(target.id, task_type="generic_test")
    deadline = (frozen_time.value + timedelta(minutes=1)).astimezone(
        timezone(timedelta(minutes=minutes))
    )
    with service.write_scope(run.id, target_id=target.id, safe_after=deadline):
        assert committed_run(test_engine, run.id).write_safe_after is not None  # type: ignore
    assert committed_run(test_engine, run.id).write_safe_after is None # type: ignore


def test_naive_database_deadline_is_interpreted_as_utc(
    service, target, db_session, test_engine, frozen_time
):
    run = service.run(target.id, task_type="generic_test")
    run.write_safe_after = (frozen_time.value + timedelta(minutes=1)).replace(
        tzinfo=None
    )
    db_session.add(run)
    db_session.commit()
    saved = committed_run(test_engine, run.id)
    assert saved.write_safe_after.tzinfo is None
    assert service.write_unresolved(saved)
    frozen_time.value += timedelta(minutes=2)
    assert not service.write_unresolved(saved)


def test_pending_stop_clears_finished_write_then_confirms(
    service, target, test_engine, frozen_time
):
    run = service.run(target.id, task_type="generic_test")
    with service.write_scope(
        run.id, target_id=target.id, safe_after=frozen_time.value + timedelta(minutes=1)
    ):
        with Session(test_engine, expire_on_commit=False) as other:
            stopper = ProcessingRunService(
                other, ProcessingRunRepository(other), FakeAssociation(other)
            )
            pending = stopper.stop(run.id, target_id=target.id)
            assert pending.status == ProcessingStatus.PENDING
            assert pending.cancellation_requested_at is not None
        assert committed_run(test_engine, run.id).cancellation_requested_at is not None
    saved = committed_run(test_engine, run.id)
    assert saved
    assert saved.write_safe_after is None
    assert saved.cancellation_requested_at is not None
    assert saved.status == ProcessingStatus.PENDING
    assert service.stop(run.id, target_id=target.id).status == ProcessingStatus.REVOKED


def test_uncertain_stop_waits_for_deadline_before_confirmation(
    service, target, frozen_time
):
    run = service.run(target.id, task_type="generic_test")
    with (
        pytest.raises(RuntimeError),
        service.write_scope(
            run.id,
            target_id=target.id,
            safe_after=frozen_time.value + timedelta(minutes=1),
        ),
    ):
        raise RuntimeError("uncertain")
    assert service.stop(run.id, target_id=target.id).status == ProcessingStatus.PENDING
    frozen_time.value += timedelta(minutes=2)
    assert service.stop(run.id, target_id=target.id).status == ProcessingStatus.REVOKED


def test_run_rejects_latest_deadline_changed_in_another_session(
    service, target, db_session, test_engine, frozen_time
):
    cached = service.run(target.id, task_type="generic_test")
    service.update(cached.id, ProcessingUpdate(status=ProcessingStatus.FAILURE))
    assert cached.write_safe_after is None
    with Session(test_engine, expire_on_commit=False) as other:
        changed = other.get(ProcessingRun, cached.id)
        assert changed
        changed.write_safe_after = frozen_time.value + timedelta(minutes=1)
        other.add(changed)
        other.commit()
    with pytest.raises(ProcessingConflict, match="still being resolved"):
        service.run(target.id, task_type="retry")


def test_active_lookup_happens_inside_target_lock(
    service, target, association, processing_lock, monkeypatch
):
    get_active = association.get_active

    def lookup_while_locked(target_id):
        assert target_id in processing_lock.held
        return get_active(target_id)

    monkeypatch.setattr(association, "get_active", lookup_while_locked)
    service.run(target.id, task_type="generic_test")


@pytest.mark.parametrize("minutes", [-480, 330])
@pytest.mark.parametrize("future", [False, True])
def test_in_memory_deadline_offsets_are_compared_as_instants(
    frozen_time, minutes, future
):
    deadline = (frozen_time.value + timedelta(minutes=1 if future else -1)).astimezone(
        timezone(timedelta(minutes=minutes))
    )
    run = ProcessingRun(
        celery_task_id=uuid4(),
        task_type="generic_test",
        status=ProcessingStatus.PENDING,
        stage=ProcessingStage.VALIDATING,
        write_safe_after=deadline,
    )
    assert ProcessingRunService.write_unresolved(run) is future
