from backend.accounts.models import User
from backend.courses.models import Course, CourseEnrollment
from backend.courses.service.enrolled_course_read import EnrolledCourseReadService


async def test_list_enrolled_courses_only_returns_active_courses_for_user(db_session):
    owner = User(email="owner@example.com")
    student = User(email="student@example.com")
    other_student = User(email="other@example.com")
    active_course = Course(name="Active", owner_id=owner.id)
    inactive_course = Course(name="Inactive", owner_id=owner.id)
    other_course = Course(name="Other", owner_id=owner.id)
    db_session.add_all(
        [owner, student, other_student, active_course, inactive_course, other_course]
    )
    db_session.flush()
    db_session.add_all(
        [
            CourseEnrollment(student_id=student.id, course_id=active_course.id),
            CourseEnrollment(
                student_id=student.id, course_id=inactive_course.id, active=False
            ),
            CourseEnrollment(student_id=other_student.id, course_id=other_course.id),
        ]
    )
    db_session.flush()

    courses = await EnrolledCourseReadService(db_session).list_enrolled_courses(student)

    assert {course.id for course in courses} == {active_course.id}
