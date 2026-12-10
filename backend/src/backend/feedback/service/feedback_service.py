import logging
from collections.abc import Generator, Sequence
from contextlib import contextmanager, suppress
from pathlib import Path
from uuid import UUID, uuid4

from object_store.exceptions import BlobStorageDeleteError
from sqlmodel import Session, select

from backend.feedback.models import (
    Feedback,
    FeedbackAttachmentLink,
    FeedbackCreate,
    FeedbackIssueLink,
    FeedbackRead,
)
from backend.feedback.repository.repository import FeedbackRepository
from backend.storage.models import File
from backend.storage.schema import FileUpload, FileUploadRead
from backend.storage.services.file_service import FileService
from backend.storage.utils import normalize_storage_key


class FeedbackService:
    def __init__(
        self, session: Session, feedback: FeedbackRepository, files: FileService
    ) -> None:
        self._session = session
        self._feedback = feedback
        self._files = files

    async def create(
        self,
        user_id: UUID,
        data: FeedbackCreate,
        uploads: Sequence[FileUpload] = (),
    ) -> FeedbackRead:
        staged_keys: list[str] = []
        files: list[File] = []

        try:
            with self._commit_or_rollback():
                record = await self._feedback.create(
                    Feedback(user_id=user_id, **data.model_dump())
                )
                for upload in uploads:
                    filename = Path(upload.filename.replace("\\", "/")).name.strip()
                    if filename in {"", ".", ".."}:
                        raise ValueError("Attachment filename is required")

                    storage_key = normalize_storage_key(
                        "feedback", str(record.id), uuid4().hex, filename
                    )
                    file = await self._files.stage_file(
                        owner=user_id,
                        storage_key=storage_key,
                        original_name=filename,
                        data=upload.data,
                        content_type=upload.content_type,
                    )
                    staged_keys.append(storage_key)
                    files.append(file)
                    self._session.add(
                        FeedbackAttachmentLink(feedback_id=record.id, file_id=file.id)
                    )

                response = self._to_read(record, files)
        except BaseException:
            for storage_key in staged_keys:
                with suppress(BlobStorageDeleteError):
                    await self._files.delete_blob(storage_key)
            raise

        return response

    async def get_feedback(self, feedback_id: UUID) -> FeedbackRead:
        feedback = await self._get_required(feedback_id)
        return self._read_with_attachments(feedback)

    async def get_feedback_by_user(
        self, user_id: UUID, feedback_id: UUID
    ) -> FeedbackRead:
        feedback = await self._get_required(feedback_id)
        if feedback.user_id != user_id:
            raise ValueError("Cannot read feedback owned by another user")
        return self._read_with_attachments(feedback)

    async def delete_by_user(self, user_id: UUID, feedback_id: UUID) -> None:
        feedback = await self._get_required(feedback_id)
        if feedback.user_id != user_id:
            raise ValueError("Feedback not found")
        files = self._session.exec(
            select(File)
            .join(FeedbackAttachmentLink, FeedbackAttachmentLink.file_id == File.id)
            .where(FeedbackAttachmentLink.feedback_id == feedback_id)
        ).all()
        with self._commit_or_rollback():
            for link in self._session.exec(
                select(FeedbackAttachmentLink).where(
                    FeedbackAttachmentLink.feedback_id == feedback_id
                )
            ).all():
                self._session.delete(link)
            for link in self._session.exec(
                select(FeedbackIssueLink).where(
                    FeedbackIssueLink.feedback_id == feedback_id
                )
            ).all():
                self._session.delete(link)
            self._session.flush()
            for file in files:
                await self._files.stage_delete_file(file.id)
            self._session.delete(feedback)
        for file in files:
            try:
                await self._files.delete_blob(file.storage_key)
            except BlobStorageDeleteError:
                logging.getLogger(__name__).exception(
                    "Feedback blob cleanup failed: %s", file.id
                )

    async def _get_required(self, feedback_id: UUID) -> Feedback:
        feedback = await self._feedback.get(feedback_id)
        if feedback is None:
            raise ValueError("Feedback does not exist")
        return feedback

    def _read_with_attachments(self, feedback: Feedback) -> FeedbackRead:
        statement = (
            select(File)
            .join(FeedbackAttachmentLink, FeedbackAttachmentLink.file_id == File.id)
            .where(FeedbackAttachmentLink.feedback_id == feedback.id)
        )
        return self._to_read(feedback, self._session.exec(statement).all())

    @staticmethod
    def _to_read(feedback: Feedback, files: Sequence[File]) -> FeedbackRead:
        return FeedbackRead(
            **feedback.model_dump(),
            attachments=[
                FileUploadRead(
                    id=file.id,
                    filename=file.original_name,
                    content_type=file.content_type,
                    size_bytes=file.size_bytes,
                )
                for file in files
            ],
        )

    @contextmanager
    def _commit_or_rollback(self) -> Generator[None]:
        try:
            yield
            self._session.commit()
        except BaseException:
            self._session.rollback()
            raise
