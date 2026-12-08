"""Compose course services and real repositories around external provider doubles."""

from tempfile import SpooledTemporaryFile
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, UploadFile
from fastapi.routing import APIRoute
from langchain_core.vectorstores import VectorStore
from object_store import BlobMetadata, BlobStorage

from backend.accounts.models import UserRole
from backend.courses.models import Course, CourseContentType, CourseNote, NoteBlock
from backend.courses.service.course_note_service import FileUpload
from backend.courses.vector_store.course_vector_store_service import (
    CourseVectorStoreService,
)
from backend.storage.models import File
from backend.storage.services.file_service import FileService
from backend.web.courses import dependencies
from backend.web.courses.dependencies import get_owned_course
from backend.web.courses.notes import router, upload_course_note
from tests.support.web import dependency_calls


@pytest.fixture
async def composition(db_session, make_user, make_course, mocker):
    owner = await make_user(role=UserRole.EDUCATOR)
    course = await make_course(owner)
    storage = mocker.create_autospec(BlobStorage, instance=True)
    storage.get_metadata.side_effect = lambda key: BlobMetadata(
        key=key, size=len(b"# Lecture"), content_type="text/markdown"
    )
    # Provider construction is outside these service/persistence integrations.
    stores = mocker.create_autospec(CourseVectorStoreService, instance=True)
    stores.get_vectorstore.side_effect = LookupError("Not configured")
    repo = dependencies.get_note_block_repo(db_session)
    notes = dependencies.get_course_note_repo(db_session)
    factory = dependencies.get_indexer_factory(course, stores, repo)
    blocks = dependencies.get_note_block_service(db_session, repo, factory)
    service = dependencies.get_course_note_service(
        db_session,
        FileService(storage, db_session),
        notes,
        blocks,
        dependencies.get_course_access(db_session),
    )
    return SimpleNamespace(
        owner=owner,
        course=course,
        storage=storage,
        stores=stores,
        repo=repo,
        notes=notes,
        blocks=blocks,
        service=service,
    )


@pytest.fixture
async def saved_block(composition, db_session):
    note = await composition.service.create(
        composition.owner,
        composition.course.id,
        FileUpload("note.md", b"# Lecture", "text/markdown"),
        resource_type=CourseContentType.NOTES,
    )
    block = await composition.repo.create(
        NoteBlock(
            course_note_id=note.id,
            title="Newton's laws",
            kind="lecture_summary",
            content={
                "title": "Newton's laws",
                "summary": "Force changes momentum.",
                "topics": ["Force"],
                "objectives": ["Explain Newton's laws"],
                "prerequisites": [],
                "kind": "conceptual",
            },
        )
    )
    db_session.commit()
    return block


@pytest.mark.parametrize(
    ("role", "is_owner", "expected"),
    [
        pytest.param(UserRole.EDUCATOR, True, 200, id="educator-owner"),
        pytest.param(UserRole.EDUCATOR, False, 403, id="other-educator"),
        pytest.param(UserRole.STUDENT, True, 403, id="student-owner"),
    ],
)
async def test_owned_course_requires_educator_and_ownership(
    db_session, make_user, role, is_owner, expected
):
    user = await make_user(role=role)
    owner = user if is_owner else await make_user(role=UserRole.EDUCATOR)
    course = Course(name="Course", owner_id=owner.id)
    db_session.add(course)
    db_session.commit()

    if expected == 200:
        assert await get_owned_course(course.id, db_session, user) is course
    else:
        with pytest.raises(HTTPException) as exc:
            await get_owned_course(course.id, db_session, user)
        assert exc.value.status_code == expected


async def test_composed_services_share_repository_and_session(
    composition, saved_block, db_session, mocker
):
    store = mocker.Mock(spec=VectorStore)
    store.aget_by_ids = mocker.AsyncMock(return_value=[])
    store.aadd_documents = mocker.AsyncMock(side_effect=lambda _docs, *, ids: ids)
    composition.stores.get_vectorstore.side_effect = None
    composition.stores.get_vectorstore.return_value = store
    composition.stores.get_vectorstore.assert_not_called()
    block_id = saved_block.id
    note_id = saved_block.course_note_id
    db_session.expunge_all()

    found = await composition.blocks.get(block_id)
    notes = await composition.service.list_notes(composition.course.id)
    assert found.course_note_id == note_id
    assert [note.id for note in notes] == [note_id]
    # Exercise the real block service, indexer, document builder, and repository.
    await composition.blocks.reindex(block_id)
    await composition.blocks.reindex(block_id)

    composition.stores.get_vectorstore.assert_called_once_with(
        composition.course.id, async_mode=True
    )
    assert store.aadd_documents.await_count == 2
    documents = store.aadd_documents.await_args.args[0]
    assert documents[0].id == str(block_id)
    assert "Force changes momentum." in documents[0].page_content
    assert documents[0].metadata["course_note_id"] == str(note_id)


async def test_upload_does_not_initialize_unconfigured_vectorstore(
    composition, db_session
):
    with SpooledTemporaryFile() as upload_data:
        upload_data.write(b"# Lecture")
        upload_data.seek(0)
        upload = UploadFile(filename="note.md", file=upload_data)
        result = await upload_course_note(
            composition.course.id,
            composition.owner,
            composition.service,
            upload,
            CourseContentType.NOTES,
        )

    db_session.expunge_all()
    note = db_session.get(CourseNote, result.id)
    assert note is not None
    assert note.course_id == composition.course.id
    file = db_session.get(File, note.file_id)
    assert file is not None
    assert file.owner_id == composition.owner.id
    assert file.original_name == "note.md"
    composition.stores.get_vectorstore.assert_not_called()
    composition.storage.upload.assert_awaited_once()

    route = next(
        route
        for route in router.routes
        if isinstance(route, APIRoute) and route.endpoint is upload_course_note
    )
    calls = dependency_calls(route.dependant)
    assert dependencies.get_indexer_factory in calls
    assert dependencies.get_course_vectorstore not in calls


async def test_lazy_indexer_reports_configuration_failure_when_used(
    composition, saved_block
):
    composition.stores.get_vectorstore.assert_not_called()

    with pytest.raises(HTTPException) as exc:
        await composition.blocks.reindex(saved_block.id)

    assert exc.value.status_code == 503
    composition.stores.get_vectorstore.assert_called_once_with(
        composition.course.id, async_mode=True
    )
