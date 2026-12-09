import pytest
import pytest_asyncio
from authorization import AccessDeniedError, RoleAccessDeniedError
from sqlmodel import select

from backend.accounts.models import UserRole
from backend.courses.authorization.gates import (
    CourseOwnershipGate,
    EducatorCourseOwnerGate,
    EducatorGate,
)
from backend.courses.management.course_management import CourseManagementService
from backend.courses.models import Course, CourseCreate, CourseUpdate
from backend.courses.repo.course_repo import CourseRepo


@pytest.fixture
def management(db_session):
    educator_gate = EducatorGate()

    return CourseManagementService(
        session=db_session,
        course_repo=CourseRepo(db_session),
        educator_gate=educator_gate,
        gate=EducatorCourseOwnerGate(
            educator=educator_gate,
            ownership=CourseOwnershipGate(),
        ),
    )


@pytest_asyncio.fixture
async def owned_course(management, make_user):
    owner = await make_user(role=UserRole.EDUCATOR)
    course = await management.create(
        CourseCreate(
            name="Mechanics",
            discipline="Physics",
            description="An introduction to motion.",
        ),
        educator=owner,
    )
    return owner, course


async def test_educator_can_create_course(management, make_user, db_session):
    educator = await make_user(role=UserRole.EDUCATOR)
    data = CourseCreate(
        name="Mechanics",
        discipline="Physics",
        description="An introduction to motion.",
    )

    course = await management.create(data, educator=educator)

    db_session.refresh(course)
    assert course.id is not None
    assert course.owner_id == educator.id
    assert course.name == data.name
    assert course.discipline == data.discipline
    assert course.description == data.description


async def test_owner_can_update_course(management, owned_course, db_session):
    owner, course = owned_course
    update = CourseUpdate(
        name="Advanced Mechanics",
        discipline="Applied Physics",
        description="A deeper study of motion.",
    )

    updated = await management.update(course.id, update, educator=owner)

    db_session.refresh(updated)
    assert updated.id == course.id
    assert updated.owner_id == owner.id
    assert updated.name == update.name
    assert updated.discipline == update.discipline
    assert updated.description == update.description


async def test_owner_can_delete_course(management, owned_course, db_session):
    owner, course = owned_course
    course_id = course.id

    result = await management.delete(course_id, educator=owner)

    assert result.success is True
    assert db_session.get(Course, course_id) is None


@pytest.mark.parametrize(
    "role",
    [UserRole.STUDENT, UserRole.ADMIN],
    ids=["student", "admin-without-educator-role"],
)
async def test_non_educator_cannot_create_course(
    management, make_user, db_session, role
):
    actor = await make_user(role=role)

    with pytest.raises(RoleAccessDeniedError):
        await management.create(
            CourseCreate(name="Unauthorized course"),
            educator=actor,
        )

    assert list(db_session.exec(select(Course)).all()) == []


@pytest.mark.parametrize("operation", ["update", "delete"])
async def test_non_owner_cannot_modify_course(
    management, owned_course, make_user, db_session, operation
):
    owner, course = owned_course
    other_educator = await make_user(role=UserRole.EDUCATOR)
    original = course.model_dump()

    with pytest.raises(AccessDeniedError, match="Course ownership required"):
        if operation == "update":
            await management.update(
                course.id,
                CourseUpdate(name="Unauthorized change"),
                educator=other_educator,
            )
        else:
            await management.delete(course.id, educator=other_educator)

    # Check both the current object and the persisted record.
    assert course.model_dump() == original
    persisted = db_session.get(Course, course.id)
    assert persisted is not None
    db_session.refresh(persisted)
    assert persisted.model_dump() == original
    assert persisted.owner_id == owner.id
