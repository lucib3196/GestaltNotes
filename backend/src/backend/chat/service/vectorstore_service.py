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

from backend.adapters.repository import Repository
from backend.chat.model import (
    VectorStoreConfig,
    VectorstoreConfigBase,
    VectorStoreConfigUpdate,
    VectorStoreProvider,
    VectorStoreStatus,
)
from backend.core import get_settings
from backend.core.exceptions import MissingConfigError


class VectorStoreRepo(Repository[VectorStoreConfig, VectorStoreConfigUpdate]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, VectorStoreConfig)


class VectorStoreService:
    "Service focused on managing vectorstores"

    def __init__(self, session: Session) -> None:
        self._session = session
        self._vs = VectorStoreRepo(session)

    async def create(self, data: VectorstoreConfigBase) -> VectorStoreConfig:
        """Save the vector-store configuration."""
        record = VectorStoreConfig.model_validate(
            data,
            update={
                "collection_name": self.normalize_name(data.collection_name),
                "namespace_key": self.normalize_name(data.namespace_key),
                "status": VectorStoreStatus.READY,
            },
        )
        try:
            await self._vs.create(record)
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        return record

    async def get_config(self, vid: UUID) -> VectorStoreConfig:
        record = await self._vs.get(vid)
        if record is None:
            raise LookupError(f"Vector-store configuration {vid} not found")
        return record

    async def get_vs(self, vid: UUID, *, async_mode: bool = False) -> VectorStore:
        record = await self.get_config(vid)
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
                api_endpoint=endpoint,
                token=token,
            )
        else:
            raise ValueError(f"Unsupported vector-store provider: {record.provider}")

        api_key = settings.GOOGLE_API_KEY
        if not api_key or not api_key.strip():
            raise MissingConfigError("GOOGLE_API_KEY must be configured")
        embeddings = build_embeddings(
            GeminiEmbeddingConfig(model=record.embedding_model),
            api_key=api_key,
        )
        return build_vector_store(config, embeddings=embeddings)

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
