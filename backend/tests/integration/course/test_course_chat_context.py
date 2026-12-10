from backend.accounts.models import Role, UserRole
from backend.courses.models import (
    CourseEnrollment,
    CourseVectorStore,
    VectorstoreProvider,
    VectorStoreStatus,
)
from backend.web.courses.chat_context import get_chat_context


async def test_chat_context_owned_and_active_courses_only(
    db_session, make_user, make_course
):
    owner = await make_user(role=UserRole.EDUCATOR)
    other_owner = await make_user(role=UserRole.EDUCATOR)
    owned = await make_course(owner)
    enrolled = await make_course(other_owner)
    inactive = await make_course(other_owner)
    pending = await make_course(other_owner)
    owner.roles.append(db_session.query(Role).filter_by(name=UserRole.STUDENT).one())
    for course in (owned, enrolled, inactive, pending):
        db_session.add(
            CourseVectorStore(
                course_id=course.id,
                namespace_key=str(course.id),
                collection_name=str(course.id),
                embedding_model="test",
                provider=VectorstoreProvider.ASTRA,
                status=VectorStoreStatus.PENDING
                if course is pending
                else VectorStoreStatus.READY,
            )
        )
    db_session.add_all(
        [
            CourseEnrollment(student_id=owner.id, course_id=owned.id),
            CourseEnrollment(student_id=owner.id, course_id=enrolled.id),
            CourseEnrollment(student_id=owner.id, course_id=inactive.id, active=False),
            CourseEnrollment(student_id=owner.id, course_id=pending.id),
        ]
    )
    db_session.flush()
    contexts = get_chat_context(owner, db_session)
    assert {context.course.id for context in contexts} == {owned.id, enrolled.id}
    assert len(contexts) == 2
