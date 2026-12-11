from contextlib import ExitStack
from tempfile import SpooledTemporaryFile
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import UploadFile
from object_store import BlobMetadata
from object_store.exceptions import BlobAlreadyExistsError, BlobNotFoundError
from sqlmodel import Session, select
from starlette.datastructures import Headers

from backend.accounts.models import UserRole
from backend.courses.authorization.actions import NotePolicy
from backend.courses.exceptions import CoursePermissionError
from backend.courses.models import (
    Course,
    CourseContentType,
    CourseEnrollment,
    CourseNote,
    CourseNoteUpdate,
)
from backend.courses.repo.course_notes_repo import CourseNoteRepository
from backend.courses.repo.course_repo import CourseRepo
from backend.courses.repo.enrollment_repo import EnrollmentRepo
from backend.courses.service.course_note_service import CourseNoteService
from backend.shared import Status
from backend.storage.models import File
from backend.storage.schema import FileUpload
from backend.storage.services.file_service import FileService


class MemoryBlobStorage:
    """Substitute external blob I/O; service, policy and database stay real."""

    def __init__(self):
        self.blobs = {}

    async def upload(self, key, data, content_type=None, *, overwrite=True):
        if key in self.blobs and not overwrite:
            raise BlobAlreadyExistsError(key)
        self.blobs[key] = (data, content_type)

    async def download(self, key):
        try:
            return self.blobs[key][0]
        except KeyError as exc:
            raise BlobNotFoundError(key) from exc

    async def get_metadata(self, key):
        content = await self.download(key)
        return BlobMetadata(key=key, size=len(content), content_type=self.blobs[key][1])

    async def delete(self, key):
        self.blobs.pop(key, None)


@pytest_asyncio.fixture
async def context(db_session, make_user):
    owner = await make_user(role=UserRole.EDUCATOR)
    outsider = await make_user(role=UserRole.EDUCATOR)
    student = await make_user()
    courses = CourseRepo(db_session)
    course = courses.create(Course(name="Mechanics", owner_id=owner.id))
    enrollments = EnrollmentRepo(db_session)
    enrollments.create(CourseEnrollment(student_id=student.id, course_id=course.id))
    db_session.commit()
    storage = MemoryBlobStorage()
    service = CourseNoteService(
        session=db_session,
        notes=CourseNoteRepository(db_session),
        files=FileService(storage, db_session),
        policy=NotePolicy(courses, enrollments),
    )
    return SimpleNamespace(
        service=service,
        storage=storage,
        owner=owner,
        outsider=outsider,
        student=student,
        course=course,
    )


@pytest.fixture
def upload_factory():
    with ExitStack() as files:

        def make(kind):
            if kind == "bytes":
                return FileUpload(
                    filename="lecture.pdf",
                    data=b"Lecture",
                    content_type="application/pdf",
                )
            stream = files.enter_context(SpooledTemporaryFile(max_size=1024 * 1024))
            stream.write(b"Lecture")
            stream.seek(0)
            return UploadFile(
                file=stream,
                filename="lecture.pdf",
                headers=Headers({"content-type": "application/pdf"}),
            )

        yield make


async def create_note(context, title="Lecture"):
    return await context.service.create(
        context.owner,
        context.course.id,
        FileUpload(
            filename="lecture.pdf", data=b"Lecture", content_type="application/pdf"
        ),
        resource_type=CourseContentType.LECTURE,
        title=title,
    )


@pytest.mark.parametrize("upload_kind", ["bytes", "http-upload"])
async def test_owner_creates_committed_note_and_file(
    context, test_engine, upload_factory, upload_kind
):
    note = await context.service.create(
        context.owner,
        context.course.id,
        upload_factory(upload_kind),
        resource_type=CourseContentType.LECTURE,
        title="Lecture 1",
    )
    with Session(test_engine) as reader:
        saved = reader.get(CourseNote, note.id)
        assert saved is not None
        assert saved.course_id == context.course.id
        assert saved.title == "Lecture 1"
        assert saved.resource_type == CourseContentType.LECTURE
        assert saved.status == Status.DRAFT
        file = reader.get(File, saved.file_id)
        assert file is not None
        assert file.owner_id == context.owner.id
        assert file.original_name == "lecture.pdf"
        assert file.content_type == "application/pdf"
        assert file.size_bytes == len(b"Lecture")
        assert file.storage_key.startswith(f"{context.course.storage_prefix}/notes/")
        assert context.storage.blobs[file.storage_key] == (
            b"Lecture",
            "application/pdf",
        )


async def test_creation_requires_ownership_without_an_educator_role(
    context, db_session
):
    course = Course(name="Student-owned course", owner_id=context.student.id)
    db_session.add(course)
    db_session.commit()
    note = await context.service.create(
        context.student,
        course.id,
        FileUpload(filename="note.md", data=b"Notes", content_type="text/markdown"),
        resource_type=CourseContentType.NOTES,
    )
    assert note.course_id == course.id
    assert note.title == "note.md"
    assert note.status == Status.DRAFT


@pytest.mark.parametrize("actor_name", ["outsider", "student"])
@pytest.mark.parametrize("upload_kind", ["bytes", "http-upload"])
async def test_nonowners_cannot_create_or_upload_notes(
    context, db_session, upload_factory, actor_name, upload_kind
):
    upload = upload_factory(upload_kind)
    with pytest.raises(CoursePermissionError):
        await context.service.create(
            getattr(context, actor_name),
            context.course.id,
            upload,
            resource_type=CourseContentType.LECTURE,
        )
    assert context.storage.blobs == {}
    assert db_session.exec(select(CourseNote)).all() == []
    assert db_session.exec(select(File)).all() == []
    if upload_kind == "http-upload":
        assert upload.file.tell() == 0


@pytest.mark.parametrize(
    "changes",
    [
        {"title": "Updated"},
        {"resource_type": CourseContentType.HANDOUT},
        {"title": "Updated", "resource_type": CourseContentType.HANDOUT},
    ],
    ids=["title", "resource-type", "both"],
)
async def test_owner_edits_metadata_without_replacing_file(
    context, test_engine, changes
):
    note = await create_note(context)
    await context.service.update(
        note.id, CourseNoteUpdate(**changes), user=context.owner
    )
    with Session(test_engine) as reader:
        saved = reader.get(CourseNote, note.id)
        assert saved.title == changes.get("title", "Lecture")
        assert saved.resource_type == changes.get(
            "resource_type", CourseContentType.LECTURE
        )
        assert saved.file_id == note.file_id
        assert saved.status == Status.DRAFT
        file = reader.get(File, saved.file_id)
        assert context.storage.blobs[file.storage_key][0] == b"Lecture"


async def test_owner_toggles_committed_status_in_both_directions(context, test_engine):
    note = await create_note(context)
    for expected in (Status.PUBLIC, Status.DRAFT):
        changed = await context.service.toggle_status(note.id, user=context.owner)
        assert changed.status == expected
        with Session(test_engine) as reader:
            assert reader.get(CourseNote, note.id).status == expected


async def test_owner_deletes_note_file_and_blob(context, test_engine):
    note = await create_note(context)
    note_id, file_id = note.id, note.file_id
    await context.service.delete(note_id, user=context.owner)
    with Session(test_engine) as reader:
        assert reader.get(CourseNote, note_id) is None
        assert reader.get(File, file_id) is None
    assert context.storage.blobs == {}


@pytest.mark.parametrize("actor_name", ["outsider", "student"])
@pytest.mark.parametrize("operation", ["update", "status", "delete"])
async def test_nonowners_cannot_change_public_notes(
    context, test_engine, actor_name, operation
):
    note = await create_note(context)
    await context.service.toggle_status(note.id, user=context.owner)
    actor = getattr(context, actor_name)
    original_blobs = context.storage.blobs.copy()
    if actor_name == "student":
        _, content = await context.service.download_note(note.id, user=actor)
        assert content == b"Lecture"
    with pytest.raises(CoursePermissionError):
        if operation == "update":
            await context.service.update(
                note.id, CourseNoteUpdate(title="Unwanted"), user=actor
            )
        elif operation == "status":
            await context.service.toggle_status(note.id, user=actor)
        else:
            await context.service.delete(note.id, user=actor)
    with Session(test_engine) as reader:
        saved = reader.get(CourseNote, note.id)
        assert saved.title == "Lecture"
        assert saved.resource_type == CourseContentType.LECTURE
        assert saved.status == Status.PUBLIC
        assert saved.file_id == note.file_id
        assert reader.get(File, note.file_id) is not None
    assert context.storage.blobs == original_blobs


async def test_lists_show_only_notes_the_actor_can_view(context):
    draft = await create_note(context, title="Draft")
    public = await create_note(context, title="Public")
    await context.service.toggle_status(public.id, user=context.owner)
    owned = await context.service.list_notes(context.course.id, user=context.owner)
    enrolled = await context.service.list_notes(context.course.id, user=context.student)
    outside = await context.service.list_notes(context.course.id, user=context.outsider)
    assert {note.id for note in owned} == {draft.id, public.id}
    assert [note.id for note in enrolled] == [public.id]
    assert outside == []


@pytest.mark.parametrize(
    ("actor_name", "status"),
    [("owner", Status.DRAFT), ("owner", Status.PUBLIC), ("student", Status.PUBLIC)],
)
async def test_allowed_downloads_return_the_stored_file(context, actor_name, status):
    note = await create_note(context)
    if status == Status.PUBLIC:
        await context.service.toggle_status(note.id, user=context.owner)
    file, content = await context.service.download_note(
        note.id, user=getattr(context, actor_name)
    )
    assert file.id == note.file_id
    assert file.original_name == "lecture.pdf"
    assert content == b"Lecture"


@pytest.mark.parametrize(
    ("actor_name", "status"), [("student", Status.DRAFT), ("outsider", Status.PUBLIC)]
)
async def test_disallowed_downloads_are_denied(context, actor_name, status):
    note = await create_note(context)
    if status == Status.PUBLIC:
        await context.service.toggle_status(note.id, user=context.owner)
    with pytest.raises(CoursePermissionError):
        await context.service.download_note(note.id, user=getattr(context, actor_name))
