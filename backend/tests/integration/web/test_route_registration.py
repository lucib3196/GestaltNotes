from backend.web import ALL_ROUTES
from backend.web.annoucements.admin import router as admin_router
from backend.web.annoucements.announcements import router as user_router
from backend.web.chat.prompts import router as prompt_router


def test_routers_registered():
    assert user_router in ALL_ROUTES
    assert admin_router in ALL_ROUTES


def test_route_registered():
    assert prompt_router in ALL_ROUTES
