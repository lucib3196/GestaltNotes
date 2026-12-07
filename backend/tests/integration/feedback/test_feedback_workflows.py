from unittest.mock import create_autospec

import pytest
from object_store import BlobMetadata, BlobStorage
from sqlmodel import Session

from backend.feedback.models import (
    FeedbackCategory,
    FeedbackCreate,
    FeedbackStatus,
)
from backend.feedback.repository.repository import FeedbackRepository
from backend.feedback.service.feedback_service import FeedbackService
from backend.storage.schema import FileUpload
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
        [FileUpload(filename="screen.png", data=content, content_type="image/png")]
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


async def test_delete_feedback_with_attachment_cleans_records_and_blob(
    db_session, make_user
):
    from sqlmodel import select

    from backend.feedback.models import Feedback, FeedbackAttachmentLink
    from backend.storage.models import File

    owner = await make_user()
    storage = create_autospec(BlobStorage, instance=True)
    storage.get_metadata.side_effect = lambda key: BlobMetadata(
        key=key, size=5, content_type="image/png"
    )
    service = make_service(db_session, storage)
    created = await service.create(
        owner.id,
        FeedbackCreate(description="PLAYTEST deletion"),
        [
            FileUpload(
                filename="screen.png", data=b"image", content_type="image/png"
            )
        ],
    )
    await service.delete_by_user(owner.id, created.id)
    assert db_session.get(Feedback, created.id) is None
    assert db_session.get(File, created.attachments[0].id) is None
    assert db_session.exec(select(FeedbackAttachmentLink)).all() == []
    storage.delete.assert_awaited_once()


async def test_combined_filters_apply_before_pagination(db_session, make_user):
    from datetime import UTC, datetime

    from backend.core.pagination import PaginationOptions
    from backend.feedback.models import Feedback, FeedbackFilters

    owner = await make_user()
    for index in range(25):
        db_session.add(
            Feedback(
                user_id=owner.id,
                description=f"PLAYTEST {index}",
                category=FeedbackCategory.BUG if index < 23 else FeedbackCategory.OTHER,
                status=FeedbackStatus.NEW,
                created_at=datetime(2026, 12, 1, tzinfo=UTC),
            )
        )
    db_session.commit()
    filters = FeedbackFilters(
        category=FeedbackCategory.BUG,
        addressed=False,
        created_from=datetime(2026, 12, 1, tzinfo=UTC),
        created_before=datetime(2026, 12, 2, tzinfo=UTC),
    )
    repository = FeedbackRepository(db_session)
    first = await repository.list_feedback(
        filters, PaginationOptions(offset=0, limit=20)
    )
    second = await repository.list_feedback(
        filters, PaginationOptions(offset=20, limit=20)
    )
    assert len(first) == 20
    assert len(second) == 3
    assert not {item.id for item in first} & {item.id for item in second}
    filters.addressed = True
    assert await repository.list_feedback(filters, PaginationOptions()) == []
