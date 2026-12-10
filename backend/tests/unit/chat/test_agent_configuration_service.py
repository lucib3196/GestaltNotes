from types import SimpleNamespace

import pytest
from gestalt_models.agent_config.agent_configuration import (
    AgentConfiguration as AgentConfigurationPayload,
)
from gestalt_models.agent_config.vectorstores import PostgresConfig

from backend.agents.models import AgentConfiguration, Prompt, VectorStoreConfig
from backend.agents.service import vectorstore_service
from backend.chat.service.agent_configuration import AgentConfigurationService


@pytest.fixture
async def user_and_prompts(db_session, make_user):
    user = await make_user()
    original = Prompt(title="Original", content="Explain clearly.", user_id=user.id)
    replacement = Prompt(title="Replacement", content="Ask questions.", user_id=user.id)
    vectorstore = VectorStoreConfig(
        collection_name="Biology Notes",
        namespace_key="Biology Course",
        embedding_model="gemini-embedding-001",
        provider="postgres",
        status="pending",
    )
    db_session.add_all([original, replacement, vectorstore])
    db_session.flush()
    return SimpleNamespace(
        user=user, original=original, replacement=replacement, vectorstore=vectorstore
    )


@pytest.mark.asyncio
async def test_create_agent_no_vectorstore(db_session, user_and_prompts):
    prompt = user_and_prompts.original

    service = AgentConfigurationService(db_session)
    created = await service.create(
        AgentConfiguration(name="Course tutor", system_prompt_id=prompt.id)
    )
    config_id = created.id
    assert config_id
    assert created.name == "Course tutor"
    assert created.system_prompt_id == prompt.id
    assert created.vectorstore_config_id is None


@pytest.mark.asyncio
async def test_create_agent_with_vs(db_session, user_and_prompts):
    prompt = user_and_prompts.original
    vs = user_and_prompts.vectorstore

    service = AgentConfigurationService(db_session)
    created = await service.create(
        AgentConfiguration(
            name="Course tutor", system_prompt_id=prompt.id, vectorstore_config_id=vs.id
        )
    )
    config_id = created.id
    assert config_id
    assert created.name == "Course tutor"
    assert created.system_prompt_id == prompt.id
    assert created.vectorstore_config_id == vs.id


@pytest.mark.asyncio
async def test_updated_prompt_is_resolved_without_a_vector_store(
    db_session, user_and_prompts
):
    original = user_and_prompts.original
    replacement = user_and_prompts.replacement

    service = AgentConfigurationService(db_session)
    created = await service.create(
        AgentConfiguration(name="Course tutor", system_prompt_id=original.id)
    )
    config_id = created.id
    await service.update_system_prompt(config_id, replacement.id)
    db_session.commit()
    db_session.expunge_all()

    assert await service.resolve_for_run(config_id) == AgentConfigurationPayload(
        id=config_id,
        name="Course tutor",
        system_prompt="Ask questions.",
        vectorstore_config=None,
    )


@pytest.mark.asyncio
async def test_resolve_for_run_includes_vector_store_config(
    db_session, user_and_prompts, monkeypatch
):
    prompt = user_and_prompts.original
    store = user_and_prompts.vectorstore
    monkeypatch.setattr(
        vectorstore_service,
        "get_settings",
        lambda: SimpleNamespace(DATABASE_URL="postgresql://localhost/test"),
    )

    service = AgentConfigurationService(db_session)
    created = await service.create(
        AgentConfiguration(
            name="Course tutor",
            system_prompt_id=prompt.id,
            vectorstore_config_id=store.id,
        )
    )

    assert await service.resolve_for_run(created.id) == AgentConfigurationPayload(
        id=created.id,
        name="Course tutor",
        system_prompt=prompt.content,
        vectorstore_config=PostgresConfig(
            collection_name=store.collection_name,
            connection="postgresql://localhost/test",
        ),
    )
