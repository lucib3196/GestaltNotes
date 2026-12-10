from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from backend.accounts.models import User
from backend.courses.models import Course, CourseContentType, CourseNote
from backend.processing.models import ProcessingRun, ProcessingStage
from backend.processing.repository.lecture_processing import LectureProcessingRepository
from backend.processing.repository.processing_run_repository import (
    ProcessingRunRepository,
)
from backend.processing.service.processing_service import ProcessingRunService
from backend.storage.models import File
from tests.integration.processing.fakes import FakeAssociation, ProcessingTestTarget
from tests.support.clock import frozen_time as frozen_time
from tests.support.processing import (
    processing_lock as processing_lock_fixture,
)
from tests.support.processing import (
    test_engine as file_engine_fixture,
)

processing_lock = processing_lock_fixture
test_engine = file_engine_fixture


@pytest.fixture
def lecture_notes(db_session):
    owner = User(email=f"{uuid4().hex}@example.com", username=uuid4().hex)
    db_session.add(owner)
    db_session.flush()
    course = Course(name="Processing test course", owner_id=owner.id)
    db_session.add(course)
    db_session.flush()
    notes = []
    for position in range(2):
        file = File(
            owner_id=owner.id,
            original_name=f"lecture-{position}.pdf",
            storage_key=uuid4().hex,
        )
        db_session.add(file)
        db_session.flush()
        note = CourseNote(
            course_id=course.id,
            file_id=file.id,
            title=f"Lecture {position}",
            resource_type=CourseContentType.LECTURE,
        )
        db_session.add(note)
        db_session.flush()
        notes.append(note)
    db_session.commit()
    return notes


@pytest.fixture
def lecture_repository(db_session):
    return LectureProcessingRepository(db_session)


@pytest.fixture
def lecture_service(db_session, lecture_repository, processing_lock):
    return ProcessingRunService(
        db_session, ProcessingRunRepository(db_session), lecture_repository
    )


@pytest.fixture
def add_lecture_run(db_session, lecture_repository):
    def add(note, status, *, day=0, run_id=None):
        run = ProcessingRun(
            id=run_id or uuid4(),
            celery_task_id=uuid4(),
            task_type="lecture_processing",
            status=status,
            stage=ProcessingStage.INDEXING,
            created_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(days=day),
        )
        db_session.add(run)
        db_session.flush()
        lecture_repository.link(run.id, note.id)
        db_session.commit()
        return run

    return add


@pytest.fixture
def records(lecture_repository, lecture_notes, add_lecture_run):
    return lecture_repository, lecture_notes, add_lecture_run


@pytest.fixture
def target(db_session):
    record = ProcessingTestTarget()
    db_session.add(record)
    db_session.commit()
    return record


@pytest.fixture
def association(db_session):
    return FakeAssociation(db_session)


@pytest.fixture
def service(db_session, association, processing_lock):
    return ProcessingRunService(
        db_session, ProcessingRunRepository(db_session), association
    )
