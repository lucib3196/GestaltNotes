from collections.abc import Sequence
from uuid import UUID

from sqlmodel import Session, col, select

from backend.adapters.repository import Repository
from backend.core.pagination import PaginationOptions
from backend.feedback.models import Feedback, FeedbackFilters, FeedbackIssue


class FeedbackRepository(Repository[Feedback, Feedback]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Feedback)

    async def list_feedback(
        self,
        filters: FeedbackFilters,
        pagination: PaginationOptions,
        *,
        created_by: UUID | None = None,
    ) -> Sequence[Feedback]:
        statement = select(Feedback)

        if created_by is not None:
            statement = statement.where(col(Feedback.user_id) == created_by)
        if filters.category is not None:
            statement = statement.where(col(Feedback.category) == filters.category)
        if filters.status is not None:
            statement = statement.where(col(Feedback.status) == filters.status)
        if filters.created_from is not None:
            statement = statement.where(
                col(Feedback.created_at) >= filters.created_from
            )
        if filters.created_before is not None:
            statement = statement.where(
                col(Feedback.created_at) < filters.created_before
            )
        if filters.addressed is not None:
            addressed = col(Feedback.status).in_(["reviewed", "linked", "dismissed"])
            statement = statement.where(addressed if filters.addressed else ~addressed)
        if filters.updated_from is not None:
            statement = statement.where(
                col(Feedback.updated_at) >= filters.updated_from
            )
        if filters.updated_before is not None:
            statement = statement.where(
                col(Feedback.updated_at) < filters.updated_before
            )

        updated_at = col(Feedback.updated_at)
        feedback_id = col(Feedback.id)
        ordering = (
            (updated_at.desc(), feedback_id.desc())
            if pagination.order == "desc"
            else (updated_at.asc(), feedback_id.asc())
        )

        return self._session.exec(
            statement.order_by(*ordering)
            .offset(pagination.offset)
            .limit(pagination.limit)
        ).all()


class FeedbackIssueRepository(Repository[FeedbackIssue, FeedbackIssue]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, FeedbackIssue)
