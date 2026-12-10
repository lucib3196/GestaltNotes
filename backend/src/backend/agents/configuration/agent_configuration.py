from collections.abc import Generator
from contextlib import contextmanager
from uuid import UUID

from gestalt_models.agent_config.agent_configuration import (
    AgentConfiguration as AgentConfigurationPayload,
)
from langchain_core.vectorstores import VectorStore
from sqlmodel import Session

from backend.accounts.models import User
from backend.agents.authorization.gates import AgentConfigurationOwnershipGate
from backend.agents.models import (
    AgentConfiguration,
    AgentConfigurationCreate,
    AgentConfigurationUpdate,
    VectorStoreConfig,
    VectorstoreConfigBase,
)
from backend.agents.repo.agent_configuration_repo import AgentConfigurationRepo
from backend.agents.service.prompt_service import PromptService
from backend.agents.service.vectorstore_service import VectorStoreService


class AgentConfigurationService:
    """Coordinate an agent's metadata, prompt, and optional vectorstore."""

    def __init__(
        self,
        *,
        session: Session,
        agents: AgentConfigurationRepo,
        prompts: PromptService,
        stores: VectorStoreService,
        access: AgentConfigurationOwnershipGate,
    ) -> None:
        # All dependencies must use the same session.
        self._session = session
        self._agents = agents
        self._prompts = prompts
        self._stores = stores
        self._access = access

    async def create(
        self,
        data: AgentConfigurationCreate,
        user: User,
    ) -> AgentConfiguration:
        """Create a metadata-only agent owned by the current user."""
        with self._write():
            agent = AgentConfiguration.model_validate(
                data,
                update={"owner_id": user.id},
            )
            return await self._agents.create(agent)

    async def get(
        self,
        agent_id: UUID,
        user: User,
    ) -> AgentConfiguration:
        """Retrieve an agent and require ownership."""
        agent = await self._agents.get(agent_id)
        if agent is None:
            raise LookupError(f"Agent configuration {agent_id} not found")

        self._access.require_owner(user, agent)
        return agent

    async def update(
        self,
        agent_id: UUID,
        data: AgentConfigurationUpdate,
        user: User,
    ) -> AgentConfiguration:
        """Update metadata or select resources owned by the current user."""
        agent = await self.get(agent_id, user)

        if data.system_prompt_id is not None:
            await self._prompts.get_prompt_by_id(
                data.system_prompt_id,
                user,
            )

        if data.vectorstore_config_id is not None:
            await self._stores.get_config(
                data.vectorstore_config_id,
                user,
            )

        with self._write():
            return await self._agents.update(agent, data)

    async def initialize_vectorstore(
        self,
        agent_id: UUID,
        data: VectorstoreConfigBase,
        user: User,
    ) -> VectorStoreConfig:
        """Create and attach a vectorstore configuration atomically."""
        agent = await self.get(agent_id, user)

        if agent.vectorstore_config_id is not None:
            raise ValueError("This agent already has a vectorstore")

        with self._write():
            store = await self._stores.stage_create(data, user)

            await self._agents.update(
                agent,
                AgentConfigurationUpdate(
                    vectorstore_config_id=store.id,
                ),
            )
            return store

    async def build_vectorstore(
        self,
        agent_id: UUID,
        user: User,
        *,
        async_mode: bool = False,
    ) -> VectorStore:
        """Delegate client construction to the vectorstore service."""
        agent = await self.get(agent_id, user)

        if agent.vectorstore_config_id is None:
            raise LookupError("This agent has no vectorstore configured")

        return await self._stores.build_client(
            agent.vectorstore_config_id,
            user,
            async_mode=async_mode,
        )

    async def resolve_for_run(
        self,
        agent_id: UUID,
        user: User,
        *,
        async_mode: bool = True,
    ) -> AgentConfigurationPayload:
        """Resolve the agent's current prompt and optional vectorstore."""
        agent = await self.get(agent_id, user)

        system_prompt = None
        if agent.system_prompt_id is not None:
            prompt = await self._prompts.get_prompt_by_id(
                agent.system_prompt_id,
                user,
            )
            system_prompt = prompt.content

        vectorstore_config = None
        if agent.vectorstore_config_id is not None:
            vectorstore_config = await self._stores.resolve_provider_config(
                agent.vectorstore_config_id,
                user,
                async_mode=async_mode,
            )

        return AgentConfigurationPayload(
            id=agent.id,
            name=agent.name,
            system_prompt=system_prompt,
            vectorstore_config=vectorstore_config,
        )

    @contextmanager
    def _write(self) -> Generator[None]:
        """Commit this operation or roll back its staged changes."""
        try:
            yield
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
