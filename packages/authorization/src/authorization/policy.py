from abc import ABC, abstractmethod
from typing import Generic

from authorization.types import ActionT, ActorT, ResourceT


class ResourcePolicy(ABC, Generic[ActorT, ResourceT, ActionT]):
    @abstractmethod
    def allows(self, actor: ActorT, resource: ResourceT, action: ActionT) -> bool:
        raise NotImplementedError()

    def require(self, actor: ActorT, resource: ResourceT, action: ActionT) -> None:
        if not self.allows(actor, resource, action):
            raise PermissionError()
