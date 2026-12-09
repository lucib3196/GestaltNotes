from uuid import uuid4

import pytest
import pytest_asyncio
from authorization import AccessDeniedError, RoleAccessDeniedError
from sqlmodel import select

from backend.accounts.exceptions import UserNotFoundError
from backend.accounts.models import UserRole
from backend.courses.authorization.gates import (
    CourseOwnershipGate,
    EducatorCourseOwnerGate,
    EducatorGate,
)
from backend.courses.exceptions import (
    CourseEnrollmentAlreadyExistsError,
    CourseNotFoundError,
)
from backend.courses.management.enrollment_management import EnrollmentManagement
from backend.courses.models import Course, CourseEnrollment
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo


@pytest.fixture
def enrollment_management(db_session):
    return EnrollmentManagement(
        session=db_session,
        course_repo=CourseRepo(db_session),
        enrollment_repo=EnrollmentRepo(db_session),
        gate=EducatorCourseOwnerGate(
            educator=EducatorGate(),
            ownership=CourseOwnershipGate(),
        ),
    )


@pytest_asyncio.fixture
async def owned_course(db_session, make_user):
    owner = await make_user(role=UserRole.EDUCATOR)
    course = Course(name="Mechanics", owner_id=owner.id)
    db_session.add(course)
    db_session.commit()
    return owner, course


async def test_owner_can_enroll_student(
    enrollment_management, owned_course, make_user, db_session
):
    owner, course = owned_course
    student = await make_user(role=UserRole.STUDENT)

    enrollment = await enrollment_management.enroll_student(
        educator=owner,
        student_id=student.id,
        course_id=course.id,
    )

    db_session.refresh(enrollment)
    assert enrollment.student_id == student.id
    assert enrollment.course_id == course.id
    assert enrollment.active is True


async def test_owner_can_unenroll_student(
    enrollment_management, owned_course, make_user, db_session
):
    owner, course = owned_course
    student = await make_user(role=UserRole.STUDENT)
    db_session.add(CourseEnrollment(student_id=student.id, course_id=course.id))
    db_session.commit()

    await enrollment_management.unenroll_student(
        educator=owner,
        student_id=student.id,
        course_id=course.id,
    )

    assert db_session.get(CourseEnrollment, (student.id, course.id)) is None


@pytest.mark.parametrize("operation", ["enroll_student", "unenroll_student"])
@pytest.mark.parametrize(
    ("role", "owns_course", "expected_error"),
    [
        (UserRole.EDUCATOR, False, AccessDeniedError),
        (UserRole.STUDENT, True, RoleAccessDeniedError),
        (UserRole.ADMIN, True, RoleAccessDeniedError),
    ],
    ids=["nonowner-educator", "student-owner", "admin-owner"],
)
async def test_changes_require_educator_ownership(
    enrollment_management,
    owned_course,
    make_user,
    db_session,
    operation,
    role,
    owns_course,
    expected_error,
):
    _, course = owned_course
    actor = await make_user(role=role)
    student = await make_user(role=UserRole.STUDENT)

    if owns_course:
        course.owner_id = actor.id

    if operation == "unenroll_student":
        db_session.add(CourseEnrollment(student_id=student.id, course_id=course.id))

    db_session.commit()
    before = [
        record.model_dump()
        for record in db_session.exec(select(CourseEnrollment)).all()
    ]

    with pytest.raises(expected_error) as denied:
        await getattr(enrollment_management, operation)(
            educator=actor,
            student_id=student.id,
            course_id=course.id,
        )

    assert type(denied.value) is expected_error
    after = [
        record.model_dump()
        for record in db_session.exec(select(CourseEnrollment)).all()
    ]
    assert after == before


@pytest.mark.parametrize("operation", ["enroll_student", "unenroll_student"])
async def test_missing_course_is_rejected(
    enrollment_management, owned_course, make_user, operation
):
    owner, _ = owned_course
    student = await make_user(role=UserRole.STUDENT)
    missing_id = uuid4()

    with pytest.raises(CourseNotFoundError) as missing:
        await getattr(enrollment_management, operation)(
            educator=owner,
            student_id=student.id,
            course_id=missing_id,
        )

    assert missing.value.course_id == str(missing_id)


async def test_cannot_enroll_missing_user(
    enrollment_management, owned_course, db_session
):
    owner, course = owned_course
    missing_id = uuid4()

    with pytest.raises(UserNotFoundError) as missing:
        await enrollment_management.enroll_student(
            educator=owner,
            student_id=missing_id,
            course_id=course.id,
        )

    assert missing.value.user_id == str(missing_id)
    assert db_session.get(CourseEnrollment, (missing_id, course.id)) is None


async def test_duplicate_enrollment_is_rejected(
    enrollment_management, owned_course, make_user, db_session
):
    owner, course = owned_course
    student = await make_user(role=UserRole.STUDENT)

    await enrollment_management.enroll_student(
        educator=owner,
        student_id=student.id,
        course_id=course.id,
    )

    with pytest.raises(CourseEnrollmentAlreadyExistsError):
        await enrollment_management.enroll_student(
            educator=owner,
            student_id=student.id,
            course_id=course.id,
        )

    assert len(db_session.exec(select(CourseEnrollment)).all()) == 1


@pytest.mark.parametrize(
    "student_exists",
    [True, False],
    ids=["existing-user", "missing-user"],
)
async def test_unenrolling_absent_enrollment_is_noop(
    enrollment_management,
    owned_course,
    make_user,
    db_session,
    student_exists,
):
    owner, course = owned_course
    student_id = (
        (await make_user(role=UserRole.STUDENT)).id if student_exists else uuid4()
    )

    for _ in range(2):
        await enrollment_management.unenroll_student(
            educator=owner,
            student_id=student_id,
            course_id=course.id,
        )

    assert db_session.get(CourseEnrollment, (student_id, course.id)) is None
