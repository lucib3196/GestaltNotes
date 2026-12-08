"""HTTP route assembly, loaded lazily so feature routes may import dependencies."""

from functools import lru_cache

from fastapi.routing import APIRouter


@lru_cache
def get_routes() -> list[APIRouter]:
    from backend.processing.routes.processing_runs import router as processing_router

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

    return [
        announcements_router,
        announcement_admin_router,
        files_router,
        *course_routes,
        thread_router,
        health_router,
        mcq_router,
        *account_routes,
        processing_router,
        prompt_router,
        feedback_router,
        feedback_admin_router,
    ]


def __getattr__(name: str) -> list[APIRouter]:
    if name == "ALL_ROUTES":
        return get_routes()
    raise AttributeError(name)
