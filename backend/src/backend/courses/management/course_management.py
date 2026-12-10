from uuid import UUID

from authorization import AccessDeniedError
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from backend.accounts.models import User
from backend.core import logger
from backend.courses.authorization.gates import (
    EducatorCourseOwnerGate,
    EducatorGate,
)
from backend.courses.exceptions import (
    CourseCreationError,
    CourseDeletionError,
    CourseNotFoundError,
    CoursePermissionError,
    CourseRetrievalError,
    CourseUpdateError,
)
from backend.courses.models import Course, CourseCreate, CourseDelete, CourseUpdate
from backend.courses.repo.course_repo import CourseRepo


class CourseManagementService:
    """Create and manage courses owned by an educator."""

    def __init__(
        self,
        session: Session,
        course_repo: CourseRepo,
        educator_gate: EducatorGate,
        gate: EducatorCourseOwnerGate,
    ) -> None:
        self._session = session
        self._courses = course_repo
        self._educator = educator_gate
        self._access = gate

    
    async def create(self, data: CourseCreate, educator: User) -> Course:
        self._educator.require_educator(educator)

        try:
            course = Course(
                name=data.name,
                discipline=data.discipline,
                description=data.description,
                owner_id=educator.id,
            )
            await self._courses.create(course)
            self._session.commit()
            return course
        except SQLAlchemyError as exc:
            self._session.rollback()
            message = f"Failed to create course: {exc}"
            logger.error(message)
            raise CourseCreationError(message) from exc

    async def update(
        self,
        course_id: UUID,
        update: CourseUpdate,
        educator: User,
    ) -> Course:
        try:
            course = await self._courses.get(course_id)
            if course is None:
                raise CourseNotFoundError(str(course_id))

            self._access.require_access(educator, course)

            course = await self._courses.update(course, update)
            self._session.commit()
            return course
        except SQLAlchemyError as exc:
            self._session.rollback()
            message = f"Failed to update course: {exc}"
            logger.error(message)
            raise CourseUpdateError(message) from exc

    async def delete(self, course_id: UUID, educator: User) -> CourseDelete:
        try:
            course = await self._courses.get(course_id)
            if course is None:
                raise CourseNotFoundError(str(course_id))

            self._access.require_access(educator, course)

            # TODO: Clean up course notes, stored files, and vectors.
            await self._courses.delete(course_id)
            self._session.commit()
            return CourseDelete(
                success=True,
                info=f"Deleted course {course_id}",
            )
        except SQLAlchemyError as exc:
            self._session.rollback()
            message = f"Failed to delete course: {exc}"
            logger.error(message)
            raise CourseDeletionError(message) from exc

    async def list_owned_courses(self, educator: User) -> list[Course]:
        self._educator.require_educator(educator)

        try:
            statement = select(Course).where(Course.owner_id == educator.id)
            return list(self._session.exec(statement).all())
        except SQLAlchemyError as exc:
            self._session.rollback()
            message = f"Failed to list owned courses: {exc}"
            logger.error(message)
            raise CourseRetrievalError(message) from exc
    async def require_owner(
        self,
        course_id: UUID,
        educator: User,
    ) -> Course:
        course = await self._courses.get(course_id)
        if course is None:
            raise CourseNotFoundError(str(course_id))

        try:
            self._access.require_access(educator, course)
        except AccessDeniedError as exc:
            raise CoursePermissionError(str(exc)) from exc

        return course
