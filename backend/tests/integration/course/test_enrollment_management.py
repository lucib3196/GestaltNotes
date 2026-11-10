from uuid import uuid4

import pytest

from backend.accounts.exceptions import UserNotFoundError
from backend.accounts.models import UserRole
from backend.courses.exceptions import (
    CourseEnrollmentNotFoundError,
    CourseOwnershipError,
    CoursePermissionError,
)
from backend.courses.models import Course, CourseEnrollment
from backend.courses.service.enrollment_management import EnrollmentManagement


async def test_enroll_and_unenroll_by_id(db_session, make_user, make_course):
    educator = await make_user(role=UserRole.EDUCATOR)
    student = await make_user()
    course = await make_course(educator)
    service = EnrollmentManagement(db_session)

    await service.enroll_student_by_id(educator, student.id, course.id)
    assert await service.get_enrollment(course.id, student.id)

    await service.unenroll_student_by_id(educator, student.id, course.id)
    with pytest.raises(CourseEnrollmentNotFoundError):
        await service.get_enrollment(course.id, student.id)


@pytest.mark.parametrize("method", ["enroll_student", "unenroll_student"])
async def test_owner_requires_educator_role(db_session, make_user, method):
    owner = await make_user()
    student = await make_user()
    course = Course(name="Course", owner_id=owner.id)
    service = EnrollmentManagement(db_session)

    with pytest.raises(CoursePermissionError):
        await getattr(service, method)(owner, student, course)


@pytest.mark.parametrize("method", ["enroll_student_by_id", "unenroll_student_by_id"])
async def test_id_operations_check_ownership_and_user(
    db_session, make_user, make_course, method
):
    owner = await make_user(role=UserRole.EDUCATOR)
    other = await make_user(role=UserRole.EDUCATOR)
    course = await make_course(owner)
    service = EnrollmentManagement(db_session)

    with pytest.raises(CourseOwnershipError):
        await getattr(service, method)(other, uuid4(), course.id)
    with pytest.raises(UserNotFoundError):
        await getattr(service, method)(owner, uuid4(), course.id)


async def test_list_and_summary_include_current_enrollments(
    db_session, make_user, make_course
):
    educator = await make_user(role=UserRole.EDUCATOR)
    active = await make_user()
    inactive = await make_user()
    other = await make_user()
    course = await make_course(educator)
    other_course = await make_course(educator)
    db_session.add_all(
        [
            CourseEnrollment(student_id=active.id, course_id=course.id),
            CourseEnrollment(student_id=inactive.id, course_id=course.id, active=False),
            CourseEnrollment(student_id=other.id, course_id=other_course.id),
        ]
    )
    db_session.flush()
    service = EnrollmentManagement(db_session)

    students = await service.list_students_by_id(educator, course.id)
    summary = await service.get_enrollment_summary_by_id(educator, course.id)
    assert {user.id for user in students} == {active.id, inactive.id}
    assert summary.course_id == course.id
    assert summary.active_students == 1
    assert summary.inactive_students == 1
    assert summary.total_enrollments == 2


@pytest.mark.parametrize("method", ["list_students", "get_enrollment_summary"])
async def test_listing_and_summary_require_educator_owner(
    db_session, make_user, make_course, method
):
    educator = await make_user(role=UserRole.EDUCATOR)
    other = await make_user(role=UserRole.EDUCATOR)
    student = await make_user()
    course = await make_course(educator)
    service = EnrollmentManagement(db_session)

    with pytest.raises(CourseOwnershipError):
        await getattr(service, method)(other, course)
    course.owner_id = student.id
    with pytest.raises(CoursePermissionError):
        await getattr(service, method)(student, course)
