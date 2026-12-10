from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import col, select

from backend.accounts.models import UserRole
from backend.courses.models import Course, CourseEnrollment, CourseVectorStore
from backend.database import SessionDep
from backend.web.accounts.dependencies import CurrentUserDep

router = APIRouter(prefix="/courses", tags=["course chat context"])


class CourseChatContext(BaseModel):
    course: Course
    vectorstore: CourseVectorStore | None


@router.get("/me/chat-context", response_model=list[CourseChatContext])
def get_chat_context(
    user: CurrentUserDep, session: SessionDep
) -> list[CourseChatContext]:
    """Return ready chat stores for owned and actively enrolled courses."""
    roles = {role.name for role in user.roles}
    courses: dict = {}
    if UserRole.EDUCATOR in roles:
        owned = session.exec(
            select(Course).where(col(Course.owner_id) == user.id)
        ).all()
        courses.update({course.id: course for course in owned})
    if UserRole.STUDENT in roles:
        enrolled = session.exec(
            select(Course)
            .join(CourseEnrollment, col(Course.id) == col(CourseEnrollment.course_id))
            .where(
                col(CourseEnrollment.student_id) == user.id,
                col(CourseEnrollment.active).is_(True),
            )
        ).all()
        courses.update({course.id: course for course in enrolled})
    return [
        CourseChatContext(course=course, vectorstore=course.vectorstore)
        for course in courses.values()
        if course.vectorstore and course.vectorstore.status == "ready"
    ]
