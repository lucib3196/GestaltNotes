from typing import Literal
from uuid import UUID

from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from backend.accounts.models import User
from backend.agents.authorization.gates import PromptOwnershipGate
from backend.agents.models import Prompt, PromptBase, PromptUpdate
from backend.agents.repo.prompt_repo import PromptRepo
from backend.chat.exceptions import PromptNotFoundError, PromptServiceError
from backend.core.logger import logger
from backend.core.pagination import PaginationOptions


class PromptListOptions(PaginationOptions):
    sort: Literal["updated", "created"] = "updated"


class PromptService:
    name = "PromptService"

    def __init__(
        self, session: Session, prompts: PromptRepo, access: PromptOwnershipGate
    ) -> None:
        self._session = session
        self._prompts = prompts
        self._access = access

    async def create(self, data: PromptBase, user: User) -> Prompt:
        try:
            prompt = await self._prompts.create(
                Prompt(
                    title=data.title,
                    content=data.content,
                    user_id=user.id,
                )
            )
            self._session.commit()
            return prompt
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.exception("Failed to create prompt")
            raise PromptServiceError("Failed to create prompt") from exc

    async def get_prompt_by_id(self, uid: UUID, user: User) -> Prompt:
        try:
            prompt = await self._prompts.get(uid)
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.exception("Failed to retrieve prompt")
            raise PromptServiceError("Failed to retrieve prompt") from exc
        if prompt is None:
            raise PromptNotFoundError(f"Prompt {uid} does not exist")
        self._access.require_owner(user, prompt)
        return prompt

    async def update_prompt(
        self, uid: UUID, update: PromptUpdate, user: User
    ) -> Prompt:
        prompt = await self.get_prompt_by_id(uid, user)
        try:
            prompt = await self._prompts.update(record=prompt, update=update)
            self._session.commit()
            return prompt
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.exception("Failed to update prompt")
            raise PromptServiceError("Failed to update prompt") from exc

    async def delete_prompt(self, uid: UUID, user: User) -> bool:
        prompt = await self.get_prompt_by_id(uid, user)
        try:
            await self._prompts.delete(prompt.id)
            self._session.commit()
            return True
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.exception("Failed to delete prompt")
            raise PromptServiceError("Failed to delete prompt") from exc
