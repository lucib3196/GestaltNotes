from uuid import uuid4

import pytest
from authorization import AccessDeniedError

from backend.accounts.models import User
from backend.courses.authorization.actions import NoteActions, NotePolicy
from backend.courses.models import (
    Course,
    CourseContentType,
    CourseEnrollment,
    CourseNote,
)
from backend.courses.repo.course_notes_repo import CourseNoteRepository
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo
from backend.shared import Status
from backend.storage.models import File


@pytest.fixture
def policy_context(db_session):
    owner = User(email=f"owner-{uuid4().hex}@example.com")
    student = User(email=f"student-{uuid4().hex}@example.com")
    db_session.add_all([owner, student])
    db_session.flush()
    courses = CourseRepo(db_session)
    course = courses.create(Course(name="Mechanics", owner_id=owner.id))
    other_course = courses.create(Course(name="Calculus", owner_id=owner.id))
    file = File(
        owner_id=owner.id,
        original_name="lecture.pdf",
        storage_key=f"tests/{uuid4().hex}/lecture.pdf",
    )
    db_session.add(file)
    db_session.flush()
    note = CourseNoteRepository(db_session).create(
        CourseNote(
            course_id=course.id,
            file_id=file.id,
            title="Lecture",
            resource_type=CourseContentType.LECTURE,
            status=Status.PUBLIC,
        )
    )
    db_session.commit()
    enrollments = EnrollmentRepo(db_session)
    policy = NotePolicy(courses, enrollments)
    return policy, enrollments, owner, student, note, other_course


@pytest.mark.parametrize("action", [NoteActions.VIEW, NoteActions.DOWNLOAD])
@pytest.mark.parametrize(
    "enrollment_state", ["missing", "inactive", "active", "other-user", "other-course"]
)
def test_policy_composes_real_repositories_for_course_specific_reads(
    policy_context, action, enrollment_state
):
    policy, enrollments, owner, student, note, other_course = policy_context
    if enrollment_state != "missing":
        enrollments.create(
            CourseEnrollment(
                student_id=owner.id if enrollment_state == "other-user" else student.id,
                course_id=(
                    other_course.id
                    if enrollment_state == "other-course"
                    else note.course_id
                ),
                active=enrollment_state != "inactive",
            )
        )
    expected = enrollment_state == "active"
    assert policy.allows(student, note, action) is expected
    if expected:
        assert policy.require(student, note, action) is None
    else:
        with pytest.raises(AccessDeniedError):
            policy.require(student, note, action)


@pytest.mark.parametrize("action", [NoteActions.VIEW, NoteActions.DOWNLOAD])
@pytest.mark.parametrize("status", list(Status))
@pytest.mark.parametrize("enrollment_state", ["missing", "inactive", "active"])
def test_owner_can_read_every_status_without_active_enrollment(
    policy_context, action, status, enrollment_state
):
    policy, enrollments, owner, _, note, _ = policy_context
    note.status = status
    if enrollment_state != "missing":
        enrollments.create(
            CourseEnrollment(
                student_id=owner.id,
                course_id=note.course_id,
                active=enrollment_state == "active",
            )
        )
    assert policy.allows(owner, note, action) is True
    assert policy.require(owner, note, action) is None


@pytest.mark.parametrize(
    "action", [NoteActions.EDIT, NoteActions.UPDATE, NoteActions.DELETE]
)
def test_course_owner_controls_mutations_without_enrollment(policy_context, action):
    policy, _, owner, student, note, _ = policy_context
    note.status = Status.DRAFT
    assert policy.require(owner, note, action) is None
    with pytest.raises(AccessDeniedError):
        policy.require(student, note, action)


def test_missing_course_denied_through_real_repository(policy_context):
    policy, _, owner, _, note, _ = policy_context
    missing_note = CourseNote(
        course_id=uuid4(),
        file_id=note.file_id,
        title=note.title,
        resource_type=note.resource_type,
        status=note.status,
    )
    assert policy.allows(owner, missing_note, NoteActions.EDIT) is False
    with pytest.raises(AccessDeniedError):
        policy.require(owner, missing_note, NoteActions.VIEW)
