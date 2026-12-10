from collections.abc import Iterable
from enum import StrEnum
from uuid import UUID

import pytest
from pydantic import BaseModel

from authorization import AccessDeniedError, RoleAccessDeniedError, RoleGate


class Role(StrEnum):
    MEMBER = "member"
    ADMIN = "admin"


class User(BaseModel):
    id: UUID
    roles: list[Role]


class UserRoleGate(RoleGate[User, Role]):
    def get_roles(self, actor: User) -> Iterable[Role]:
        return actor.roles


@pytest.mark.parametrize(
    ("roles", "allowed_roles", "expected"),
    [
        ([], [], False),
        ([], [Role.MEMBER], False),
        ([Role.MEMBER], [], False),
        ([Role.MEMBER], [Role.MEMBER], True),
        ([Role.MEMBER], [Role.ADMIN], False),
        ([Role.MEMBER], (Role.ADMIN, Role.MEMBER), True),
        ([Role.ADMIN, Role.MEMBER], {Role.ADMIN}, True),
    ],
)
def test_role_matching(roles, allowed_roles, expected):
    user = User(id=UUID(int=1), roles=roles)

    decision = UserRoleGate().check_roles(user, allowed_roles)

    assert decision.access is expected


def test_require_roles_returns_allowed_decision():
    user = User(id=UUID(int=1), roles=[Role.MEMBER])

    decision = UserRoleGate().require_roles(user, [Role.MEMBER])

    assert decision.access is True


@pytest.mark.parametrize("allowed_roles", [[], [Role.ADMIN]])
def test_require_roles_denies_and_reports_allowed_roles(allowed_roles):
    user = User(id=UUID(int=1), roles=[Role.MEMBER])

    with pytest.raises(RoleAccessDeniedError) as exc_info:
        UserRoleGate().require_roles(user, allowed_roles)

    assert exc_info.value.allowed_roles == tuple(allowed_roles)
    assert isinstance(exc_info.value, AccessDeniedError)
