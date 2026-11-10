from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, select

from backend.accounts.models import User
from backend.courses.exceptions import CourseNotFoundError
from backend.courses.models import Course, CourseEnrollment, CourseNote
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.service.course_access_gate import CourseAccessGate


class EnrolledCourseReadService:
    """Read course information for actively enrolled users."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._courses = CourseRepo(session)
        self._access = CourseAccessGate(session)

    async def list_enrolled_courses(self, user: User) -> Sequence[Course]:
        """List courses with an active enrollment for this user."""
        stmt = (
            select(Course)
            .join(CourseEnrollment, col(Course.id) == col(CourseEnrollment.course_id))
            .where(
                col(CourseEnrollment.student_id) == user.id,
                col(CourseEnrollment.active).is_(True),
            )
        )
        return self._session.exec(stmt).all()

    async def get_course(self, user: User, course_id: UUID) -> Course:
        course = await self._courses.get(course_id)
        if course is None:
            raise CourseNotFoundError(str(course_id))

        self._require_enrollment(user, course)
        return course

    async def get_course_notes(
        self, user: User, course_id: UUID
    ) -> Sequence[CourseNote]:
        course = await self.get_course(user, course_id)
        return course.notes

    def _require_enrollment(self, user: User, course: Course) -> None:
        self._access.require_access(user, course)
