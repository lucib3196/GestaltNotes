from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from authorization import AccessDeniedError

from backend.accounts.models import Role, User, UserRole
from backend.courses.authorization.actions import NoteActions, NotePolicy
from backend.courses.exceptions import CourseNotFoundError
from backend.courses.models import (
    Course,
    CourseContentType,
    CourseEnrollment,
    CourseNote,
)
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo
from backend.shared import Status


@pytest.fixture
def repositories():
    return (
        create_autospec(CourseRepo, instance=True),
        create_autospec(EnrollmentRepo, instance=True),
    )


@pytest.fixture
def actor():
    return User(email="actor@example.com")


@pytest.fixture
def note():
    return CourseNote(
        course_id=uuid4(),
        file_id=uuid4(),
        title="Lecture",
        resource_type=CourseContentType.LECTURE,
        status=Status.PUBLIC,
    )


@pytest.mark.parametrize("action", list(NoteActions))
@pytest.mark.parametrize("owns_course", [False, True])
@pytest.mark.parametrize("status", list(Status))
@pytest.mark.parametrize("enrollment_state", ["missing", "inactive", "active"])
@pytest.mark.parametrize("role", [None, *UserRole])
def test_note_actions_follow_ownership_publication_and_enrollment(
    repositories, actor, note, action, owns_course, status, enrollment_state, role
):
    courses, enrollments = repositories
    actor.roles = [] if role is None else [Role(name=role)]
    courses.get.return_value = Course(
        id=note.course_id,
        name="Mechanics",
        owner_id=actor.id if owns_course else uuid4(),
    )
    note.status = status
    enrollments.get.return_value = (
        None
        if enrollment_state == "missing"
        else CourseEnrollment(
            student_id=actor.id,
            course_id=note.course_id,
            active=enrollment_state == "active",
        )
    )
    policy = NotePolicy(courses, enrollments)
    read_action = action in (NoteActions.VIEW, NoteActions.DOWNLOAD)
    expected = (
        owns_course or (status == Status.PUBLIC and enrollment_state == "active")
        if read_action
        else owns_course
    )

    assert policy.allows(actor, note, action) is expected
    courses.get.assert_called_once_with(note.course_id)
    if read_action and not owns_course and status == Status.PUBLIC:
        enrollments.get.assert_called_once_with(
            student_id=actor.id, course_id=note.course_id
        )
    else:
        enrollments.get.assert_not_called()
    if expected:
        assert policy.require(actor, note, action) is None
    else:
        with pytest.raises(AccessDeniedError):
            policy.require(actor, note, action)


@pytest.mark.parametrize("action", [*NoteActions, "publish"])
def test_missing_course_denies_every_action(repositories, actor, note, action):
    courses, enrollments = repositories
    courses.get.return_value = None
    policy = NotePolicy(courses, enrollments)
    assert policy.allows(actor, note, action) is False
    with pytest.raises(AccessDeniedError):
        policy.require(actor, note, action)
    enrollments.get.assert_not_called()


def test_unknown_action_denied_even_to_enrolled_owner(repositories, actor, note):
    courses, enrollments = repositories
    courses.get.return_value = Course(
        id=note.course_id, name="Mechanics", owner_id=actor.id
    )
    enrollments.get.return_value = CourseEnrollment(
        student_id=actor.id, course_id=note.course_id, active=True
    )
    policy = NotePolicy(courses, enrollments)
    assert policy.allows(actor, note, "publish") is False
    with pytest.raises(AccessDeniedError):
        policy.require(actor, note, "publish")
    enrollments.get.assert_not_called()


@pytest.mark.parametrize("action", [NoteActions.VIEW, NoteActions.DOWNLOAD])
@pytest.mark.parametrize("wrong_identity", ["student", "course", "both"])
def test_read_denies_enrollment_for_another_user_or_course(
    repositories, actor, note, action, wrong_identity
):
    courses, enrollments = repositories
    courses.get.return_value = Course(
        id=note.course_id, name="Mechanics", owner_id=uuid4()
    )
    enrollments.get.return_value = CourseEnrollment(
        student_id=uuid4() if wrong_identity in ("student", "both") else actor.id,
        course_id=uuid4() if wrong_identity in ("course", "both") else note.course_id,
        active=True,
    )
    policy = NotePolicy(courses, enrollments)
    assert policy.allows(actor, note, action) is False
    with pytest.raises(AccessDeniedError):
        policy.require(actor, note, action)


@pytest.mark.parametrize("owns_course", [False, True])
@pytest.mark.parametrize("role", [None, *UserRole])
def test_creation_requires_course_ownership_independent_of_role(
    repositories, actor, owns_course, role
):
    courses, enrollments = repositories
    actor.roles = [] if role is None else [Role(name=role)]
    course = Course(name="Mechanics", owner_id=actor.id if owns_course else uuid4())
    courses.get.return_value = course
    policy = NotePolicy(courses, enrollments)
    if owns_course:
        assert policy.require_create(actor, course.id) is course
    else:
        with pytest.raises(AccessDeniedError):
            policy.require_create(actor, course.id)
    courses.get.assert_called_once_with(course.id)
    enrollments.get.assert_not_called()


def test_creation_in_missing_course_raises_not_found(repositories, actor):
    courses, enrollments = repositories
    courses.get.return_value = None
    with pytest.raises(CourseNotFoundError):
        NotePolicy(courses, enrollments).require_create(actor, uuid4())
    enrollments.get.assert_not_called()
