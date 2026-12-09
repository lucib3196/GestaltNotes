from collections.abc import Sequence
from uuid import UUID

from backend.accounts.models import User
from backend.courses.authorization.gates import CourseEnrollmentGate
from backend.courses.exceptions import CourseNotFoundError
from backend.courses.models import Course
from backend.courses.repo.course_repo import CourseRepo


class StudentCourseService:
    """Read course information through active enrollment."""

    def __init__(
        self,
        course_repo: CourseRepo,
        gate: CourseEnrollmentGate,
    ) -> None:
        self._courses = course_repo
        self._access = gate

    async def get_course(
        self,
        student: User,
        course_id: UUID,
    ) -> Course:
        course = await self._courses.get(course_id)
        if course is None:
            raise CourseNotFoundError(str(course_id))

        await self._access.require_access(student, course)
        return course

    async def list_enrolled_courses(
        self,
        student: User,
    ) -> Sequence[Course]:
        return await self._courses.list_enrolled(student.id)
