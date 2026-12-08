from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.accounts.models import User
from backend.courses.models import (
    Course,
    CourseNoteUpdate,
)
from backend.courses.service.course_note_service import CourseNoteService
from backend.web.courses.dependencies import (
    get_owned_course_note,
    get_readable_course,
    get_readable_course_note,
)
from backend.web.courses.notes import get_note_overview, update_course_note


@pytest.mark.parametrize(
    ("owner", "active", "expected"),
    [
        (True, None, 200),
        (False, True, 200),
        (False, False, 403),
        (False, None, 403),
    ],
)
def test_read_access(owner, active, expected):
    user = User(email="reader@example.com")
    course = Course(name="Course", owner_id=user.id if owner else uuid4())
    session = Mock()
    enrollment = SimpleNamespace(active=active) if active is not None else None
    session.get.side_effect = [course, enrollment]
    if expected == 200:
        assert get_readable_course(course.id, session, user) is course
    else:
        with pytest.raises(HTTPException) as exc:
            get_readable_course(course.id, session, user)
        assert exc.value.status_code == expected


@pytest.mark.parametrize("owned", [False, True])
async def test_note_dependencies_scope_the_query(monkeypatch, owned):
    from backend.web.courses import dependencies

    session = Mock()
    course = Course(name="Course", owner_id=uuid4())
    note_id = uuid4()
    repository = SimpleNamespace(get_by_course_and_note=AsyncMock(return_value=None))
    monkeypatch.setattr(dependencies, "CourseNoteRepository", lambda _: repository)
    dependency = get_owned_course_note if owned else get_readable_course_note
    with pytest.raises(HTTPException) as exc:
        await dependency(note_id, course, session)
    assert exc.value.status_code == 404
    repository.get_by_course_and_note.assert_awaited_once_with(course.id, note_id)


async def test_note_overview_allows_read_dependency_without_owner_check():
    processing = SimpleNamespace(get_note_overview=AsyncMock(return_value=Mock()))
    note_id = uuid4()
    result = await get_note_overview(note_id, processing, Mock())
    assert result is processing.get_note_overview.return_value
    processing.get_note_overview.assert_awaited_once_with(note_id)


async def test_update_passes_authenticated_actor():
    service = AsyncMock(spec=CourseNoteService)
    service.to_note_read = Mock()
    note_id = uuid4()
    educator = Mock()
    update = CourseNoteUpdate(title="Updated")
    await update_course_note(note_id, educator, service, Mock(), update)
    service.update.assert_awaited_once_with(note_id, update, user=educator)


@pytest.mark.parametrize(
    "wrong_course,active,expected",
    [
        (True, False, 404),
        (False, True, 409),
        (False, False, 200),
    ],
)
async def test_block_mutation_scope_and_active_processing(
    monkeypatch, wrong_course, active, expected
):
    from backend.web.courses import dependencies

    course = SimpleNamespace(id=uuid4())
    block = SimpleNamespace(
        id=uuid4(),
        course_note_id=uuid4(),
        course_note=SimpleNamespace(course_id=uuid4() if wrong_course else course.id),
    )
    repo = SimpleNamespace(get=AsyncMock(return_value=block))
    runs = SimpleNamespace(
        get_latest_active=Mock(return_value=object() if active else None)
    )
    monkeypatch.setattr(dependencies, "NoteBlockRepo", lambda _: repo)
    monkeypatch.setattr(dependencies, "LectureProcessingRepository", lambda _: runs)
    if expected == 200:
        assert (
            await dependencies.get_owned_note_block(block.id, course, Mock()) is block
        )
    else:
        with pytest.raises(HTTPException) as exc:
            await dependencies.get_owned_note_block(block.id, course, Mock())
        assert exc.value.status_code == expected
    if wrong_course:
        runs.get_latest_active.assert_not_called()


async def test_block_mutations_delegate_to_indexing_service():
    from backend.courses.models import NoteBlockUpdate
    from backend.web.courses.note_blocks import (
        delete_note_block,
        reindex_note_block,
        update_note_block,
    )

    block = SimpleNamespace(id=uuid4())
    service = SimpleNamespace(
        update=AsyncMock(return_value=block),
        delete=AsyncMock(),
        reindex=AsyncMock(),
    )
    update = NoteBlockUpdate(title="Updated")
    assert await update_note_block(update, block, service) is block
    service.update.assert_awaited_once_with(block.id, update)
    assert (await reindex_note_block(block, service, True)).status_code == 204
    service.reindex.assert_awaited_once_with(block.id, force_recreate=True)
    assert (await delete_note_block(block, service)).status_code == 204
    service.delete.assert_awaited_once_with(block.id)


async def test_block_validation_error_returns_422():
    from backend.courses.exceptions import NoteBlockValidationError
    from backend.courses.models import NoteBlockUpdate
    from backend.web.courses.note_blocks import update_note_block

    block = SimpleNamespace(id=uuid4())
    service = SimpleNamespace(
        update=AsyncMock(side_effect=NoteBlockValidationError("Invalid content"))
    )
    with pytest.raises(HTTPException) as exc:
        await update_note_block(NoteBlockUpdate(), block, service)
    assert exc.value.status_code == 422


def test_vectorstore_dependency_selects_authorized_course():
    from backend.web.courses import dependencies

    course = SimpleNamespace(id=uuid4())
    stores = Mock()
    assert (
        dependencies.get_course_vectorstore(course, stores)
        is stores.get_vectorstore.return_value
    )
    stores.get_vectorstore.assert_called_once_with(course.id, async_mode=True)


def test_vectorstore_dependency_reports_unavailable_configuration():
    from backend.web.courses import dependencies

    course = SimpleNamespace(id=uuid4())
    stores = Mock()
    stores.get_vectorstore.side_effect = LookupError("Not configured")
    with pytest.raises(HTTPException) as exc:
        dependencies.get_course_vectorstore(course, stores)
    assert exc.value.status_code == 503
