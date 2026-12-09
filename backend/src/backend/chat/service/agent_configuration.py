from uuid import UUID
from typing import Protocol
from uuid import UUID
from gestalt_models.agent_config.agent_configuration import (
    AgentConfiguration as AgentConfigurationPayload,
)
from typing import Generic, Protocol, TypeVar
from sqlmodel import Session
from abc import ABC, abstractmethod
from backend.chat.model import (
    AgentConfiguration,
    Prompt,
    VectorStoreConfig,
    VectorstoreConfigBase,
)
from backend.agents.repo.prompt_repo import PromptRepo
from backend.chat.service.vectorstore_service import VectorStoreService
from typing import Generic
from langchain_core.vectorstores import VectorStore


class AgentConfigurationService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._prompts = PromptRepo(session)
        self._stores = VectorStoreService(session)

    async def create(self, data: AgentConfiguration) -> AgentConfiguration:
        """Validate references and stage a new agent configuration."""
        if data.vectorstore_config_id is not None:
            await self._stores.get_config(data.vectorstore_config_id)

        self._session.add(data)
        self._session.flush()
        return data

    async def get(self, config_id: UUID) -> AgentConfiguration | None:
        """Load a saved agent configuration by ID."""
        return self._session.get(AgentConfiguration, config_id)

    async def update_system_prompt(
        self, config_id: UUID, prompt_id: UUID
    ) -> AgentConfiguration:
        """Change the system prompt selected by an agent configuration."""
        config = await self._require_config(config_id)
        prompt = await self._require_prompt(prompt_id)
        config.system_prompt_id = prompt.id
        self._session.flush()
        return config

    async def resolve_for_run(self, config_id: UUID) -> AgentConfigurationPayload:
        """Resolve a saved configuration into the shared agent payload."""
        config = await self._require_config(config_id)
        prompt = await self._require_prompt(config.system_prompt_id)
        store_id = config.vectorstore_config_id
        store_config = (
            await self._stores.resolve_provider_config(store_id)
            if store_id is not None
            else None
        )
        return AgentConfigurationPayload(
            id=config.id,
            name=config.name,
            system_prompt=prompt.content,
            vectorstore_config=store_config,
        )

    # TODO add proper try and except for the following methods

    async def create_vectorstore(self, config_id: UUID, vs_data: VectorstoreConfigBase):
        config = await self._require_config(config_id)
        if config.vectorstore_config_id is not None:
            raise ValueError(
                "Cannot create vectorstore. Configuration already contains it"
            )
        store = await self._stores.create(vs_data)
        config.vectorstore_config_id = store.id
        self._session.add(config)
        self._session.commit()
        self._session.flush()

    async def get_vectorstore(self, config_id: UUID) -> VectorStoreConfig:
        config = await self._require_config(config_id)
        vs_id = config.vectorstore_config_id
        return self._stores.get_config(vs_id)

    async def build_vectorstore(self, config_id: UUID) -> VectorStore:
        vs_config = self.get_vectorstore(config_id)
        return self._stores.build_client(vs_config)

    # Private Helpers
    async def _require_config(self, config_id: UUID) -> AgentConfiguration:
        """Load a configuration or raise if it is missing."""
        config = await self.get(config_id)
        if config is None:
            raise LookupError(f"Agent configuration {config_id} not found")
        return config

    async def _require_prompt(self, prompt_id: UUID) -> Prompt:
        """Load a prompt or raise if it is missing."""
        prompt = await self._prompts.get(prompt_id)
        if prompt is None:
            raise LookupError(f"Prompt {prompt_id} not found")
        return prompt


class AgentConfigurationOwner(Protocol):
    id: UUID
    agent_configuration_id: UUID | None


ActorT = TypeVar("ActorT", bound=AgentConfigurationOwner)


class AgentConfigurationCoordinator(ABC, Generic[ActorT]):
    def __init__(self, session: Session) -> None:
        self._configurations = AgentConfigurationService(session)

    async def configure(
        self,
        owner: ActorT,
        *,
        name: str,
        system_prompt_id: UUID,
        vectorstore_config_id: UUID | None = None,
    ) -> AgentConfiguration:
        """Create and attach a configuration to a session-managed owner."""
        if owner.agent_configuration_id is not None:
            raise ValueError("This record already has an agent configuration")

        config = await self._configurations.create(
            AgentConfiguration(
                name=name,
                system_prompt_id=system_prompt_id,
                vectorstore_config_id=vectorstore_config_id,
            )
        )
        owner.agent_configuration_id = config.id
        return config

    async def get_configuration(self, owner: ActorT) -> AgentConfiguration:
        config_id = owner.agent_configuration_id
        if config_id is None:
            raise ValueError("This record does not contain an agent configuration")
        config = await self._configurations._require_config(config_id)
        return config

    async def resolve_for_run(self, owner: ActorT) -> AgentConfigurationPayload:
        """Resolve the owner's attached configuration into the agent payload."""
        config_id = owner.agent_configuration_id
        if config_id is None:
            raise LookupError("This record has no agent configuration")
        return await self._configurations.resolve_for_run(config_id)

    @abstractmethod
    def _resolve_owner(self, id: UUID) -> ActorT: ...

    "How to resolve the owner ie retrieve the resource/owner etc"
