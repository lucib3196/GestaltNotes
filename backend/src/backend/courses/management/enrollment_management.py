from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel import Session

from backend.accounts.exceptions import UserNotFoundError
from backend.accounts.models import User
from backend.core import logger
from backend.courses.authorization.gates import EducatorCourseOwnerGate
from backend.courses.exceptions import (
    CourseEnrollmentAlreadyExistsError,
    CourseEnrollmentCreationError,
    CourseEnrollmentDeletionError,
    CourseNotFoundError,
)
from backend.courses.models import CourseEnrollment
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo


class EnrollmentSummary(BaseModel):
    """Counts of current enrollment records for a course."""

    course_id: UUID
    active_students: int
    inactive_students: int
    total_enrollments: int


class EnrollmentManagement:
    """Manage enrollments for an educator who owns the course."""

    def __init__(
        self,
        session: Session,
        course_repo: CourseRepo,
        enrollment_repo: EnrollmentRepo,
        gate: EducatorCourseOwnerGate,
    ) -> None:
        self._session = session
        self._courses = course_repo
        self._enrollments = enrollment_repo
        self._access = gate

    async def enroll_student(
        self,
        *,
        educator: User,
        student_id: UUID,
        course_id: UUID,
    ) -> CourseEnrollment:
        try:
            course = await self._courses.get(course_id)
            if course is None:
                raise CourseNotFoundError(str(course_id))

            self._access.require_access(educator, course)

            if self._session.get(User, student_id) is None:
                raise UserNotFoundError(user_id=str(student_id))

            enrollment = await self._enrollments.create(
                CourseEnrollment(
                    student_id=student_id,
                    course_id=course_id,
                )
            )
            self._session.commit()
            return enrollment
        except SQLAlchemyError as exc:
            self._session.rollback()

            if isinstance(exc, IntegrityError):
                existing = await self._enrollments.get(
                    student_id=student_id,
                    course_id=course_id,
                )
                if existing is not None:
                    raise CourseEnrollmentAlreadyExistsError(
                        f"User '{student_id}' is already enrolled "
                        f"in course '{course_id}'"
                    ) from exc

            message = f"Failed to enroll student: {exc}"
            logger.error(message)
            raise CourseEnrollmentCreationError(message) from exc

    async def unenroll_student(
        self,
        *,
        educator: User,
        student_id: UUID,
        course_id: UUID,
    ) -> None:
        """Remove an enrollment; an absent enrollment is a no-op."""
        try:
            course = await self._courses.get(course_id)
            if course is None:
                raise CourseNotFoundError(str(course_id))

            self._access.require_access(educator, course)

            await self._enrollments.delete(
                student_id=student_id,
                course_id=course_id,
            )
            self._session.commit()
        except SQLAlchemyError as exc:
            self._session.rollback()
            message = f"Failed to unenroll student: {exc}"
            logger.error(message)
            raise CourseEnrollmentDeletionError(message) from exc
