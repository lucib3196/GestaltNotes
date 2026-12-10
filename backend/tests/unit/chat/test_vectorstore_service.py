from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from gestalt_models.agent_config.vectorstores import PostgresConfig

from backend.agents.models import VectorstoreConfigBase, VectorStoreStatus
from backend.agents.service import vectorstore_service
from backend.agents.service.vectorstore_service import VectorStoreService


@pytest.mark.parametrize(
    ("raw_name", "expected"),
    [
        ("Biology Notes", "biology_notes"),
        ("Café Study Guide", "cafe_study_guide"),
        ("123 Notes", "collection_123_notes"),
    ],
)
def test_normalize_name(db_session, raw_name, expected):
    assert VectorStoreService(db_session).normalize_name(raw_name) == expected


@pytest.mark.asyncio
async def test_create_configuration(db_session):
    service = VectorStoreService(
        db_session,
    )
    record = await service.create(
        VectorstoreConfigBase(
            collection_name="Biology Notes",
            namespace_key="Biology Course",
            embedding_model="gemini-embedding-001",
            status=VectorStoreStatus.PENDING,
        )
    )
    assert record
    assert record.status == VectorStoreStatus.READY


@pytest.mark.asyncio
async def test_get_provider_config(db_session, monkeypatch):
    settings = SimpleNamespace(
        DATABASE_URL="postgresql://localhost/test",
        GOOGLE_API_KEY="test-key",
    )
    monkeypatch.setattr(vectorstore_service, "get_settings", lambda: settings)
    service = vectorstore_service.VectorStoreService(db_session)
    record = await service.create(
        VectorstoreConfigBase(
            collection_name="Biology Notes",
            namespace_key="Biology Course",
            embedding_model="gemini-embedding-001",
            status=VectorStoreStatus.PENDING,
        )
    )
    provider_config = await service.resolve_provider_config(record.id, async_mode=True)
    assert provider_config


@pytest.mark.asyncio
async def test_build_client_uses_saved_provider_and_embedding_model(
    db_session, monkeypatch
):
    settings = SimpleNamespace(
        DATABASE_URL="postgresql://localhost/test",
        GOOGLE_API_KEY="test-key",
    )
    embedding_builder = Mock()
    client_builder = Mock()
    monkeypatch.setattr(vectorstore_service, "get_settings", lambda: settings)
    monkeypatch.setattr(vectorstore_service, "build_embeddings", embedding_builder)
    monkeypatch.setattr(vectorstore_service, "build_vector_store", client_builder)

    service = vectorstore_service.VectorStoreService(db_session)
    record = await service.create(
        VectorstoreConfigBase(
            collection_name="Biology Notes",
            namespace_key="Biology Course",
            embedding_model="gemini-embedding-001",
            status=VectorStoreStatus.PENDING,
        )
    )

    client = await service.build_client(record.id, async_mode=True)

    assert client is client_builder.return_value
    provider_config = client_builder.call_args.args[0]
    assert isinstance(provider_config, PostgresConfig)
    assert provider_config.collection_name == "biology_notes"
    assert provider_config.async_mode is True
    assert embedding_builder.call_args.args[0].model == record.embedding_model
    assert (
        client_builder.call_args.kwargs["embeddings"] is embedding_builder.return_value
    )
