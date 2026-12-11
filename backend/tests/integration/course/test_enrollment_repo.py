from uuid import uuid4

import pytest
from sqlmodel import Session

from backend.accounts.models import User
from backend.courses.exceptions import CourseEnrollmentNotFoundError
from backend.courses.models import Course, CourseEnrollment, CourseEnrollmentUpdate
from backend.courses.repo.enrollment_repo import EnrollmentRepo


@pytest.fixture
def enrollment_context(db_session):
    owner = User(email=f"owner-{uuid4().hex}@example.com")
    student = User(email=f"student-{uuid4().hex}@example.com")
    db_session.add_all([owner, student])
    db_session.flush()
    course = Course(name="Mechanics", owner_id=owner.id)
    other_course = Course(name="Calculus", owner_id=owner.id)
    db_session.add_all([course, other_course])
    db_session.commit()
    return EnrollmentRepo(db_session), student, owner, course, other_course


def test_enrollment_crud_and_lists_use_composite_identity(enrollment_context):
    repository, student, other_student, course, other_course = enrollment_context
    enrollment = repository.create(
        CourseEnrollment(student_id=student.id, course_id=course.id)
    )
    other = repository.create(
        CourseEnrollment(student_id=other_student.id, course_id=other_course.id)
    )
    assert repository.get(student.id, course.id) is enrollment
    assert repository.get(student.id, other_course.id) is None
    assert repository.get(other_student.id, course.id) is None
    assert list(repository.list()) == [enrollment, other]
    assert list(repository.list_by_student(student.id)) == [enrollment]
    assert list(repository.list_by_course(course.id)) == [enrollment]
    assert [user.id for user in repository.list_students(course.id)] == [student.id]

    updated = repository.update_by_id(
        student.id,
        course.id,
        CourseEnrollmentUpdate(
            student_id=student.id, course_id=course.id, active=False
        ),
    )
    assert updated is enrollment
    assert updated.active is False
    repository.delete(student.id, course.id)
    assert repository.get(student.id, course.id) is None
    assert repository.get(other_student.id, other_course.id) is other


@pytest.mark.parametrize("changed_id", ["student", "course"])
def test_enrollment_update_rejects_identity_changes(enrollment_context, changed_id):
    repository, student, _, course, _ = enrollment_context
    enrollment = repository.create(
        CourseEnrollment(student_id=student.id, course_id=course.id)
    )
    with pytest.raises(ValueError, match="Enrollment IDs cannot be changed"):
        repository.update(
            enrollment,
            CourseEnrollmentUpdate(
                student_id=uuid4() if changed_id == "student" else student.id,
                course_id=uuid4() if changed_id == "course" else course.id,
                active=False,
            ),
        )
    assert enrollment.active is True
    assert enrollment.student_id == student.id
    assert enrollment.course_id == course.id


def test_missing_enrollment_update_raises_and_delete_is_noop(enrollment_context):
    repository, student, _, course, _ = enrollment_context
    with pytest.raises(CourseEnrollmentNotFoundError):
        repository.update_by_id(
            student.id,
            course.id,
            CourseEnrollmentUpdate(
                student_id=student.id, course_id=course.id, active=False
            ),
        )
    assert repository.delete(student.id, course.id) is None
    assert repository.get(student.id, course.id) is None


@pytest.mark.parametrize("operation", ["create", "update", "update_by_id", "delete"])
@pytest.mark.parametrize("commit", [False, True], ids=["rollback", "commit"])
def test_enrollment_writes_leave_transaction_to_caller(
    db_session, test_engine, enrollment_context, operation, commit
):
    repository, student, _, course, _ = enrollment_context
    student_id, course_id = student.id, course.id
    enrollment = CourseEnrollment(student_id=student_id, course_id=course_id)
    if operation != "create":
        db_session.add(enrollment)
        db_session.commit()

    if operation == "create":
        repository.create(enrollment)
        assert repository.get(student_id, course_id) is enrollment
    elif operation == "delete":
        repository.delete(student_id, course_id)
        assert repository.get(student_id, course_id) is None
    else:
        update = CourseEnrollmentUpdate(
            student_id=student_id, course_id=course_id, active=False
        )
        if operation == "update":
            repository.update(enrollment, update)
        else:
            repository.update_by_id(student_id, course_id, update)
        assert repository.get(student_id, course_id).active is False

    if commit:
        db_session.commit()
    else:
        db_session.rollback()
    with Session(test_engine) as reader:
        found = EnrollmentRepo(reader).get(student_id, course_id)
        if operation == "create":
            assert (found is not None) == commit
        elif operation == "delete" and commit:
            assert found is None
        else:
            assert found is not None
            assert found.active is (not commit)
