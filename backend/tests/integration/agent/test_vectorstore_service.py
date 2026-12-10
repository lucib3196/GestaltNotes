from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
import pytest_asyncio
from authorization import AccessDeniedError
from gestalt_models.agent_config.embeddings import GeminiEmbeddingConfig
from gestalt_models.agent_config.vectorstores import PostgresConfig
from sqlmodel import Session

from backend.agents.authorization.gates import VectorStoreOwnershipGate
from backend.agents.models import VectorstoreConfigBase, VectorStoreStatus
from backend.agents.repo.vectorstore_config_repo import VectorStoreConfigRepo
from backend.agents.service import vectorstore_service
from backend.agents.service.vectorstore_service import VectorStoreService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def service(db_session):
    return VectorStoreService(
        session=db_session,
        vs=VectorStoreConfigRepo(db_session),
        access=VectorStoreOwnershipGate(),
    )


@pytest_asyncio.fixture
async def owner(make_user):
    return await make_user()


@pytest.fixture
def config_data():
    return VectorstoreConfigBase(
        collection_name="Biology Notes",
        namespace_key="Biology Course",
        embedding_model="gemini-embedding-001",
    )


@pytest_asyncio.fixture
async def saved_config(service, owner, config_data, db_session):
    record = await service.create(config_data, owner)
    db_session.expunge(record)
    return record


@pytest.fixture
def builders(monkeypatch):
    settings = SimpleNamespace(
        DATABASE_URL="postgresql://localhost/test",
        GOOGLE_API_KEY="test-key",
    )
    embeddings = Mock()
    vectorstore = Mock()

    monkeypatch.setattr(vectorstore_service, "get_settings", lambda: settings)
    monkeypatch.setattr(vectorstore_service, "build_embeddings", embeddings)
    monkeypatch.setattr(vectorstore_service, "build_vector_store", vectorstore)

    return SimpleNamespace(
        settings=settings,
        embeddings=embeddings,
        vectorstore=vectorstore,
    )


async def test_create_commits_configuration_for_owner(
    service, owner, config_data, db_session, test_engine
):
    record = await service.create(config_data, owner)
    config_id = record.id
    owner_id = owner.id

    # Discard uncommitted work to verify create() actually committed.
    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await VectorStoreConfigRepo(reader).get(config_id)

        assert stored is not None
        assert stored.user_id == owner_id
        assert stored.collection_name == "biology_notes"
        assert stored.namespace_key == "biology_course"
        assert stored.embedding_model == config_data.embedding_model
        assert stored.status == VectorStoreStatus.READY


async def test_owner_can_get_saved_configuration(service, owner, saved_config):
    retrieved = await service.get_config(saved_config.id, owner)

    assert retrieved.id == saved_config.id
    assert retrieved.user_id == owner.id
    assert retrieved.collection_name == "biology_notes"


@pytest.mark.parametrize(
    ("options", "expected_async_mode"),
    [
        pytest.param({}, False, id="default-sync"),
        pytest.param({"async_mode": True}, True, id="async"),
    ],
)
async def test_build_client_uses_saved_configuration_and_returns_client(
    service,
    owner,
    saved_config,
    builders,
    options,
    expected_async_mode,
):
    client = await service.build_client(saved_config.id, owner, **options)

    builders.embeddings.assert_called_once_with(
        GeminiEmbeddingConfig(model=saved_config.embedding_model),
        api_key=builders.settings.GOOGLE_API_KEY,
    )
    builders.vectorstore.assert_called_once_with(
        PostgresConfig(
            collection_name=saved_config.collection_name,
            connection=builders.settings.DATABASE_URL,
            async_mode=expected_async_mode,
        ),
        embeddings=builders.embeddings.return_value,
    )
    assert client is builders.vectorstore.return_value


async def test_non_owner_cannot_get_configuration(service, saved_config, make_user):
    other_user = await make_user()

    with pytest.raises(AccessDeniedError):
        await service.get_config(saved_config.id, other_user)


async def test_non_owner_cannot_initialize_client(
    service, saved_config, make_user, builders
):
    other_user = await make_user()

    with pytest.raises(AccessDeniedError):
        await service.build_client(saved_config.id, other_user)

    builders.embeddings.assert_not_called()
    builders.vectorstore.assert_not_called()


async def test_missing_configuration_does_not_initialize_client(
    service, owner, builders
):
    with pytest.raises(LookupError, match="not found"):
        await service.build_client(uuid4(), owner)

    builders.embeddings.assert_not_called()
    builders.vectorstore.assert_not_called()
