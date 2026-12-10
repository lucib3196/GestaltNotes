from abc import abstractmethod
from typing import Generic

from authorization.decisions import AccessDecision
from authorization.exceptions import AccessDeniedError
from authorization.gates import OwnershipGate, RoleGate, RoleT
from authorization.types import ActorT, ResourceT


class AccessGate(RoleGate[ActorT, RoleT], Generic[RoleT, ResourceT, ActorT]):
    """Retain the combined role and resource access interface."""

    @abstractmethod
    def check_access(self, actor: ActorT, resource: ResourceT) -> AccessDecision:
        """Return whether the actor may access the resource."""
        ...

    def require_access(self, actor: ActorT, resource: ResourceT) -> AccessDecision:
        """Raise AccessDeniedError unless resource access is allowed."""
        decision = self.check_access(actor, resource)
        if not decision.access:
            raise AccessDeniedError(decision.message or "Access denied")
        return decision


class OwnershipAccessGate(
    AccessGate[RoleT, ResourceT, ActorT],
    OwnershipGate[ActorT, ResourceT],
):
    """Retain the combined role, resource access, and ownership interface."""

    @abstractmethod
    def check_ownership(self, actor: ActorT, resource: ResourceT) -> AccessDecision:
        """Return whether the actor owns the resource."""
        ...

    def check_owner(self, actor: ActorT, resource: ResourceT) -> AccessDecision:
        """Adapt the existing ownership check to OwnershipGate."""
        return self.check_ownership(actor, resource)

    def require_ownership(self, actor: ActorT, resource: ResourceT) -> AccessDecision:
        """Retain the existing ownership enforcement method."""
        return self.require_owner(actor, resource)
