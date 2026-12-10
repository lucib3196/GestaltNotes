from abc import ABC, abstractmethod
from collections.abc import Collection, Iterable
from typing import Generic, TypeVar

from authorization.decisions import AccessDecision
from authorization.exceptions import AccessDeniedError, RoleAccessDeniedError
from authorization.types import ActorT, ResourceT

RoleT = TypeVar("RoleT", bound=str)


class RoleGate(ABC, Generic[ActorT, RoleT]):
    """Check and enforce an actor's roles."""

    @abstractmethod
    def get_roles(self, actor: ActorT) -> Iterable[RoleT]:
        """Extract role values from the actor."""
        ...

    def check_roles(
        self,
        actor: ActorT,
        allowed_roles: Collection[RoleT],
    ) -> AccessDecision:
        """Allow access when at least one role matches."""
        return AccessDecision(
            access=any(role in allowed_roles for role in self.get_roles(actor))
        )

    def require_roles(
        self,
        actor: ActorT,
        allowed_roles: Collection[RoleT],
    ) -> AccessDecision:
        """Raise RoleAccessDeniedError when no role matches."""
        decision = self.check_roles(actor, allowed_roles)
        if not decision.access:
            raise RoleAccessDeniedError(list(allowed_roles))
        return decision


class OwnershipGate(ABC, Generic[ActorT, ResourceT]):
    """Check and enforce resource ownership."""

    @abstractmethod
    def check_owner(self, actor: ActorT, resource: ResourceT) -> AccessDecision:
        """Return whether the actor owns the resource."""
        ...

    def require_owner(self, actor: ActorT, resource: ResourceT) -> AccessDecision:
        """Raise AccessDeniedError when the actor is not the owner."""
        decision = self.check_owner(actor, resource)
        if not decision.access:
            raise AccessDeniedError(decision.message or "Resource ownership required")
        return decision
