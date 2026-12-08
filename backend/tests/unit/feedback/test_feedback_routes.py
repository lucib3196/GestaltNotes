from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.feedback.models import Feedback, FeedbackRead
from backend.feedback.service.feedback_service import FeedbackService
from backend.storage.services.file_service import FileService
from backend.web.accounts.dependencies import get_current_user, require_admin
from backend.web.feedback.dependencies import get_feedback_service
from backend.web.feedback.routes import admin_router, router
from backend.web.storage.dependency import get_file_service


@pytest.fixture
async def routes(mocker):
    app = FastAPI()
    app.include_router(router)
    app.include_router(admin_router)
    user = SimpleNamespace(id=uuid4())
    service = mocker.create_autospec(FeedbackService, instance=True)
    files = mocker.create_autospec(FileService, instance=True)

    async def current_user():
        return user

    async def feedback_service():
        return service

    async def file_service():
        return files

    app.dependency_overrides[get_current_user] = current_user
    app.dependency_overrides[get_feedback_service] = feedback_service
    app.dependency_overrides[get_file_service] = file_service
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client, app, user, service, files


async def test_submit_images(routes):
    client, _, user, service, _ = routes
    service.create.return_value = FeedbackRead.model_validate(
        Feedback(user_id=user.id, description="Screenshot"), from_attributes=True
    )
    response = await client.post(
        "/feedback/with-images",
        data={"description": " Screenshot ", "category": "bug"},
        files=[("images", ("screen.png", b"image-data", "image/png"))],
    )
    assert response.status_code == 201
    owner, data, uploads = service.create.call_args.args
    assert owner == user.id
    assert data.description == "Screenshot"
    assert uploads[0].data == b"image-data"


@pytest.mark.parametrize(
    "description,mime,content",
    [
        (" ", "image/png", b"image"),
        ("Example", "text/html", b"html"),
        ("Example", "image/png", b""),
    ],
)
async def test_invalid_upload_does_not_create_feedback(
    routes, description, mime, content
):
    client, _, _, service, _ = routes
    response = await client.post(
        "/feedback/with-images",
        data={"description": description},
        files=[("images", ("image", content, mime))],
    )
    assert response.status_code == 422
    service.create.assert_not_called()


async def test_attachment_requires_feedback_ownership(routes):
    client, _, _, service, files = routes
    service.get_feedback_by_user.side_effect = ValueError("Not owned")
    response = await client.get(f"/feedback/{uuid4()}/attachments/{uuid4()}")
    assert response.status_code == 404
    files.download_file.assert_not_called()


async def test_attachment_must_belong_to_feedback(routes):
    client, _, user, service, files = routes
    feedback = FeedbackRead.model_validate(
        Feedback(user_id=user.id, description="Example"), from_attributes=True
    )
    service.get_feedback_by_user.return_value = feedback
    response = await client.get(f"/feedback/{feedback.id}/attachments/{uuid4()}")
    assert response.status_code == 404
    files.download_file.assert_not_called()


async def test_admin_requires_admin_role(routes):
    _, _, user, service, _ = routes
    from fastapi import HTTPException

    user.roles = []
    with pytest.raises(HTTPException) as exc:
        require_admin(user)
    assert exc.value.status_code == 403
    service.get_feedback.assert_not_called()


async def test_oversized_image_rejected_before_storage(routes):
    from fastapi import HTTPException

    from backend.web.feedback.routes import create_feedback_with_images

    _, _, user, service, _ = routes
    upload = SimpleNamespace(
        content_type="image/png",
        filename="large.png",
        read=AsyncMock(return_value=b"x" * (5 * 1024 * 1024 + 1)),
        close=AsyncMock(),
    )
    with pytest.raises(HTTPException) as exc:
        await create_feedback_with_images(service, user, "Example", images=[upload])
    assert exc.value.status_code == 422
    service.create.assert_not_called()
    upload.close.assert_awaited_once()


async def test_delete_calls_service_with_current_owner(routes):
    client, _, user, service, _ = routes
    feedback_id = uuid4()
    response = await client.delete(f"/feedback/{feedback_id}")
    assert response.status_code == 204
    service.delete_by_user.assert_awaited_once_with(user.id, feedback_id)


async def test_delete_hides_missing_or_unowned_feedback(routes):
    client, _, _, service, _ = routes
    service.delete_by_user.side_effect = ValueError("Feedback not found")
    response = await client.delete(f"/feedback/{uuid4()}")
    assert response.status_code == 404
