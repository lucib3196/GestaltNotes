from typing import Annotated

from fastapi import Depends

from backend.database import SessionDep
from backend.feedback.repository.repository import FeedbackRepository
from backend.feedback.service.feedback_list_service import FeedbackListService
from backend.feedback.service.feedback_service import FeedbackService
from backend.web.storage.dependency import FileServiceDep


def get_feedback_repository(session: SessionDep) -> FeedbackRepository:
    return FeedbackRepository(session)


FeedbackRepositoryDep = Annotated[FeedbackRepository, Depends(get_feedback_repository)]


def get_feedback_service(
    session: SessionDep,
    repository: FeedbackRepositoryDep,
    files: FileServiceDep,
) -> FeedbackService:
    return FeedbackService(session, repository, files)


def get_feedback_list_service(
    repository: FeedbackRepositoryDep,
) -> FeedbackListService:
    return FeedbackListService(repository)


FeedbackServiceDep = Annotated[FeedbackService, Depends(get_feedback_service)]
FeedbackListServiceDep = Annotated[
    FeedbackListService, Depends(get_feedback_list_service)
]
