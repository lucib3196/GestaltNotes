import pytest
from authorization import AccessDeniedError, RoleAccessDeniedError
from sqlmodel import Session

from backend.accounts.models import Role, User, UserRole
from backend.courses.models import Course
from backend.courses.service.course_access_gate import (
    CourseAccessGate,
    CourseOwnershipAccessGate,
)


def test_course_ownership():
    owner = User(email="owner@example.com")
    outsider = User(email="outsider@example.com")
    course = Course(name="Course", owner_id=owner.id)
    gate = CourseOwnershipAccessGate()

    assert gate.require_access(owner, course).access
    assert gate.require_ownership(owner, course).access
    with pytest.raises(AccessDeniedError):
        gate.require_access(outsider, course)
    with pytest.raises(AccessDeniedError):
        gate.require_ownership(outsider, course)


def test_course_roles(mocker):
    student = User(
        email="student@example.com",
        roles=[Role(name=UserRole.STUDENT)],
    )
    gate = CourseAccessGate(mocker.Mock(spec=Session))

    assert gate.require_roles(student, [UserRole.STUDENT]).access
    with pytest.raises(RoleAccessDeniedError):
        gate.require_roles(student, [UserRole.EDUCATOR])
