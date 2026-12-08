"""Provider-specific vector-store configuration and construction."""

from typing import Annotated, Literal

from langchain_astradb import AstraDBVectorStore
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStore
from langchain_postgres import PGVector
from pydantic import BaseModel, Field, HttpUrl, field_validator
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

from .common import NonBlank


class PostgresConfig(BaseModel):
    provider: Literal["postgres"] = "postgres"
    collection_name: NonBlank
    connection: NonBlank
    async_mode: bool = False

    @field_validator("connection")
    @classmethod
    def validate_connection(cls, value: str) -> str:
        try:
            url = make_url(value)
        except (ArgumentError, ValueError) as exc:
            raise ValueError("Malformed PostgreSQL connection URL") from exc

        if url.get_backend_name() != "postgresql":
            raise ValueError("PGVector requires a PostgreSQL database")

        return url.set(drivername="postgresql+psycopg").render_as_string(
            hide_password=False
        )


class AstraConfig(BaseModel):
    provider: Literal["astra"] = "astra"
    collection_name: NonBlank
    api_endpoint: HttpUrl
    token: NonBlank = Field(repr=False)

    @field_validator("api_endpoint")
    @classmethod
    def require_https(cls, value: HttpUrl) -> HttpUrl:
        if value.scheme != "https":
            raise ValueError("Astra endpoint must use HTTPS")
        return value


VectorStoreConfig = Annotated[
    PostgresConfig | AstraConfig,
    Field(discriminator="provider"),
]


def build_vector_store(
    config: VectorStoreConfig,
    *,
    embeddings: Embeddings,
) -> VectorStore:
    if isinstance(config, PostgresConfig):
        return PGVector(
            embeddings=embeddings,
            collection_name=config.collection_name,
            connection=config.connection,
            use_jsonb=True,
            async_mode=config.async_mode,
        )

    if isinstance(config, AstraConfig):
        return AstraDBVectorStore(
            collection_name=config.collection_name,
            embedding=embeddings,
            api_endpoint=str(config.api_endpoint),
            token=config.token,
        )

    raise TypeError(f"Unsupported configuration: {type(config).__name__}")
