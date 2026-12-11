import asyncio
import contextlib
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

from authorization import AccessDeniedError
from fastapi import UploadFile
from object_store.exceptions import BlobStorageDeleteError
from sqlmodel import Session

from backend.accounts import User
from backend.core.logger import logger
from backend.courses.authorization.actions import NoteActions, NotePolicy
from backend.courses.exceptions import CourseNoteDeletionError, CoursePermissionError
from backend.courses.models import CourseContentType, CourseNote, CourseNoteUpdate
from backend.courses.repo.course_notes_repo import CourseNoteRepository
from backend.shared import Status
from backend.storage import FileService
from backend.storage.models import File
from backend.storage.schema import FileUpload
from backend.storage.utils import normalize_storage_key


class CourseNoteService:
    """Manage notes and files with policy authorization and service-owned writes."""

    def __init__(
        self,
        session: Session,
        files: FileService,
        notes: CourseNoteRepository,
        policy: NotePolicy,
    ) -> None:
        self._session = session
        self._files = files
        self._notes = notes
        self._policy = policy

    # Writes

    async def create(
        self,
        user: User,
        course_id: UUID,
        upload: FileUpload | UploadFile,
        *,
        resource_type: CourseContentType,
        title: str | None = None,
    ) -> CourseNote:
        """Create a draft from bytes or an upload, authorizing before reading it."""
        try:
            course = self._policy.require_create(user, course_id)
        except AccessDeniedError as exc:
            raise CoursePermissionError(str(exc)) from exc

        filename = Path((upload.filename or "").replace("\\", "/")).name.strip()
        if not filename or filename in {".", ".."}:
            raise ValueError("Filename is required")
        data = upload.data if isinstance(upload, FileUpload) else await upload.read()
        if not data:
            raise ValueError("File must not be empty")
        storage_key = normalize_storage_key(
            course.storage_prefix, "notes", uuid4().hex, filename
        )

        file = None
        try:
            with self._write():
                file = await self._files.stage_file(
                    user,
                    storage_key=storage_key,
                    original_name=filename,
                    data=data,
                    content_type=upload.content_type,
                )
                return self._notes.create(
                    CourseNote(
                        course_id=course.id,
                        file_id=file.id,
                        resource_type=resource_type,
                        title=title or filename,
                    )
                )
        except BaseException:
            if file is not None:
                with contextlib.suppress(BlobStorageDeleteError):
                    await self._delete_blob_with_retry(storage_key)
            raise

    async def update(
        self,
        note_id: UUID,
        update: CourseNoteUpdate,
        *,
        user: User,
    ) -> CourseNote:
        """Authorize and save validated note metadata."""
        note = self._require_note(note_id, user, NoteActions.UPDATE)
        if any(
            value is None for value in update.model_dump(exclude_unset=True).values()
        ):
            raise ValueError("Note title and resource type cannot be null")
        with self._write():
            return self._notes.update(note, update)

    async def toggle_status(self, note_id: UUID, *, user: User) -> CourseNote:
        """Toggle an owned note between draft and public."""
        note = self._require_note(note_id, user, NoteActions.UPDATE)
        status = Status.PUBLIC if note.status == Status.DRAFT else Status.DRAFT
        with self._write():
            return self._notes.set_status(note, status)

    async def delete(self, note_id: UUID, *, user: User) -> None:
        """Commit note and file deletion, then remove the stored blob."""
        note = self._require_note(note_id, user, NoteActions.DELETE)
        with self._write():
            self._notes.delete(note_id)
            file = await self._files.stage_delete_file(note.file_id)
            storage_key = file.storage_key
        try:
            await self._delete_blob_with_retry(storage_key)
        except BlobStorageDeleteError as exc:
            raise CourseNoteDeletionError(
                "Lecture materials were removed, but deleting the stored file failed. "
                "Refresh the list."
            ) from exc

    async def list_notes(self, course_id: UUID, *, user: User) -> list[CourseNote]:
        """List only notes the acting user may view."""
        return [
            note
            for note in self._notes.list_by_course(course_id)
            if self._policy.allows(user, note, NoteActions.VIEW)
        ]

    async def download_note(self, note_id: UUID, *, user: User) -> tuple[File, bytes]:
        """Authorize the note before reading its file from storage."""
        note = self._require_note(note_id, user, NoteActions.DOWNLOAD)
        return await self._files.download_file(note.file_id)

    # Internal helpers

    def _require_note(
        self, note_id: UUID, user: User, action: NoteActions
    ) -> CourseNote:
        note = self._notes.get_required(note_id)
        try:
            self._policy.require(user, note, action)
        except AccessDeniedError as exc:
            raise CoursePermissionError(str(exc)) from exc
        return note

    @contextmanager
    def _write(self) -> Generator[None]:
        """Commit staged writes or roll back if the operation is interrupted."""
        try:
            yield
            self._session.commit()
        except BaseException:
            self._session.rollback()
            raise

    async def _delete_blob_with_retry(self, storage_key: str) -> None:
        """Retry temporary storage deletion failures up to three attempts."""
        for attempt in range(3):
            try:
                await self._files.delete_blob(storage_key)
                return
            except BlobStorageDeleteError:
                if attempt == 2:
                    logger.exception("Blob cleanup failed: storage_key=%s", storage_key)
                    raise
                await asyncio.sleep(0.1 * (2**attempt))
