from uuid import UUID

import pytest
from pydantic import BaseModel

from authorization import AccessDecision, AccessDeniedError, OwnershipGate


class User(BaseModel):
    id: UUID


class Resource(BaseModel):
    owner_id: UUID


class ResourceOwnershipGate(OwnershipGate[User, Resource]):
    def __init__(self, message: str | None = None) -> None:
        self.message = message

    def check_owner(self, actor: User, resource: Resource) -> AccessDecision:
        return AccessDecision(
            access=actor.id == resource.owner_id,
            message=self.message,
        )


@pytest.mark.parametrize(("owner_id", "expected"), [(1, True), (2, False)])
def test_ownership_check(owner_id, expected):
    user = User(id=UUID(int=1))
    resource = Resource(owner_id=UUID(int=owner_id))

    decision = ResourceOwnershipGate().check_owner(user, resource)

    assert decision.access is expected


def test_require_owner_returns_allowed_decision():
    user = User(id=UUID(int=1))
    resource = Resource(owner_id=user.id)

    decision = ResourceOwnershipGate().require_owner(user, resource)

    assert decision.access is True


@pytest.mark.parametrize(
    ("message", "expected_message"),
    [
        (None, "Resource ownership required"),
        ("", "Resource ownership required"),
        ("Only the owner can edit", "Only the owner can edit"),
    ],
)
def test_require_owner_denies_with_message(message, expected_message):
    user = User(id=UUID(int=1))
    resource = Resource(owner_id=UUID(int=2))

    with pytest.raises(AccessDeniedError) as exc_info:
        ResourceOwnershipGate(message).require_owner(user, resource)

    assert str(exc_info.value) == expected_message
