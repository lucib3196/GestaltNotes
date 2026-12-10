from types import SimpleNamespace

import pytest
import pytest_asyncio
from authorization import AccessDeniedError
from sqlmodel import Session

from backend.agents.authorization.gates import (
    AgentConfigurationOwnershipGate,
    PromptOwnershipGate,
    VectorStoreOwnershipGate,
)
from backend.agents.configuration.agent_configuration import (
    AgentConfigurationService,
)
from backend.agents.models import (
    AgentConfigurationCreate,
    AgentConfigurationUpdate,
    PromptBase,
    VectorstoreConfigBase,
)
from backend.agents.repo.agent_configuration_repo import AgentConfigurationRepo
from backend.agents.repo.prompt_repo import PromptRepo
from backend.agents.repo.vectorstore_config_repo import VectorStoreConfigRepo
from backend.agents.service.prompt_service import PromptService
from backend.agents.service.vectorstore_service import VectorStoreService

pytestmark = pytest.mark.asyncio


@pytest.fixture
def services(db_session):
    prompts = PromptService(
        session=db_session,
        prompts=PromptRepo(db_session),
        access=PromptOwnershipGate(),
    )
    stores = VectorStoreService(
        session=db_session,
        vs=VectorStoreConfigRepo(db_session),
        access=VectorStoreOwnershipGate(),
    )
    agents = AgentConfigurationService(
        session=db_session,
        agents=AgentConfigurationRepo(db_session),
        prompts=prompts,
        stores=stores,
        access=AgentConfigurationOwnershipGate(),
    )
    return SimpleNamespace(
        agents=agents,
        prompts=prompts,
        stores=stores,
    )


@pytest_asyncio.fixture
async def owner(make_user):
    return await make_user()


@pytest_asyncio.fixture
async def agent(services, owner):
    return await services.agents.create(
        AgentConfigurationCreate(
            name="Course tutor",
            description="Answer course questions.",
        ),
        owner,
    )


@pytest.fixture
def store_data():
    return VectorstoreConfigBase(
        collection_name="Tutor Notes",
        namespace_key="Course",
        embedding_model="gemini-embedding-001",
    )


async def test_create_commits_agent_without_prompt_or_vectorstore(
    agent, owner, db_session, test_engine
):
    agent_id = agent.id
    owner_id = owner.id
    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await AgentConfigurationRepo(reader).get(agent_id)

        assert stored is not None
        assert stored.owner_id == owner_id
        assert stored.name == "Course tutor"
        assert stored.description == "Answer course questions."
        assert stored.system_prompt_id is None
        assert stored.vectorstore_config_id is None


@pytest.mark.parametrize(
    ("with_prompt", "with_vectorstore"),
    [
        pytest.param(True, False, id="prompt-only"),
        pytest.param(False, True, id="vectorstore-only"),
        pytest.param(True, True, id="both"),
    ],
)
async def test_assign_owned_resources_commits_references(
    services,
    agent,
    owner,
    store_data,
    db_session,
    test_engine,
    with_prompt,
    with_vectorstore,
):
    changes = {}

    if with_prompt:
        prompt = await services.prompts.create(
            PromptBase(title="Instructions", content="Explain clearly."),
            owner,
        )
        changes["system_prompt_id"] = prompt.id

    if with_vectorstore:
        store = await services.stores.create(store_data, owner)
        changes["vectorstore_config_id"] = store.id

    agent_id = agent.id
    await services.agents.update(
        agent_id,
        AgentConfigurationUpdate(**changes),
        owner,
    )
    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await AgentConfigurationRepo(reader).get(agent_id)

        assert stored is not None
        assert stored.system_prompt_id == changes.get("system_prompt_id")
        assert stored.vectorstore_config_id == changes.get("vectorstore_config_id")


async def test_initialize_vectorstore_commits_store_and_attachment(
    services, agent, owner, store_data, db_session, test_engine
):
    agent_id = agent.id
    owner_id = owner.id

    store = await services.agents.initialize_vectorstore(agent_id, store_data, owner)
    store_id = store.id
    db_session.rollback()

    with Session(test_engine) as reader:
        stored_agent = await AgentConfigurationRepo(reader).get(agent_id)
        stored_store = await VectorStoreConfigRepo(reader).get(store_id)

        assert stored_agent is not None
        assert stored_store is not None
        assert stored_agent.vectorstore_config_id == store_id
        assert stored_agent.system_prompt_id is None
        assert stored_store.user_id == owner_id


@pytest.mark.parametrize("resource", ["prompt", "vectorstore"])
async def test_cannot_assign_another_users_resource(
    services,
    agent,
    owner,
    make_user,
    store_data,
    db_session,
    test_engine,
    resource,
):
    other_user = await make_user()
    changes = {"name": "Rejected edit"}

    if resource == "prompt":
        prompt = await services.prompts.create(
            PromptBase(title="Private", content="Private instructions."),
            other_user,
        )
        changes["system_prompt_id"] = prompt.id
    else:
        store = await services.stores.create(store_data, other_user)
        changes["vectorstore_config_id"] = store.id

    agent_id = agent.id

    with pytest.raises(AccessDeniedError):
        await services.agents.update(
            agent_id,
            AgentConfigurationUpdate(**changes),
            owner,
        )

    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await AgentConfigurationRepo(reader).get(agent_id)

        assert stored is not None
        assert stored.name == "Course tutor"
        assert stored.system_prompt_id is None
        assert stored.vectorstore_config_id is None


async def test_non_owner_cannot_update_agent(
    services, agent, make_user, db_session, test_engine
):
    other_user = await make_user()
    agent_id = agent.id

    with pytest.raises(AccessDeniedError):
        await services.agents.update(
            agent_id,
            AgentConfigurationUpdate(name="Unauthorized edit"),
            other_user,
        )

    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await AgentConfigurationRepo(reader).get(agent_id)

        assert stored is not None
        assert stored.name == "Course tutor"
