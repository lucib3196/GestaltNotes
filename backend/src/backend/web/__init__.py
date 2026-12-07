from backend.processing.routes.tasks import router as tasks_router

from .accounts import account_routes
from .annoucements.admin import router as announcement_admin_router
from .annoucements.announcements import router as announcements_router
from .chat.prompts import router as prompt_router
from .chat.thread import router as thread_router
from .courses import course_routes
from .feedback.routes import admin_router as feedback_admin_router
from .feedback.routes import router as feedback_router
from .generated_content.mcq import router as mcq_router
from .health.health import router as health_router
from .storage.files import router as files_router

ALL_ROUTES = [
    announcements_router,
    announcement_admin_router,
    files_router,
    *course_routes,
    thread_router,
    health_router,
    mcq_router,
    health_router,
    *account_routes,
    tasks_router,
    prompt_router,
    feedback_router,
    feedback_admin_router,
]
