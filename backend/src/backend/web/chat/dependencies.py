from typing import Annotated

from fastapi import Depends
from langgraph_sdk import get_client

from backend.agents.authorization.gates import PromptOwnershipGate
from backend.agents.repo.prompt_repo import PromptRepo
from backend.agents.service.prompt_service import PromptService
from backend.chat import ThreadService
from backend.core.settings import get_settings
from backend.database import SessionDep

settings = get_settings()
client = get_client(
    url=settings.LANGGRAPH_STREAM_URL,
    api_key=settings.LANGSMITH_API_KEY,
)


def get_thread_service(session: SessionDep) -> ThreadService:
    return ThreadService(session=session, client=client)


ThreadServiceDependency = Annotated[ThreadService, Depends(get_thread_service)]


def get_prompt_service(session: SessionDep) -> PromptService:
    return PromptService(
        session=session,
        prompts=PromptRepo(session),
        access=PromptOwnershipGate(),
    )


PromptServiceDep = Annotated[PromptService, Depends(get_prompt_service)]
