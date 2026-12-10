from enum import StrEnum

from authorization import AccessDeniedError, ResourcePolicy

from backend.accounts.models import User
from backend.courses.models import CourseNote
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo
from backend.shared import Status


class NoteActions(StrEnum):
    VIEW = "view"
    EDIT = "edit"
    UPDATE = "update"
    DOWNLOAD = "download"
    DELETE = "delete"


class NotePolicy(ResourcePolicy[User, CourseNote, NoteActions]):
    """Authorize note actions using course ownership and enrollment."""

    def __init__(
        self,
        course_repo: CourseRepo,
        enrollment_repo: EnrollmentRepo,
    ) -> None:
        self._courses = course_repo
        self._enrollments = enrollment_repo

    def allows(self, actor: User, resource: CourseNote, action: NoteActions) -> bool:
        course = self._courses.get(resource.course_id)
        if course is None:
            return False

        if action in (NoteActions.EDIT, NoteActions.UPDATE, NoteActions.DELETE):
            return course.owner_id == actor.id

        if action in (NoteActions.VIEW, NoteActions.DOWNLOAD):
            if resource.status != Status.PUBLIC:
                return False
            enrollment = self._enrollments.get(
                student_id=actor.id,
                course_id=resource.course_id,
            )
            return (
                enrollment is not None
                and enrollment.active
                and enrollment.student_id == actor.id
                and enrollment.course_id == resource.course_id
            )

        return False

    def require(self, actor: User, resource: CourseNote, action: NoteActions) -> None:
        if not self.allows(actor, resource, action):
            raise AccessDeniedError("Course note access denied")
