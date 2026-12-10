from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, select

from backend.adapters import Repository
from backend.courses.exceptions import (
    CourseNotFoundError,
)
from backend.courses.models import Course, CourseEnrollment, CourseUpdate


class CourseRepo(Repository[Course, CourseUpdate]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Course)

    def update_by_id(self, record_id: UUID, update: CourseUpdate) -> Course:
        course = self.get(record_id)
        if course is None:
            raise CourseNotFoundError(str(record_id))
        return self.update(course, update)

    def list(self) -> Sequence[Course]:
        return self._session.exec(select(Course)).all()

    def list_enrolled(self, student_id: UUID) -> Sequence[Course]:
        statement = (
            select(Course)
            .join(
                CourseEnrollment,
                col(Course.id) == col(CourseEnrollment.course_id),
            )
            .where(
                col(CourseEnrollment.student_id) == student_id,
                col(CourseEnrollment.active).is_(True),
            )
        )
        return self._session.exec(statement).all()
