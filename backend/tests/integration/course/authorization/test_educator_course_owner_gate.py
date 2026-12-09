from uuid import uuid4

import pytest
from authorization import AccessDeniedError, RoleAccessDeniedError

from backend.accounts.models import Role, User, UserRole
from backend.courses.authorization.gates import (
    CourseOwnershipGate,
    EducatorCourseOwnerGate,
    EducatorGate,
)
from backend.courses.models import Course


@pytest.mark.parametrize(
    ("roles", "owns_course", "expected_error"),
    [
        ((UserRole.EDUCATOR,), True, None),
        ((UserRole.STUDENT, UserRole.EDUCATOR), True, None),
        ((UserRole.ADMIN, UserRole.EDUCATOR), True, None),
        ((UserRole.EDUCATOR,), False, AccessDeniedError),
        ((UserRole.STUDENT,), True, RoleAccessDeniedError),
        ((UserRole.STUDENT,), False, RoleAccessDeniedError),
        ((UserRole.ADMIN,), True, RoleAccessDeniedError),
        ((UserRole.ADMIN,), False, RoleAccessDeniedError),
        ((), True, RoleAccessDeniedError),
        ((), False, RoleAccessDeniedError),
    ],
    ids=[
        "educator-owner",
        "student-and-educator-owner",
        "admin-and-educator-owner",
        "educator-nonowner",
        "student-owner",
        "student-nonowner",
        "admin-owner",
        "admin-nonowner",
        "no-role-owner",
        "no-role-nonowner",
    ],
)
def test_course_access_requires_educator_role_and_ownership(
    roles, owns_course, expected_error
):
    actor = User(
        email="actor@example.com",
        roles=[Role(name=role) for role in roles],
    )
    course = Course(
        name="Course",
        owner_id=actor.id if owns_course else uuid4(),
    )
    gate = EducatorCourseOwnerGate(
        educator=EducatorGate(),
        ownership=CourseOwnershipGate(),
    )

    if expected_error is not None:
        with pytest.raises(expected_error):
            gate.require_access(actor, course)
    else:
        assert gate.require_access(actor, course).access
