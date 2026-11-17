from uuid import UUID

from gestalt_models.agent_config.agent_configuration import (
    AgentConfiguration as AgentConfigurationPayload,
)
from sqlmodel import Session

from backend.chat.model import AgentConfiguration, Prompt
from backend.chat.repo.prompt_repo import PromptRepo
from backend.chat.service.vectorstore_service import VectorStoreService


class AgentConfigurationService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._prompts = PromptRepo(session)
        self._stores = VectorStoreService(session)

    async def create(self, data: AgentConfiguration) -> AgentConfiguration:
        """Validate references and stage a new agent configuration."""
        await self._require_prompt(data.system_prompt_id)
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
