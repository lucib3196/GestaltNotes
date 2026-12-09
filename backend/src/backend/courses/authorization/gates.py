from collections.abc import Iterable

from authorization import AccessDecision, AccessDeniedError, OwnershipGate, RoleGate

from backend.accounts.models import User, UserRole
from backend.courses.models import Course
from backend.courses.repo.enrollment_repo import EnrollmentRepo


class EducatorGate(RoleGate[User, UserRole]):
    """Require the educator role."""

    def get_roles(self, actor: User) -> Iterable[UserRole]:
        return [role.name for role in actor.roles]

    def require_educator(self, actor: User) -> AccessDecision:
        return self.require_roles(actor, [UserRole.EDUCATOR])


class CourseOwnershipGate(OwnershipGate[User, Course]):
    """Check ownership independently of the actor's role."""

    def check_owner(self, actor: User, resource: Course) -> AccessDecision:
        owns_course = resource.owner_id == actor.id
        return AccessDecision(
            access=owns_course,
            message=(
                "Course ownership confirmed"
                if owns_course
                else "Course ownership required"
            ),
        )


class EducatorCourseOwnerGate:
    """Require both the educator role and course ownership."""

    def __init__(
        self,
        educator: EducatorGate,
        ownership: CourseOwnershipGate,
    ) -> None:
        self._educator = educator
        self._ownership = ownership

    def require_access(self, actor: User, course: Course) -> AccessDecision:
        self._educator.require_educator(actor)
        return self._ownership.require_owner(actor, course)


class CourseEnrollmentGate:
    """Require active enrollment in the requested course."""

    def __init__(self, enrollment_repo: EnrollmentRepo) -> None:
        self._enrollments = enrollment_repo

    async def require_access(self, student: User, course: Course) -> None:
        enrollment = await self._enrollments.get(
            student_id=student.id,
            course_id=course.id,
        )
        if enrollment is None or not enrollment.active:
            raise AccessDeniedError("Active course enrollment required")
