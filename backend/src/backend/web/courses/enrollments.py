from collections.abc import Sequence
from uuid import UUID

from fastapi.routing import APIRouter
from starlette import status

from backend.accounts.exceptions import UserNotFoundError
from backend.accounts.models import User
from backend.courses.exceptions import CourseServiceException
from backend.courses.models import (
    Course,
    CourseEnrollment,
    CourseRead,
)
from backend.courses.management.enrollment_management import EnrollmentSummary
from backend.web.accounts.dependencies import EducatorDep, StudentDep
from backend.web.courses.dependencies import (
    EnrolledCourseReadServiceDep,
    EnrollmentManagementDep,
)
from backend.web.courses.http import course_http_exception

router = APIRouter(prefix="/courses", tags=["course-enrollments"])


@router.post(
    "/{course_id}/enrollments/{student_id}",
    response_model=CourseEnrollment,
    status_code=status.HTTP_201_CREATED,
)
async def enroll_student_by_educator(
    enrollment_service: EnrollmentManagementDep,
    educator: EducatorDep,
    course_id: UUID,
    student_id: UUID,
) -> CourseEnrollment:
    try:
        return await enrollment_service.enroll_student_by_id(
            educator=educator, student_id=student_id, course_id=course_id
        )
    except (CourseServiceException, UserNotFoundError) as e:
        raise course_http_exception(e) from e


@router.delete(
    "/{course_id}/enrollments/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unenroll_student(
    enrollment_service: EnrollmentManagementDep,
    educator: EducatorDep,
    course_id: UUID,
    student_id: UUID,
) -> None:
    try:
        await enrollment_service.unenroll_student_by_id(educator, student_id, course_id)
    except (CourseServiceException, UserNotFoundError) as e:
        raise course_http_exception(e) from e


@router.get("/{course_id}/students", response_model=list[User])
async def list_students(
    enrollment_service: EnrollmentManagementDep,
    educator: EducatorDep,
    course_id: UUID,
) -> list[User]:
    try:
        return list(await enrollment_service.list_students_by_id(educator, course_id))
    except (CourseServiceException, UserNotFoundError) as e:
        raise course_http_exception(e) from e


@router.get("/student/enrollments", response_model=list[CourseRead])
async def list_student_courses(
    service: EnrolledCourseReadServiceDep,
    student: StudentDep,
) -> Sequence[Course]:
    """List courses in which the current student is actively enrolled."""
    return await service.list_enrolled_courses(student)


@router.get(
    "/{course_id}/summary",
    response_model=EnrollmentSummary,
)
async def get_enrollment_summary(
    service: EnrollmentManagementDep,
    educator: EducatorDep,
    course_id: UUID,
) -> EnrollmentSummary:
    try:
        return await service.get_enrollment_summary_by_id(educator, course_id)
    except CourseServiceException as exc:
        raise course_http_exception(exc) from exc
