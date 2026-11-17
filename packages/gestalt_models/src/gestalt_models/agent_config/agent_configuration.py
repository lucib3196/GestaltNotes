"""Configuration for an agent and its optional vector store."""

from uuid import UUID

from pydantic import BaseModel

from .vectorstores import VectorStoreConfig


class AgentConfiguration(BaseModel):
    id: UUID
    name: str | None = None
    system_prompt: str | None = None
    vectorstore_config: VectorStoreConfig | None = None
