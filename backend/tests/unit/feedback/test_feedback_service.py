from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from sqlmodel import Session

from backend.feedback.models import Feedback
from backend.feedback.repository.repository import FeedbackRepository
from backend.feedback.service.feedback_service import FeedbackService
from backend.storage.services.file_service import FileService


@pytest.fixture
def feedback_dependencies():
    session = create_autospec(Session, instance=True)
    repository = create_autospec(FeedbackRepository, instance=True)
    files = create_autospec(FileService, instance=True)
    return FeedbackService(session, repository, files), session, repository


async def test_get_feedback_raises_when_missing(feedback_dependencies):
    service, session, repository = feedback_dependencies
    feedback_id = uuid4()
    repository.get.return_value = None

    with pytest.raises(ValueError, match="Feedback does not exist"):
        await service.get_feedback(feedback_id)

    repository.get.assert_awaited_once_with(feedback_id)
    session.exec.assert_not_called()


async def test_get_feedback_by_user_rejects_non_owner(feedback_dependencies):
    service, session, repository = feedback_dependencies
    feedback = Feedback(user_id=uuid4(), description="Example")
    repository.get.return_value = feedback

    with pytest.raises(ValueError, match="owned by another user"):
        await service.get_feedback_by_user(uuid4(), feedback.id)

    session.exec.assert_not_called()


async def test_delete_rejects_non_owner_without_mutation(feedback_dependencies):
    service, session, repository = feedback_dependencies
    feedback = Feedback(user_id=uuid4(), description="Private")
    repository.get.return_value = feedback
    with pytest.raises(ValueError, match="Feedback not found"):
        await service.delete_by_user(uuid4(), feedback.id)
    session.delete.assert_not_called()
    session.commit.assert_not_called()


async def test_delete_removes_owned_feedback(feedback_dependencies):
    service, session, repository = feedback_dependencies
    feedback = Feedback(user_id=uuid4(), description="Disposable")
    repository.get.return_value = feedback
    session.exec.return_value.all.return_value = []
    await service.delete_by_user(feedback.user_id, feedback.id)
    session.delete.assert_called_once_with(feedback)
    session.commit.assert_called_once()


async def test_delete_rolls_back_when_database_commit_fails(feedback_dependencies):
    service, session, repository = feedback_dependencies
    feedback = Feedback(user_id=uuid4(), description="Disposable")
    repository.get.return_value = feedback
    session.exec.return_value.all.return_value = []
    session.commit.side_effect = RuntimeError("Commit failed")
    with pytest.raises(RuntimeError, match="Commit failed"):
        await service.delete_by_user(feedback.user_id, feedback.id)
    session.rollback.assert_called_once()
