from .chat_context import router as chat_context_router
from .courses import router as course_router
from .enrollments import router as enrollment_router
from .note_blocks import router as note_blocks_router
from .notes import router as notes_router

course_routes = [
    course_router,
    notes_router,
    note_blocks_router,
    enrollment_router,
    chat_context_router,
]
