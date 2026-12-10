from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from gestalt_models.agent_config.embeddings import GeminiEmbeddingModel
from pydantic import BaseModel, field_validator
from sqlalchemy import Column, DateTime, Text
from sqlalchemy import Enum as SAEnum
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class PromptBase(SQLModel):
    title: str = Field(
        min_length=1,
        max_length=150,
        description="Human-readable name of the prompt.",
    )

    content: str = Field(
        sa_column=Column(Text, nullable=False),
        description="The actual prompt text sent to the AI model.",
    )

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Prompt content cannot be empty.")

        if len(value) > 100_000:
            raise ValueError("Prompt exceeds maximum length.")

        return value


class PromptSummary(BaseModel):
    id: UUID
    title: str


class Prompt(PromptBase, table=True):
    __tablename__ = "prompts"  # type: ignore

    id: UUID = Field(
        default_factory=uuid4,
        primary_key=True,
    )

    user_id: UUID = Field(
        foreign_key="user.id",
        index=True,
        nullable=False,
    )

    created_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
        nullable=False,
    )

    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
        nullable=False,
        sa_column_kwargs={"onupdate": utc_now},
    )


class PromptUpdate(BaseModel):
    """Partial updates to a prompt; supplied values cannot be null."""

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Human-readable name of the prompt.",
    )

    content: str | None = Field(
        default=None,
        description="The actual prompt text sent to the AI model.",
    )

    @field_validator("title", "content", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Supplied prompt fields cannot be null.")
        return value

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Prompt content cannot be empty.")

        if len(value) > 100_000:
            raise ValueError("Prompt exceeds maximum length.")

        return value


class VectorStoreStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    ARCHIVED = "archived"


class VectorStoreProvider(StrEnum):
    ASTRA = "astra"
    POSTGRES = "postgres"


class VectorstoreConfigBase(SQLModel):
    namespace_key: str
    collection_name: str = Field(
        description="Name for the collection", unique=True, nullable=False
    )
    embedding_model: GeminiEmbeddingModel = Field(
        description="Embedding model used for the collection",
        nullable=False,
    )
    provider: VectorStoreProvider = Field(
        description="Where the vector store is hosted; defaults to PostgreSQL.",
        default=VectorStoreProvider.POSTGRES,
    )
    status: VectorStoreStatus = VectorStoreStatus.PENDING


class VectorStoreConfigUpdate(SQLModel):
    """Partial updates to vector-store names."""

    namespace_key: str | None = None
    collection_name: str | None = None

    @field_validator("namespace_key", "collection_name", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Supplied vector-store fields cannot be null.")
        return value


class VectorStoreConfig(VectorstoreConfigBase, table=True):
    __tablename__ = "vectorstore_config"  # type: ignore
    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="user.id")
    provider: VectorStoreProvider = Field(
        default=VectorStoreProvider.POSTGRES,
        sa_type=SAEnum(VectorStoreProvider, name="vector_store_provider"),
        nullable=False,
    )
    status: VectorStoreStatus = Field(
        default=VectorStoreStatus.PENDING,
        sa_type=SAEnum(VectorStoreStatus, name="vector_store_status"),
        nullable=False,
    )

    created_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
        nullable=False,
    )
    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
        nullable=False,
        sa_column_kwargs={"onupdate": utc_now},
    )


class AgentConfigurationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None


class AgentConfiguration(SQLModel, table=True):
    """A user-owned agent that can be attached to a course."""

    __tablename__ = "agent_configuration"  # type: ignore

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    owner_id: UUID = Field(foreign_key="user.id", nullable=False)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    system_prompt_id: UUID | None = Field(
        default=None,
        foreign_key="prompts.id",
        nullable=True,
    )
    vectorstore_config_id: UUID | None = Field(
        default=None,
        foreign_key="vectorstore_config.id",
    )

    created_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
        nullable=False,
    )
    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
        nullable=False,
        sa_column_kwargs={"onupdate": utc_now},
    )


class AgentConfigurationUpdate(BaseModel):
    """Partial updates to an agent; nullable references may be cleared."""

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    system_prompt_id: UUID | None = None
    vectorstore_config_id: UUID | None = None

    @field_validator("name", mode="before")
    @classmethod
    def reject_null_name(cls, value: object) -> object:
        if value is None:
            raise ValueError("Agent name cannot be null.")
        return value
