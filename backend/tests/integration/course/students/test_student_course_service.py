from uuid import uuid4

import pytest
import pytest_asyncio
from authorization import AccessDeniedError

from backend.accounts.models import UserRole
from backend.courses.authorization.gates import CourseEnrollmentGate
from backend.courses.exceptions import CourseNotFoundError
from backend.courses.models import Course, CourseEnrollment
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo
from backend.courses.students.student_course_service import StudentCourseService


@pytest.fixture
def student_course_service(db_session):
    return StudentCourseService(
        course_repo=CourseRepo(db_session),
        gate=CourseEnrollmentGate(EnrollmentRepo(db_session)),
    )


@pytest_asyncio.fixture
async def student(make_user):
    return await make_user(role=UserRole.STUDENT)


@pytest_asyncio.fixture
async def course(db_session, make_user):
    owner = await make_user(role=UserRole.EDUCATOR)
    record = Course(
        name="Mechanics",
        discipline="Physics",
        description="An introduction to motion.",
        owner_id=owner.id,
    )
    db_session.add(record)
    db_session.commit()
    return record


@pytest_asyncio.fixture
async def active_enrollment(db_session, student, course):
    record = CourseEnrollment(student_id=student.id, course_id=course.id)
    db_session.add(record)
    db_session.commit()
    return record


async def test_actively_enrolled_student_can_get_course(
    student_course_service, student, course, active_enrollment
):
    result = await student_course_service.get_course(student, course.id)

    assert result.id == active_enrollment.course_id
    assert result.owner_id == course.owner_id
    assert result.name == "Mechanics"
    assert result.discipline == "Physics"
    assert result.description == "An introduction to motion."


@pytest.mark.parametrize(
    "enrollment_state",
    ["missing", "inactive", "another-student", "another-course"],
)
async def test_course_details_require_active_enrollment_in_that_course(
    student_course_service,
    student,
    course,
    make_user,
    db_session,
    enrollment_state,
):
    if enrollment_state != "missing":
        enrolled_student = (
            await make_user(role=UserRole.STUDENT)
            if enrollment_state == "another-student"
            else student
        )
        enrolled_course = course
        if enrollment_state == "another-course":
            enrolled_course = Course(name="Other course", owner_id=course.owner_id)
            db_session.add(enrolled_course)
            db_session.flush()
        db_session.add(
            CourseEnrollment(
                student_id=enrolled_student.id,
                course_id=enrolled_course.id,
                active=enrollment_state != "inactive",
            )
        )
        db_session.commit()

    with pytest.raises(AccessDeniedError, match="Active course enrollment required"):
        await student_course_service.get_course(student, course.id)


async def test_missing_course_raises_not_found(student_course_service, student):
    course_id = uuid4()

    with pytest.raises(CourseNotFoundError) as missing:
        await student_course_service.get_course(student, course_id)

    assert missing.value.course_id == str(course_id)


async def test_list_returns_only_students_active_enrolled_courses(
    student_course_service, student, course, make_user, db_session
):
    other_student = await make_user(role=UserRole.STUDENT)
    second_active = Course(name="Second active", owner_id=course.owner_id)
    inactive = Course(name="Inactive", owner_id=course.owner_id)
    another_students = Course(name="Another student's", owner_id=course.owner_id)
    unenrolled = Course(name="Unenrolled", owner_id=course.owner_id)
    db_session.add_all([second_active, inactive, another_students, unenrolled])
    db_session.flush()
    db_session.add_all(
        [
            CourseEnrollment(student_id=student.id, course_id=course.id),
            CourseEnrollment(student_id=student.id, course_id=second_active.id),
            CourseEnrollment(
                student_id=student.id, course_id=inactive.id, active=False
            ),
            CourseEnrollment(
                student_id=other_student.id, course_id=another_students.id
            ),
        ]
    )
    db_session.commit()

    courses = await student_course_service.list_enrolled_courses(student)

    assert {record.id for record in courses} == {course.id, second_active.id}


@pytest.mark.parametrize(
    "has_inactive_enrollment", [False, True], ids=["none", "inactive"]
)
async def test_list_without_active_enrollments_is_empty(
    student_course_service, student, course, db_session, has_inactive_enrollment
):
    if has_inactive_enrollment:
        db_session.add(
            CourseEnrollment(student_id=student.id, course_id=course.id, active=False)
        )
        db_session.commit()

    assert await student_course_service.list_enrolled_courses(student) == []


@pytest.mark.parametrize("change", ["deactivate", "remove"])
async def test_enrollment_changes_revoke_details_and_listing_access(
    student_course_service, student, course, active_enrollment, db_session, change
):
    assert (await student_course_service.get_course(student, course.id)).id == course.id
    assert {
        record.id
        for record in await student_course_service.list_enrolled_courses(student)
    } == {course.id}

    if change == "deactivate":
        active_enrollment.active = False
    else:
        db_session.delete(active_enrollment)
    db_session.commit()

    with pytest.raises(AccessDeniedError, match="Active course enrollment required"):
        await student_course_service.get_course(student, course.id)
    assert await student_course_service.list_enrolled_courses(student) == []
