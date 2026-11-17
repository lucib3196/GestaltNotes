from pydantic import BaseModel
from uuid import UUID


class VectorStoreConfig(BaseModel):
    collection_provider: str
    collection_name: str
    embedding_model: str


class AgentConfiguration(BaseModel):
    id: UUID
    name: str | None = None
    system_prompt: str | None = None
    vectorstore_config: VectorStoreConfig | None = None
