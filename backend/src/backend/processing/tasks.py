import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid5

from celery import Task
from celery.exceptions import Ignore, Reject, Retry
from langchain.chat_models import init_chat_model
from lecture_processor.api import process_lecture
from lecture_processor.graph.context import ExtractionContext, FailureConfig
from sqlmodel import Session

from backend.core.celery_app import app
from backend.core.logger import logger
from backend.courses.models import CourseNote, NoteBlock, VectorstoreProvider
from backend.courses.repo.note_blocks_repo import NoteBlockRepo
from backend.courses.service.document_builder import NoteBlockDocumentBuilder
from backend.courses.service.note_block_service import NoteBlockService
from backend.courses.utils import parse_lecture_document
from backend.courses.vector_store.course_vector_store_service import (
    CourseVectorStoreService,
)
from backend.database.config import open_session
from backend.indexer.indexer import IndexingService
from backend.processing.resources import course_note_scope

from .lifecycle import (
    EMBED_TIME_LIMIT,
    begin_vector_write,
    complete_vector_write,
    note_mutation_lock,
    require_live_run,
)
from .models import (
    LectureProcessingInput,
    ProcessingStage,
    ProcessingStatus,
)
from .tracking import processing_state, update_run


@app.task(bind=True, pydantic=True)
def process_lecture_file(
    self: Task, data: LectureProcessingInput, run_id: str
) -> list[str]:
    """Replace the reserved job with independent, fixed-input chain steps."""
    active_run_id = UUID(run_id)
    with open_session() as session:
        require_live_run(session, active_run_id, data.note_id)
    payload = data.model_dump(mode="json")
    workflow = extract_content.si(payload, run_id).set(
        task_id=str(uuid5(active_run_id, "extract"))
    ) | embed_documents.si(payload, run_id)
    try:
        return self.replace(workflow)
    except (Ignore, Reject, Retry):
        raise
    except Exception as exc:
        update_run(
            active_run_id,
            status=ProcessingStatus.FAILURE,
            stage=ProcessingStage.VALIDATING,
            exc=exc,
        )
        raise


@app.task(bind=True, pydantic=True, soft_time_limit=570, time_limit=600)
def extract_content(self: Task, data: LectureProcessingInput, run_id: str) -> list[str]:
    """Download the source PDF, extract content, and commit validated blocks."""
    active_run_id = UUID(run_id)
    with processing_state(
        task=self, run_id=active_run_id, stage=ProcessingStage.DOWNLOADING
    ):
        with open_session() as session:
            note = session.get(CourseNote, data.note_id)
            if (
                note is None
                or note.course_id != data.course_id
                or note.file_id != data.file_id
            ):
                raise ValueError(
                    "The note does not match the requested course and file"
                )
        with course_note_scope(data.course_id) as notes:
            file, content = asyncio.run(notes.download_note(data.note_id))
        if file.content_type != "application/pdf":
            raise ValueError("Only PDF files can be processed")

    with processing_state(
        task=self, run_id=active_run_id, stage=ProcessingStage.EXTRACTING
    ):
        context = ExtractionContext(
            model=init_chat_model(
                model_provider="google_genai",
                model="gemini-3.5-flash",
                timeout=60,
                max_retries=0,
            ),
            failure=FailureConfig(policy="strict"),
        )
        with TemporaryDirectory() as temp_dir:
            pdf_path = Path(temp_dir) / Path(file.original_name).name
            pdf_path.write_bytes(content)
            result = process_lecture(source=pdf_path, context=context)
        if result is None:
            raise ValueError("Lecture extraction returned no result")

    with processing_state(
        task=self, run_id=active_run_id, stage=ProcessingStage.SAVING_BLOCKS
    ):
        blocks = parse_lecture_document(result, course_note_id=data.note_id)
        if not blocks:
            raise ValueError("Lecture extraction produced no note blocks")
        validated = []
        for block in blocks:
            candidate = NoteBlock.model_validate(block.model_dump())
            candidate.content = NoteBlockService.validate_note_block(candidate)
            validated.append(candidate)
        with open_session() as session, note_mutation_lock(session, data.note_id):
            require_live_run(session, active_run_id, data.note_id)
            existing = asyncio.run(NoteBlockRepo(session).list_by_note(data.note_id))
            if existing:
                # A redelivered chain resumes the already committed batch.
                return [str(block.id) for block in existing]
            session.add_all(validated)
            session.commit()
        block_ids = [block.id for block in validated]
        logger.info(
            "Note blocks saved: note_id=%s count=%d", data.note_id, len(block_ids)
        )
        return [str(block_id) for block_id in block_ids]


@app.task(bind=True, pydantic=True, soft_time_limit=570, time_limit=EMBED_TIME_LIMIT)
def embed_documents(self: Task, data: LectureProcessingInput, run_id: str) -> list[str]:
    """Re-embed saved blocks; may also be queued independently of extraction."""

    active_run_id = UUID(run_id)

    async def embed_saved_blocks(session: Session) -> list[str]:
        require_live_run(session, active_run_id, data.note_id)
        note = session.get(CourseNote, data.note_id)
        if (
            note is None
            or note.course_id != data.course_id
            or note.file_id != data.file_id
        ):
            raise ValueError("The note does not match the requested course and file")
        repo = NoteBlockRepo(session)
        blocks = await repo.list_by_note(data.note_id)
        if not blocks:
            raise ValueError("No saved note blocks are available to embed")
        stores = CourseVectorStoreService(session)
        config = stores.get_configuration(data.course_id)
        if config is None:
            config = stores.configure(
                data.course_id, collection_name=f"course_{data.course_id.hex}"
            )
        indexer = IndexingService(
            repo=repo,
            builder=NoteBlockDocumentBuilder(),
            vector_store=stores.get_vectorstore(data.course_id, async_mode=True),
        )
        begin_vector_write(
            session,
            active_run_id,
            data.note_id,
            postgres=config.provider == VectorstoreProvider.POSTGRES,
        )
        result = await indexer.index_many(
            [block.id for block in blocks], force_recreate=True
        )
        complete_vector_write(session, active_run_id)
        return result

    with (
        processing_state(
            task=self,
            run_id=active_run_id,
            stage=ProcessingStage.INDEXING,
            final_stage=True,
        ),
        open_session() as session,
        note_mutation_lock(session, data.note_id),
    ):
        return asyncio.run(embed_saved_blocks(session))
