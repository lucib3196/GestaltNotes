# from types import SimpleNamespace
# from unittest.mock import AsyncMock, Mock
# from uuid import uuid4

# from backend.courses.models import (
#     CourseContentType,
#     CourseNote,
# )
# from backend.processing.routes.processing_runs import start_lecture_processing


# def test_processing_uses_validated_note_and_course(monkeypatch):
#     from backend.processing.routes import processing_runs
#     from backend.storage.models import File

#     note = CourseNote(
#         course_id=uuid4(),
#         file_id=uuid4(),
#         title="Note",
#         resource_type=CourseContentType.NOTES,
#     )
#     note.file = File(
#         id=note.file_id,
#         owner_id=uuid4(),
#         original_name="lecture.pdf",
#         storage_key="lecture.pdf",
#         content_type="application/pdf",
#     )
#     task = Mock(return_value=SimpleNamespace(id="task-id"))
#     monkeypatch.setattr(processing_runs.process_lecture_file, "apply_async", task)
#     run = SimpleNamespace(
#         id=uuid4(), celery_task_id=uuid4(), task_type="lecture_processing"
#     )
#     reservation = Mock(return_value=run)
#     monkeypatch.setattr(processing_runs, "reserve_run", reservation)
#     session = Mock()
#     result = start_lecture_processing(session, note)
#     reservation.assert_called_once_with(session, note.id, reembed=False)
#     assert result["task_id"] == str(run.celery_task_id)
#     task.assert_called_once_with(
#         args=[
#             {
#                 "course_id": str(note.course_id),
#                 "note_id": str(note.id),
#                 "file_id": str(note.file_id),
#             },
#             str(run.id),
#         ],
#         task_id=str(run.celery_task_id),
#     )


# async def test_processing_history_forwards_filters():
#     from backend.processing.models import ProcessingStatus
#     from backend.processing.routes.processing_runs import list_processing_runs

#     service = SimpleNamespace(list_runs=AsyncMock(return_value=[]))
#     note_id = uuid4()
#     statuses = [ProcessingStatus.FAILURE]
#     assert (
#         await list_processing_runs(
#             note_id, service, Mock(), order="oldest", limit=5, statuses=statuses
#         )
#         == []
#     )
#     service.list_runs.assert_awaited_once_with(
#         note_id, order="oldest", limit=5, statuses=statuses
#     )
