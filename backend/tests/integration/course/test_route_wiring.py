from fastapi import FastAPI
from fastapi.routing import APIRoute

from backend.processing.routes.processing_runs import router as processing_router
from backend.web.accounts.dependencies import get_current_user
from backend.web.courses import course_routes
from backend.web.courses.dependencies import (
    get_owned_course_note,
    get_readable_course,
    get_readable_course_note,
)
from tests.support.web import dependency_calls


def test_route_permissions_and_registration():
    app = FastAPI()
    for router in [*course_routes, processing_router]:
        app.include_router(router)
    routes = {
        route.endpoint.__name__: route
        for route in app.routes
        if isinstance(route, APIRoute)
    }
    assert get_current_user in dependency_calls(routes["get_course"].dependant)
    assert get_readable_course in dependency_calls(routes["get_course"].dependant)
    for name in [
        "start_lecture_processing",
        "update_course_note",
        "remove_course_note",
    ]:
        assert get_owned_course_note in dependency_calls(routes[name].dependant)
    assert get_readable_course_note in dependency_calls(
        routes["get_note_overview"].dependant
    )
    assert not any("access-codes" in path for path in app.openapi()["paths"])


def test_block_reads_do_not_construct_indexing_and_mutations_are_scoped():
    from backend.web.courses import dependencies

    app = FastAPI()
    for router in [*course_routes, processing_router]:
        app.include_router(router)
    routes = {
        route.endpoint.__name__: route
        for route in app.routes
        if isinstance(route, APIRoute)
    }
    for name in ("list_note_blocks", "get_note_block"):
        calls = dependency_calls(routes[name].dependant)
        assert dependencies.get_readable_course in calls
        assert dependencies.get_note_block_service not in calls
    for name in ("update_note_block", "delete_note_block", "reindex_note_block"):
        calls = dependency_calls(routes[name].dependant)
        assert dependencies.get_owned_note_block in calls
        assert dependencies.get_owned_course in calls
    schema = app.openapi()["paths"]
    path = "/courses/notes/{course_id}/{note_id}"
    assert "get" in schema[path]
    assert schema[path]["put"]["deprecated"] is True
    assert "patch" in schema[path]
