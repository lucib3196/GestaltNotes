from uuid import uuid4

import pytest
import pytest_asyncio

from backend.agents.models import Prompt
from backend.agents.repo.prompt_repo import PromptRepo

pytestmark = pytest.mark.asyncio


@pytest.fixture
def repo(db_session):
    return PromptRepo(db_session)


@pytest_asyncio.fixture
async def saved_prompts(repo, make_user):
    owner = await make_user()
    other_user = await make_user()

    owned = [
        Prompt(
            title="Study guide",
            content="Summarize the notes.",
            user_id=owner.id,
        ),
        Prompt(
            title="Review questions",
            content="Generate review questions.",
            user_id=owner.id,
        ),
    ]
    other_prompt = Prompt(
        title="Study guide",
        content="Another user's private prompt.",
        user_id=other_user.id,
    )

    for prompt in [*owned, other_prompt]:
        await repo.create(prompt)

    return owner, owned


async def test_list_by_owner_returns_only_that_users_prompts(repo, saved_prompts):
    owner, owned = saved_prompts

    prompts = await repo.list_by_owner(owner.id)

    assert {prompt.id for prompt in prompts} == {prompt.id for prompt in owned}
    assert all(prompt.user_id == owner.id for prompt in prompts)


async def test_list_by_owner_returns_empty_when_user_has_no_prompts(
    repo, saved_prompts
):
    prompts = await repo.list_by_owner(uuid4())

    assert list(prompts) == []


async def test_prompt_summaries_include_only_owners_ids_and_titles(repo, saved_prompts):
    owner, owned = saved_prompts

    summaries = await repo.list_user_prompts_by_title(owner)

    assert {summary.id: summary.model_dump() for summary in summaries} == {
        prompt.id: {"id": prompt.id, "title": prompt.title} for prompt in owned
    }
