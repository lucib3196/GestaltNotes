from uuid import UUID

from backend.core.pagination import PaginationOptions
from backend.feedback.models import FeedbackFilters, FeedbackSummary
from backend.feedback.repository.repository import FeedbackRepository


class FeedbackListService:
    def __init__(self, feedback: FeedbackRepository) -> None:
        self._feedback = feedback

    async def list_feedback_for_user(
        self,
        user_id: UUID,
        filters: FeedbackFilters,
        pagination: PaginationOptions,
    ) -> list[FeedbackSummary]:
        return await self.list_feedback(filters, pagination, created_by=user_id)

    async def list_feedback(
        self,
        filters: FeedbackFilters,
        pagination: PaginationOptions,
        *,
        created_by: UUID | None = None,
    ) -> list[FeedbackSummary]:
        """List submissions for a caller authorized to review feedback."""
        rows = await self._feedback.list_feedback(
            filters, pagination, created_by=created_by
        )
        return [
            FeedbackSummary.model_validate(row, from_attributes=True) for row in rows
        ]
