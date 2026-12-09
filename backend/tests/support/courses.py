from typing import Protocol

from pytest import fixture

from backend.accounts import User
from backend.courses.models import (
    Course,
    CourseCreate,
)
from backend.courses.management.course_management import CourseManagementService
from backend.courses.service.enrollment_management import EnrollmentManagement

@fixture
def enrollment_service(db_session):
    return EnrollmentManagement(db_session)


class MakeCourse(Protocol):
    async def __call__(self, educator: User, **overrides) -> Course: ...


@fixture
def make_course(course_service: CourseManagementService) -> MakeCourse:
    async def make_course(educator: User, **overrides):
        default_course = {"name": "Mechanics101"}
        return await course_service.create(
            CourseCreate(**{**default_course, **overrides}), educator
        )

    return make_course
