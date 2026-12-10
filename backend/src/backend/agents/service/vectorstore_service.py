import re
import unicodedata
from uuid import UUID

from gestalt_models.agent_config.embeddings import (
    GeminiEmbeddingConfig,
    build_embeddings,
)
from gestalt_models.agent_config.vectorstores import (
    AstraConfig,
    PostgresConfig,
    build_vector_store,
)
from langchain_core.vectorstores import VectorStore
from sqlmodel import Session

from backend.accounts.models import User
from backend.agents.authorization.gates import VectorStoreOwnershipGate
from backend.agents.models import (
    VectorStoreConfig,
    VectorstoreConfigBase,
    VectorStoreProvider,
    VectorStoreStatus,
)
from backend.agents.repo.vectorstore_config_repo import VectorStoreConfigRepo
from backend.core import get_settings
from backend.core.exceptions import MissingConfigError


class VectorStoreService:
    "Service focused on managing vectorstores"

    def __init__(
        self,
        session: Session,
        vs: VectorStoreConfigRepo,
        access: VectorStoreOwnershipGate,
    ) -> None:
        self._session = session
        self._vs = vs
        self._access = access

    async def create(
        self,
        data: VectorstoreConfigBase,
        user: User,
    ) -> VectorStoreConfig:
        """Create and commit a configuration."""
        try:
            record = await self.stage_create(data, user)
            self._session.commit()
            return record
        except Exception:
            self._session.rollback()
            raise

    async def stage_create(
        self,
        data: VectorstoreConfigBase,
        user: User,
    ) -> VectorStoreConfig:
        """Stage a configuration within the caller's transaction."""
        record = VectorStoreConfig.model_validate(
            data,
            update={
                "user_id": user.id,
                "collection_name": self.normalize_name(data.collection_name),
                "namespace_key": self.normalize_name(data.namespace_key),
                "status": VectorStoreStatus.READY,
            },
        )
        return await self._vs.create(record)

    async def get_config(
        self,
        config_id: UUID,
        user: User,
    ) -> VectorStoreConfig:
        """Retrieve a configuration and require ownership."""
        record = await self._vs.get(config_id)
        if record is None:
            raise LookupError(f"Vector-store configuration {config_id} not found")

        self._access.require_owner(user, record)
        return record

    async def build_client(
        self,
        config_id: UUID,
        user: User,
        *,
        async_mode: bool = False,
    ) -> VectorStore:
        """Build a client for a configuration owned by the current user."""
        record = await self.get_config(config_id, user)
        provider_config = self._to_provider_config(record, async_mode=async_mode)

        api_key = get_settings().GOOGLE_API_KEY
        if not api_key or not api_key.strip():
            raise MissingConfigError("GOOGLE_API_KEY must be configured")

        embeddings = build_embeddings(
            GeminiEmbeddingConfig(model=record.embedding_model),
            api_key=api_key,
        )
        return build_vector_store(provider_config, embeddings=embeddings)

    async def resolve_provider_config(
        self,
        config_id: UUID,
        user: User,
        *,
        async_mode: bool = True,
    ) -> PostgresConfig | AstraConfig:
        """Resolve provider settings only after ownership is verified."""
        record = await self.get_config(config_id, user)
        return self._to_provider_config(record, async_mode=async_mode)

    def _to_provider_config(
        self, record: VectorStoreConfig, *, async_mode: bool
    ) -> PostgresConfig | AstraConfig:
        """Combine the saved record with provider settings."""
        settings = get_settings()
        config: PostgresConfig | AstraConfig

        if record.provider == VectorStoreProvider.POSTGRES:
            connection = settings.DATABASE_URL
            if not connection or not connection.strip():
                raise MissingConfigError("DATABASE_URL must be configured")
            config = PostgresConfig(
                collection_name=record.collection_name,
                connection=connection,
                async_mode=async_mode,
            )
        elif record.provider == VectorStoreProvider.ASTRA:
            endpoint = settings.ASTRA_DB_API_ENDPOINT
            token = settings.ASTRA_DB_APPLICATION_TOKEN
            if not endpoint or not endpoint.strip() or not token or not token.strip():
                raise MissingConfigError(
                    "ASTRA_DB_API_ENDPOINT and ASTRA_DB_APPLICATION_TOKEN "
                    "must be configured"
                )
            config = AstraConfig(
                collection_name=record.collection_name,
                api_endpoint=endpoint,  # type: ignore
                token=token,
            )
        else:
            raise ValueError(f"Unsupported vector-store provider: {record.provider}")
        return config

    @staticmethod
    def normalize_name(name: str) -> str:
        """Normalize a collection name without silently truncating it.

        Names use lowercase ASCII letters, digits, and underscores, start
        with a letter, and contain at most 48 characters.
        """
        normalized = unicodedata.normalize("NFKD", name)
        normalized = normalized.encode("ascii", errors="ignore").decode("ascii")
        normalized = re.sub(r"[^a-z0-9]+", "_", normalized.lower()).strip("_")

        if not normalized:
            raise ValueError("Collection name must contain ASCII letters or digits")

        if not normalized[0].isalpha():
            normalized = f"collection_{normalized}"

        if len(normalized) > 48:
            raise ValueError("Normalized collection name must not exceed 48 characters")

        return normalized
