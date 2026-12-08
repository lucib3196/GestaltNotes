from collections.abc import Sequence
from uuid import UUID

from authorization import AccessDeniedError
from backend.courses.exceptions import CourseServiceException
from backend.courses.models import Course, CourseRead
from backend.web.accounts.dependencies import StudentDep
from backend.web.courses.dependencies import EnrolledCourseReadServiceDep
from backend.web.courses.http import course_http_exception
from fastapi import APIRouter, HTTPException
from starlette import status

router = APIRouter(prefix="/student/courses", tags=["student courses"])


@router.get("", response_model=list[CourseRead])
async def list_enrolled_courses(
    student: StudentDep, service: EnrolledCourseReadServiceDep
) -> Sequence[Course]:
    """Return courses in which the current student is actively enrolled."""
    return await service.list_enrolled_courses(student)


@router.get("/{course_id}", response_model=CourseRead)
async def get_enrolled_course(
    course_id: UUID, student: StudentDep, service: EnrolledCourseReadServiceDep
) -> Course:
    """Return an actively enrolled student's course."""
    try:
        return await service.get_course(student, course_id)
    except AccessDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except CourseServiceException as exc:
        raise course_http_exception(exc) from exc
