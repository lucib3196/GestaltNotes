from unittest.mock import create_autospec

import pytest
from object_store import BlobMetadata, BlobStorage
from sqlmodel import Session

from backend.feedback.models import (
    FeedbackCategory,
    FeedbackCreate,
    FeedbackStatus,
    FeedbackUpload,
)
from backend.feedback.repository.repository import FeedbackRepository
from backend.feedback.service.feedback_service import FeedbackService
from backend.storage.services.file_service import FileService


def make_service(session, storage):
    return FeedbackService(
        session, FeedbackRepository(session), FileService(storage, session)
    )


@pytest.mark.parametrize("with_attachment", [False, True], ids=["text", "attachment"])
async def test_create_and_get_feedback(
    db_session, test_engine, make_user, with_attachment
):
    owner = await make_user()
    storage = create_autospec(BlobStorage, instance=True)
    content = b"example image"
    storage.get_metadata.side_effect = lambda key: BlobMetadata(
        key=key, size=len(content), content_type="image/png"
    )
    uploads = (
        [FeedbackUpload(filename="screen.png", data=content, content_type="image/png")]
        if with_attachment
        else []
    )

    created = await make_service(db_session, storage).create(
        owner.id,
        FeedbackCreate(
            category=FeedbackCategory.BUG,
            description="The page goes blank",
            allow_follow_up=True,
        ),
        uploads=uploads,
    )

    with Session(test_engine) as read_session:
        service = make_service(read_session, storage)
        retrieved = await service.get_feedback_by_user(owner.id, created.id)

    assert retrieved.id == created.id
    assert retrieved.user_id == owner.id
    assert retrieved.category == FeedbackCategory.BUG
    assert retrieved.description == "The page goes blank"
    assert retrieved.status == FeedbackStatus.NEW
    assert retrieved.allow_follow_up is True
    assert retrieved.attachments == created.attachments

    if with_attachment:
        (attachment,) = retrieved.attachments
        assert attachment.filename == "screen.png"
        assert attachment.content_type == "image/png"
        assert attachment.size_bytes == len(content)
        storage.upload.assert_awaited_once()
        assert storage.upload.await_args.kwargs["overwrite"] is False
    else:
        assert retrieved.attachments == []
        storage.upload.assert_not_awaited()
