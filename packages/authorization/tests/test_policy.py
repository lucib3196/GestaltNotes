from enum import StrEnum
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel

from authorization.policy import ResourcePolicy


class MyResource(BaseModel):
    owner_id: UUID
    content: str


class AllowedActions(StrEnum):
    VIEW = "view"
    EDIT = "edit"


class User(BaseModel):
    id: UUID


class MyResourcePolicy(ResourcePolicy[User, MyResource, AllowedActions]):
    def allows(self, actor: User, resource: MyResource, action: AllowedActions) -> bool:
        match action:
            case AllowedActions.EDIT:
                return resource.owner_id == actor.id
            case AllowedActions.VIEW:
                return True
            case _:
                return False


@pytest.fixture
def make_user():
    def create_user(*, id: UUID | None = None) -> User:
        return User(id=id if id is not None else uuid4())

    return create_user


@pytest.mark.parametrize(
    ("action", "is_owner", "expected"),
    [
        (AllowedActions.VIEW, True, True),
        (AllowedActions.VIEW, False, True),
        (AllowedActions.EDIT, True, True),
        (AllowedActions.EDIT, False, False),
    ],
)
def test_policy_allows(make_user, action, is_owner, expected):
    user = make_user()
    resource = MyResource(
        owner_id=user.id if is_owner else uuid4(),
        content="Example",
    )
    policy = MyResourcePolicy()

    assert policy.allows(user, resource, action) is expected


def test_require_allows_owner_to_edit(make_user):
    user = make_user()
    resource = MyResource(owner_id=user.id, content="Example")
    policy = MyResourcePolicy()

    assert policy.require(user, resource, AllowedActions.EDIT) is None


def test_require_denies_non_owner_edit(make_user):
    user = make_user()
    resource = MyResource(owner_id=uuid4(), content="Example")
    policy = MyResourcePolicy()

    with pytest.raises(PermissionError):
        policy.require(user, resource, AllowedActions.EDIT)
