from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlmodel import Session, select

from backend.processing.exceptions import ProcessingConflict, RunStopped
from backend.processing.models import (
    LectureProcessingRun,
    ProcessingRun,
    ProcessingStatus,
    ProcessingUpdate,
)


def test_service_commits_real_note_association(
    lecture_service, lecture_repository, lecture_notes, test_engine
):
    note = lecture_notes[0]
    run = lecture_service.run(note.id, task_type="lecture_processing")
    with Session(test_engine) as observer:
        assert observer.get(ProcessingRun, run.id).status == ProcessingStatus.PENDING
        assert observer.get(LectureProcessingRun, run.id).note_id == note.id
    assert lecture_repository.get_by_run_id(run.id).id == run.id
    assert lecture_repository.get_active(note.id).id == run.id


def test_missing_note_cannot_start_job(lecture_service, test_engine):
    with pytest.raises(LookupError, match="course note"):
        lecture_service.run(uuid4(), task_type="lecture_processing")
    with Session(test_engine) as observer:
        assert observer.exec(select(ProcessingRun)).all() == []
        assert observer.exec(select(LectureProcessingRun)).all() == []


def test_existing_active_note_blocks_only_its_own_target(
    lecture_service, lecture_notes
):
    note, other = lecture_notes
    first = lecture_service.run(note.id, task_type="lecture_processing")
    with pytest.raises(ProcessingConflict, match="active run"):
        lecture_service.run(note.id, task_type="lecture_processing")
    assert lecture_service.run(other.id, task_type="lecture_processing").id != first.id


def test_terminal_history_is_preserved_when_retry_starts(
    lecture_service, lecture_repository, lecture_notes
):
    note = lecture_notes[0]
    failed = lecture_service.run(note.id, task_type="lecture_processing")
    lecture_service.update(failed.id, ProcessingUpdate(status=ProcessingStatus.FAILURE))
    retried = lecture_service.run(note.id, task_type="lecture_embedding")
    assert retried.id != failed.id
    history = lecture_repository.list_by_note(note.id)
    assert {run.id: run.status for run in history} == {
        failed.id: ProcessingStatus.FAILURE,
        retried.id: ProcessingStatus.PENDING,
    }
    assert lecture_repository.get_latest(note.id).id == retried.id


def test_cancellation_is_scoped_and_late_update_is_fenced(
    lecture_service, lecture_notes, test_engine
):
    note, other = lecture_notes
    run = lecture_service.run(note.id, task_type="lecture_processing")
    with pytest.raises(LookupError, match="course note"):
        lecture_service.stop(run.id, target_id=other.id)
    assert (
        lecture_service.stop(run.id, target_id=note.id).status
        == ProcessingStatus.REVOKED
    )
    assert (
        lecture_service.update(
            run.id, ProcessingUpdate(status=ProcessingStatus.SUCCESS)
        ).status
        == ProcessingStatus.REVOKED
    )
    with Session(test_engine) as observer:
        assert observer.get(ProcessingRun, run.id).status == ProcessingStatus.REVOKED
    with pytest.raises(RunStopped):
        lecture_service.require_live(run.id, note.id)


def test_note_association_failure_rolls_back_both_rows(
    lecture_service,
    lecture_repository,
    lecture_notes,
    db_session,
    test_engine,
    monkeypatch,
):
    link = lecture_repository.link

    def fail_after_flushing(run_id, target_id):
        link(run_id, target_id)
        db_session.flush()
        raise RuntimeError("link failed")

    monkeypatch.setattr(lecture_repository, "link", fail_after_flushing)
    with pytest.raises(RuntimeError, match="link failed"):
        lecture_service.run(lecture_notes[0].id, task_type="lecture_processing")
    with Session(test_engine) as observer:
        assert observer.exec(select(ProcessingRun)).all() == []
        assert observer.exec(select(LectureProcessingRun)).all() == []


def test_lecture_repository_refreshes_latest_deadline_before_retry(
    lecture_service, lecture_repository, lecture_notes, test_engine
):
    note = lecture_notes[0]
    cached = lecture_service.run(note.id, task_type="lecture_processing")
    lecture_service.update(cached.id, ProcessingUpdate(status=ProcessingStatus.FAILURE))
    with Session(test_engine, expire_on_commit=False) as writer:
        changed = writer.get(ProcessingRun, cached.id)
        changed.write_safe_after = datetime.now(UTC) + timedelta(minutes=10)
        writer.add(changed)
        writer.commit()
    assert cached.write_safe_after is None
    with pytest.raises(ProcessingConflict, match="still being resolved"):
        lecture_service.run(note.id, task_type="lecture_embedding")
    assert lecture_repository.get_latest(note.id).write_safe_after is not None
