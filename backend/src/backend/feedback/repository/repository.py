from backend.adapters.repository import Repository
from backend.feedback.models import Feedback, FeedbackIssue
from sqlmodel import Session


class FeedbackRepository(Repository[Feedback, Feedback]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, Feedback)


class FeedbackIssueRepository(Repository[FeedbackIssue, FeedbackIssue]):
    def __init__(self, session: Session) -> None:
        super().__init__(session, FeedbackIssue)
