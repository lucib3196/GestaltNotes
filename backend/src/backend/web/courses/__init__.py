from .chat_context import router as chat_context_router
from .courses import router as course_router
from .enrollments import router as enrollment_router
from .note_blocks import router as note_blocks_router
from .notes import router as notes_router
from .processing_runs import router as processing_runs_router
from .student_courses import router as student_courses_router

course_routes = [
    course_router,
    notes_router,
    note_blocks_router,
    processing_runs_router,
    enrollment_router,
    chat_context_router,
    student_courses_router,
]
