from collections.abc import Sequence
from uuid import UUID

from authorization import AccessDeniedError, RoleAccessDeniedError
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlmodel import Session

from backend.accounts.exceptions import UserNotFoundError
from backend.accounts.models import User, UserRole
from backend.core import logger
from backend.courses.exceptions import (
    CourseEnrollmentAlreadyExistsError,
    CourseEnrollmentCreationError,
    CourseEnrollmentDeletionError,
    CourseEnrollmentNotFoundError,
    CourseEnrollmentRetrievalError,
    CourseNotFoundError,
    CourseOwnershipError,
    CoursePermissionError,
)
from backend.courses.models import Course, CourseEnrollment
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo
from backend.courses.service.course_access_gate import CourseOwnershipAccessGate

# -----------------------------------------------------
# ---------- Assumptions: Anyone can be enrolled in a course
# -----------------------------------------------------


class EnrollmentSummary(BaseModel):
    """Counts of the course’s current enrollment records."""

    course_id: UUID
    active_students: int
    inactive_students: int
    total_enrollments: int


class EnrollmentManagement:
    """Manage course enrollment for an authorized educator."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._courses = CourseRepo(session)
        self._enrollments = EnrollmentRepo(session)
        self._access = CourseOwnershipAccessGate()

    async def enroll_student(
        self, educator: User, student: User, course: Course
    ) -> CourseEnrollment:
        """Enroll an existing user after checking educator ownership."""
        self.assert_educator(educator)
        self.assert_owner(educator, course)
        try:
            enrollment = await self._enrollments.create(
                CourseEnrollment(student_id=student.id, course_id=course.id)
            )
            self._session.commit()
            return enrollment
        except IntegrityError as e:
            self._session.rollback()
            message = (
                f"[EnrollmentManagement] student '{student.id}' is already "
                f"enrolled in course '{course.id}'"
            )
            logger.error(message)
            raise CourseEnrollmentAlreadyExistsError(message) from e
        except SQLAlchemyError as e:
            self._session.rollback()
            message = f"[EnrollmentManagement] failed to enroll student {e}"
            logger.error(message)
            raise CourseEnrollmentCreationError(message) from e

    async def enroll_student_by_id(
        self, educator: User, student_id: UUID, course_id: UUID
    ) -> CourseEnrollment:
        """Resolve IDs and enroll an existing user."""
        course = await self.require_owner(course_id, educator)
        student = self._session.get(User, student_id)
        if student is None:
            raise UserNotFoundError(user_id=str(student_id))

        return await self.enroll_student(educator, student, course)

    async def unenroll_student(
        self, educator: User, student: User, course: Course
    ) -> None:
        """Remove an enrollment; a missing enrollment is a no-op."""
        self.assert_educator(educator)
        self.assert_owner(educator, course)
        try:
            await self._enrollments.delete(student_id=student.id, course_id=course.id)
            self._session.commit()
        except SQLAlchemyError as e:
            self._session.rollback()
            message = f"[EnrollmentManagement] failed to unenroll student {e}"
            logger.error(message)
            raise CourseEnrollmentDeletionError(message) from e

    async def unenroll_student_by_id(
        self, educator: User, student_id: UUID, course_id: UUID
    ) -> None:
        """Resolve IDs and remove the user’s enrollment."""
        course = await self.require_owner(course_id, educator)
        student = self._session.get(User, student_id)
        if student is None:
            raise UserNotFoundError(user_id=str(student_id))

        await self.unenroll_student(educator, student, course)

    async def get_enrollment(
        self, course_id: UUID, student_id: UUID
    ) -> CourseEnrollment:
        """Retrieve an enrollment by its course and user IDs."""
        try:
            enrollment = await self._enrollments.get(
                student_id=student_id,
                course_id=course_id,
            )
            if not enrollment:
                raise CourseEnrollmentNotFoundError(
                    f"Student '{student_id}' is not enrolled in course '{course_id}'"
                )
            return enrollment
        except SQLAlchemyError as e:
            self._session.rollback()
            message = f"[EnrollmentManagement] failed to retrieve enrollment {e}"
            logger.error(message)
            raise CourseEnrollmentRetrievalError(message) from e

    async def list_students(self, educator: User, course: Course) -> Sequence[User]:
        """List users with active or inactive enrollment in an owned course."""
        self.assert_educator(educator)
        self.assert_owner(educator, course)
        return await self._enrollments.list_students(course.id)

    async def list_students_by_id(
        self, educator: User, course_id: UUID
    ) -> Sequence[User]:
        """List enrolled users after resolving the course."""
        course = await self.require_owner(course_id, educator)
        return await self.list_students(educator, course)

    async def get_enrollment_summary(
        self, educator: User, course: Course
    ) -> EnrollmentSummary:
        """Count current active and inactive enrollment records."""
        self.assert_educator(educator)
        self.assert_owner(educator, course)

        enrollments = await self._enrollments.list_by_course(course.id)
        active = sum(enrollment.active for enrollment in enrollments)
        return EnrollmentSummary(
            course_id=course.id,
            active_students=active,
            inactive_students=len(enrollments) - active,
            total_enrollments=len(enrollments),
        )

    async def get_enrollment_summary_by_id(
        self, educator: User, course_id: UUID
    ) -> EnrollmentSummary:
        """Summarize enrollment after resolving the course."""
        course = await self.require_owner(course_id, educator)
        return await self.get_enrollment_summary(educator, course)

    # --------------------
    # Wraps the access to semantically match
    # --------------------
    async def require_owner(self, course_id: UUID, user: User) -> Course:
        """Load a course and require an educator who owns it."""
        self.assert_educator(user)
        course = await self._courses.get(course_id)
        if not course:
            raise CourseNotFoundError(str(course_id))
        self.assert_owner(user, course)
        return course

    def assert_educator(self, user: User) -> None:
        """Require the educator role using the course gate."""
        try:
            self._access.require_roles(user, allowed_roles=[UserRole.EDUCATOR])
        except RoleAccessDeniedError as exc:
            raise CoursePermissionError("Educator role required") from exc

    def assert_owner(self, user: User, course: Course) -> None:
        """Require ownership of the supplied course."""
        try:
            self._access.require_ownership(user, course)
        except AccessDeniedError as exc:
            raise CourseOwnershipError(
                f"User '{user.id}' does not own course '{course.id}'"
            ) from exc
