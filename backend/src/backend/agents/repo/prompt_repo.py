from collections.abc import Sequence
from typing import Literal
from uuid import UUID

from sqlalchemy import Select
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, col, select

from backend.accounts.models import User
from backend.adapters.repository import Repository
from backend.agents.models import Prompt, PromptSummary, PromptUpdate
from backend.agents.repo.prompt_repo import PromptRepo
from backend.chat.exceptions import PromptServiceError
from backend.core.logger import logger
from backend.core.pagination import PaginationOptions


class PromptListOptions(PaginationOptions):
    sort: Literal["updated", "created"] = "updated"


class PromptRepo(Repository[Prompt, PromptUpdate]):
    """Persist prompts within a caller-owned transaction."""

    def __init__(self, session: Session) -> None:
        super().__init__(session, Prompt)

    async def list_by_owner(
        self, owner_id: UUID, options: PromptListOptions | None = None
    ) -> Sequence[Prompt]:
        statement = (
            select(Prompt)
            .where(col(Prompt.user_id) == owner_id)
            .order_by(col(Prompt.created_at).desc(), col(Prompt.id))
        )
        return self._session.exec(statement).all()

    async def list_user_prompts_by_title(
        self, user: User, options: PromptListOptions | None = None
    ):
        stmt = select(
            Prompt.id,
            Prompt.title,
        ).where(Prompt.user_id == user.id)
        stmt = self._format_pagination(stmt, options or PromptListOptions())
        try:
            return [
                PromptSummary(
                    id=uid,
                    title=title,
                )
                for uid, title in self._session.execute(stmt).all()
            ]
        except SQLAlchemyError as exc:
            self._session.rollback()
            logger.exception("Failed to list prompts")
            raise PromptServiceError("Failed to list prompts") from exc

    def _format_pagination(self, stmt: Select, options: PromptListOptions) -> Select:
        sort_column = (
            col(Prompt.updated_at)
            if options.sort == "updated"
            else col(Prompt.created_at)
        )
        sort_order = (
            sort_column.desc() if options.order == "desc" else sort_column.asc()
        )
        return (
            stmt.order_by(sort_order, col(Prompt.id).asc())
            .offset(options.offset)
            .limit(options.limit)
        )
