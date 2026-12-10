from uuid import UUID, uuid4

import pytest
from sqlmodel import Session

from backend.processing.models import (
    LectureProcessingRun,
    ProcessingRun,
    ProcessingStage,
    ProcessingStatus,
)


def test_run_lookup_is_scoped_to_note(records):
    repo, (note, other), add = records
    run = add(note, ProcessingStatus.SUCCESS)
    assert repo.get_by_note_and_run(note.id, run.id).id == run.id
    assert repo.get_by_note_and_run(other.id, run.id) is None
    assert repo.get_by_note_and_run(note.id, uuid4()) is None


def test_list_orders_limits_and_excludes_other_notes(records):
    repo, (note, other), add = records
    oldest = add(note, ProcessingStatus.SUCCESS)
    newest = add(note, ProcessingStatus.FAILURE, day=1)
    add(other, ProcessingStatus.SUCCESS, day=2)
    assert [r.id for r in repo.list_by_note(note.id)] == [newest.id, oldest.id]
    assert [r.id for r in repo.list_by_note(note.id, order="oldest", limit=1)] == [
        oldest.id
    ]
    assert repo.get_latest(note.id).id == newest.id


def test_filter_is_applied_before_limit(records):
    repo, (note, _), add = records
    successful = add(note, ProcessingStatus.SUCCESS)
    active = add(note, ProcessingStatus.RETRY, day=1)
    add(note, ProcessingStatus.FAILURE, day=2)
    assert repo.get_latest_successful(note.id).id == successful.id
    assert repo.get_latest_active(note.id).id == active.id
    assert list(repo.list_by_note(note.id, statuses=[])) == []


def test_equal_timestamps_have_stable_id_order(records):
    repo, (note, _), add = records
    low = add(note, ProcessingStatus.STARTED, run_id=UUID(int=1))
    high = add(note, ProcessingStatus.STARTED, run_id=UUID(int=2))
    assert [r.id for r in repo.list_by_note(note.id)] == [high.id, low.id]
    assert [r.id for r in repo.list_by_note(note.id, order="oldest")] == [
        low.id,
        high.id,
    ]
    assert repo.get_latest_active(note.id).id == high.id


@pytest.mark.parametrize(
    "method", ["get_latest", "get_latest_active", "get_latest_successful"]
)
def test_no_matching_run_returns_none(records, method):
    repo, (note, _), _add = records
    assert getattr(repo, method)(note.id) is None


@pytest.mark.parametrize("limit", [0, -1])
def test_invalid_limit_is_rejected(records, limit):
    repo, (note, _), _add = records
    with pytest.raises(ValueError, match="Limit"):
        repo.list_by_note(note.id, limit=limit)


def test_invalid_order_is_rejected(records):
    repo, (note, _), _add = records
    with pytest.raises(ValueError, match="Unsupported order"):
        repo.list_by_note(note.id, order="invalid")


def test_target_and_association_queries_are_scoped(
    lecture_repository, lecture_notes, add_lecture_run
):
    note, other = lecture_notes
    run = add_lecture_run(note, ProcessingStatus.PENDING)
    assert lecture_repository.get_target(note.id).id == note.id
    assert lecture_repository.get_target(uuid4()) is None
    assert lecture_repository.get_association(run.id, note.id).run_id == run.id
    assert lecture_repository.get_association(run.id, other.id) is None
    assert lecture_repository.get_association(uuid4(), note.id) is None
    assert lecture_repository.get_by_run_id(run.id).id == run.id
    assert lecture_repository.get_by_run_id(uuid4()) is None
    assert lecture_repository.name == "course note"


def test_link_is_staged_in_callers_transaction(
    lecture_repository, lecture_notes, db_session, test_engine
):
    run = ProcessingRun(
        celery_task_id=uuid4(),
        task_type="lecture_processing",
        status=ProcessingStatus.PENDING,
        stage=ProcessingStage.VALIDATING,
    )
    db_session.add(run)
    db_session.flush()
    association = lecture_repository.link(run.id, lecture_notes[0].id)
    db_session.flush()
    assert association.run_id == run.id
    with Session(test_engine) as observer:
        assert observer.get(ProcessingRun, run.id) is None
        assert observer.get(LectureProcessingRun, run.id) is None
    db_session.rollback()
    with Session(test_engine) as observer:
        assert observer.get(ProcessingRun, run.id) is None
        assert observer.get(LectureProcessingRun, run.id) is None


def test_unassociated_run_is_not_returned_by_run_lookup(lecture_repository, db_session):
    run = ProcessingRun(
        celery_task_id=uuid4(),
        task_type="generic",
        status=ProcessingStatus.PENDING,
        stage=ProcessingStage.VALIDATING,
    )
    db_session.add(run)
    db_session.commit()
    assert lecture_repository.get_by_run_id(run.id) is None


def test_query_refreshes_cached_run_after_another_session_updates_it(
    lecture_repository, lecture_notes, add_lecture_run, test_engine
):
    note = lecture_notes[0]
    cached = add_lecture_run(note, ProcessingStatus.PENDING)
    with Session(test_engine, expire_on_commit=False) as writer:
        changed = writer.get(ProcessingRun, cached.id)
        changed.status = ProcessingStatus.FAILURE
        changed.stage = ProcessingStage.INDEXING
        writer.add(changed)
        writer.commit()
    assert cached.status == ProcessingStatus.PENDING
    refreshed = lecture_repository.get_by_note_and_run(note.id, cached.id)
    assert refreshed is cached
    assert refreshed.status == ProcessingStatus.FAILURE
    assert lecture_repository.get_active(note.id) is None
    assert lecture_repository.get_latest(note.id).status == ProcessingStatus.FAILURE
