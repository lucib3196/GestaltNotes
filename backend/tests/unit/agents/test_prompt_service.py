from uuid import uuid4

import pytest
import pytest_asyncio
from authorization import AccessDeniedError
from sqlmodel import Session

from backend.agents.authorization.gates import PromptOwnershipGate
from backend.agents.models import PromptBase, PromptUpdate
from backend.agents.repo.prompt_repo import PromptRepo
from backend.agents.service.prompt_service import PromptService
from backend.chat.exceptions import PromptNotFoundError

pytestmark = pytest.mark.asyncio


@pytest.fixture
def service(db_session):
    return PromptService(
        session=db_session,
        prompts=PromptRepo(db_session),
        access=PromptOwnershipGate(),
    )


@pytest_asyncio.fixture
async def owner(make_user):
    return await make_user()


@pytest.fixture
def prompt_data():
    return PromptBase(
        title="Study guide",
        content="Summarize the notes.",
    )


async def test_create_commits_prompt_with_authenticated_owner(
    service, owner, prompt_data, db_session, test_engine
):
    created = await service.create(prompt_data, owner)
    prompt_id = created.id
    owner_id = owner.id

    # A flush-only implementation would lose its changes here.
    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await PromptRepo(reader).get(prompt_id)

        assert stored is not None
        assert stored.title == prompt_data.title
        assert stored.content == prompt_data.content
        assert stored.user_id == owner_id


async def test_owner_can_fetch_prompt(service, owner, prompt_data, db_session):
    created = await service.create(prompt_data, owner)
    prompt_id = created.id
    db_session.expunge(created)

    retrieved = await service.get_prompt_by_id(prompt_id, owner)

    assert retrieved.id == prompt_id
    assert retrieved.user_id == owner.id
    assert retrieved.title == prompt_data.title
    assert retrieved.content == prompt_data.content


@pytest.mark.parametrize(
    ("changes", "expected_title", "expected_content"),
    [
        pytest.param(
            {"title": "Edited guide"},
            "Edited guide",
            "Summarize the notes.",
            id="title-only",
        ),
        pytest.param(
            {"content": "Generate questions."},
            "Study guide",
            "Generate questions.",
            id="content-only",
        ),
        pytest.param(
            {
                "title": "Edited guide",
                "content": "Generate questions.",
            },
            "Edited guide",
            "Generate questions.",
            id="both-fields",
        ),
    ],
)
async def test_update_commits_changes_and_preserves_ownership(
    service,
    owner,
    prompt_data,
    db_session,
    test_engine,
    changes,
    expected_title,
    expected_content,
):
    created = await service.create(prompt_data, owner)
    prompt_id = created.id
    owner_id = owner.id

    await service.update_prompt(prompt_id, PromptUpdate(**changes), owner)
    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await PromptRepo(reader).get(prompt_id)

        assert stored is not None
        assert stored.title == expected_title
        assert stored.content == expected_content
        assert stored.user_id == owner_id


async def test_delete_commits_removal(
    service, owner, prompt_data, db_session, test_engine
):
    created = await service.create(prompt_data, owner)
    prompt_id = created.id

    deleted = await service.delete_prompt(prompt_id, owner)
    db_session.rollback()

    assert deleted is True
    with Session(test_engine) as reader:
        assert await PromptRepo(reader).get(prompt_id) is None


@pytest.mark.parametrize("operation", ["read", "update", "delete"])
async def test_non_owner_is_denied_and_prompt_remains_unchanged(
    service,
    owner,
    prompt_data,
    make_user,
    db_session,
    test_engine,
    operation,
):
    other_user = await make_user()
    created = await service.create(prompt_data, owner)
    prompt_id = created.id
    owner_id = owner.id

    with pytest.raises(AccessDeniedError):
        if operation == "read":
            await service.get_prompt_by_id(prompt_id, other_user)
        elif operation == "update":
            await service.update_prompt(
                prompt_id,
                PromptUpdate(content="Unauthorized change."),
                other_user,
            )
        else:
            await service.delete_prompt(prompt_id, other_user)

    db_session.rollback()

    with Session(test_engine) as reader:
        stored = await PromptRepo(reader).get(prompt_id)

        assert stored is not None
        assert stored.title == prompt_data.title
        assert stored.content == prompt_data.content
        assert stored.user_id == owner_id


async def test_fetch_missing_prompt_raises_not_found(service, owner):
    with pytest.raises(PromptNotFoundError):
        await service.get_prompt_by_id(uuid4(), owner)
