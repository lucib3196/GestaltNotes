from uuid import uuid4

import pytest

from backend.accounts.models import UserRole
from backend.courses.exceptions import (
    CourseEnrollmentAlreadyExistsError,
    CourseEnrollmentNotFoundError,
    CourseOwnershipError,
)


def unique_user_fields(prefix: str) -> dict[str, str]:
    suffix = uuid4().hex
    return {
        "email": f"{prefix}-{suffix}@example.com",
        "username": f"{prefix}-{suffix}",
    }


@pytest.mark.asyncio
async def test_enroll_student(enrollment_service, make_user, make_course):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(educator)

    enrollment = await enrollment_service.enroll_student(educator, student, course)

    assert enrollment.course_id == course.id
    assert enrollment.student_id == student.id
    assert enrollment.active is True


@pytest.mark.asyncio
async def test_enroll_student_rejects_duplicate_enrollment(
    enrollment_service,
    make_user,
    make_course,
):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(educator)
    assert course.id is not None

    await enrollment_service.enroll_student(educator, student, course)

    with pytest.raises(CourseEnrollmentAlreadyExistsError):
        await enrollment_service.enroll_student(educator, student, course)


@pytest.mark.asyncio
async def test_educator_can_enroll_student(
    enrollment_service,
    make_user,
    make_course,
):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(educator)
    assert course.id is not None
    assert student.id is not None

    enrollment = await enrollment_service.enroll_student(educator, student, course)

    assert enrollment.course_id == course.id
    assert enrollment.student_id == student.id


@pytest.mark.asyncio
async def test_non_owner_cannot_enroll_student(
    enrollment_service,
    make_user,
    make_course,
):
    owner = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("owner"),
    )
    other_educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("other-educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(owner)
    assert course.id is not None

    with pytest.raises(CourseOwnershipError):
        await enrollment_service.enroll_student(other_educator, student, course)


@pytest.mark.asyncio
async def test_educator_can_enroll_student_by_id(
    enrollment_service,
    make_user,
    make_course,
):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(educator)
    assert course.id is not None
    assert student.id is not None

    enrollment = await enrollment_service.enroll_student_by_id(
        educator, student.id, course.id
    )

    assert enrollment.course_id == course.id
    assert enrollment.student_id == student.id


@pytest.mark.asyncio
async def test_get_enrollment(enrollment_service, make_user, make_course):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(educator)
    assert course.id is not None
    assert student.id is not None

    created = await enrollment_service.enroll_student(educator, student, course)

    found = await enrollment_service.get_enrollment(course.id, student.id)

    assert found.course_id == created.course_id
    assert found.student_id == created.student_id


@pytest.mark.asyncio
async def test_get_enrollment_raises_when_missing(
    enrollment_service,
    make_user,
    make_course,
):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(educator)
    assert course.id is not None
    assert student.id is not None

    with pytest.raises(CourseEnrollmentNotFoundError):
        await enrollment_service.get_enrollment(course.id, student.id)


@pytest.mark.asyncio
async def test_list_students(enrollment_service, make_user, make_course):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    first_student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("first-student"),
    )
    second_student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("second-student"),
    )
    course = await make_course(educator)
    assert course.id is not None

    await enrollment_service.enroll_student(educator, first_student, course)
    await enrollment_service.enroll_student(educator, second_student, course)

    students = await enrollment_service.list_students(educator, course)

    assert {student.id for student in students} == {
        first_student.id,
        second_student.id,
    }


@pytest.mark.asyncio
async def test_unenroll_student(enrollment_service, make_user, make_course):
    educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(educator)
    assert course.id is not None
    assert student.id is not None

    await enrollment_service.enroll_student(educator, student, course)

    await enrollment_service.unenroll_student(educator, student, course)

    with pytest.raises(CourseEnrollmentNotFoundError):
        await enrollment_service.get_enrollment(course.id, student.id)


@pytest.mark.asyncio
async def test_non_owner_cannot_unenroll_student(
    enrollment_service,
    make_user,
    make_course,
):
    owner = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("owner"),
    )
    other_educator = await make_user(
        role=UserRole.EDUCATOR,
        **unique_user_fields("other-educator"),
    )
    student = await make_user(
        role=UserRole.STUDENT,
        **unique_user_fields("student"),
    )
    course = await make_course(owner)
    assert course.id is not None
    assert student.id is not None

    await enrollment_service.enroll_student(owner, student, course)

    with pytest.raises(CourseOwnershipError):
        await enrollment_service.unenroll_student(other_educator, student, course)
