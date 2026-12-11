from uuid import uuid4

import pytest
from sqlmodel import Session

from backend.accounts.models import User
from backend.agents.models import Prompt, PromptUpdate
from backend.agents.repo.prompt_repo import PromptRepo


@pytest.fixture
def saved_prompt(db_session):
    owner = User(email=f"{uuid4().hex}@example.com")
    db_session.add(owner)
    db_session.flush()
    prompt = Prompt(user_id=owner.id, title="Original", content="Keep this content")
    db_session.add(prompt)
    db_session.commit()
    return prompt


@pytest.mark.parametrize("operation", ["create", "update", "update_by_id", "delete"])
@pytest.mark.parametrize("commit", [False, True], ids=["rollback", "commit"])
def test_inherited_repository_crud_leaves_transaction_to_caller(
    db_session, test_engine, saved_prompt, operation, commit
):
    repository = PromptRepo(db_session)
    prompt_id = saved_prompt.id
    if operation == "create":
        created = repository.create(
            Prompt(user_id=saved_prompt.user_id, title="Created", content="New content")
        )
        prompt_id = created.id
        assert repository.get(prompt_id).title == "Created"
    elif operation == "update":
        assert (
            repository.update(saved_prompt, PromptUpdate(title="Updated")).title
            == "Updated"
        )
    elif operation == "update_by_id":
        assert (
            repository.update_by_id(prompt_id, PromptUpdate(title="Updated")).title
            == "Updated"
        )
    else:
        repository.delete(prompt_id)
        assert repository.get(prompt_id) is None

    if commit:
        db_session.commit()
    else:
        db_session.rollback()

    with Session(test_engine) as reader:
        found = PromptRepo(reader).get(prompt_id)
        if operation == "create":
            assert (found is not None) == commit
            if found is not None:
                assert found.title == "Created"
        elif operation == "delete" and commit:
            assert found is None
        else:
            assert found is not None
            assert found.title == ("Updated" if commit else "Original")
            assert found.content == "Keep this content"
