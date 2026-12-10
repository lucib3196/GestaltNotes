from authorization import AccessDecision, OwnershipGate
from backend.accounts.models import User
from backend.agents.models import AgentConfiguration, Prompt, VectorStoreConfig


class PromptOwnershipGate(OwnershipGate[User, Prompt]):
    def check_owner(self, actor: User, resource: Prompt) -> AccessDecision:
        return AccessDecision(
            access=resource.user_id == actor.id,
            message="Prompt ownership required",
        )


class AgentConfigurationOwnershipGate(OwnershipGate[User, AgentConfiguration]):
    def check_owner(self, actor: User, resource: AgentConfiguration) -> AccessDecision:
        return AccessDecision(
            access=resource.owner_id == actor.id,
            message="Agent configuration ownership required",
        )


class VectorStoreOwnershipGate(OwnershipGate[User, VectorStoreConfig]):
    def check_owner(self, actor: User, resource: VectorStoreConfig) -> AccessDecision:
        return AccessDecision(
            access=resource.user_id == actor.id,
            message="Vector-store ownership required",
        )
