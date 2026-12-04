from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel
from sqlalchemy import DateTime, Enum, Text
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class FeedbackUpload(BaseModel):
    filename: str
    data: bytes
    content_type: str | None = None


class FeedbackUploadRead(BaseModel):
    id: UUID
    filename: str
    content_type: str | None = None
    size_bytes: int | None = None


class FeedbackStatus(StrEnum):
    NEW = "new"
    REVIEWED = "reviewed"
    NEEDS_CLARIFICATION = "needs_clarification"
    LINKED = "linked"
    DISMISSED = "dismissed"


class FeedbackCategory(StrEnum):
    BUG = "bug"
    FEATURE_REQUEST = "feature_request"
    AI_RESPONSE = "ai_response"
    USABILITY = "usability"
    OTHER = "other"


class FeedbackIssueStatus(StrEnum):
    OPEN = "open"
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class FeedbackTimestamps(SQLModel):
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
    )
    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"onupdate": utc_now},
    )


class FeedbackCreate(BaseModel):
    category: FeedbackCategory = FeedbackCategory.OTHER
    description: str
    allow_follow_up: bool = False


class Feedback(FeedbackTimestamps, table=True):
    __tablename__ = "feedback"  # type: ignore

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="user.id", index=True)
    category: FeedbackCategory = Field(
        default=FeedbackCategory.OTHER,
        sa_type=Enum(
            FeedbackCategory,
            name="feedback_category",
            values_callable=lambda category: [cat.value for cat in category],
        ),
    )
    description: str = Field(sa_type=Text)
    status: FeedbackStatus = Field(
        default=FeedbackStatus.NEW,
        sa_type=Enum(
            FeedbackStatus,
            name="feedback_status",
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
    )
    allow_follow_up: bool = False


class FeedbackFilters(BaseModel):
    category: FeedbackCategory | None = None
    status: FeedbackStatus | None = None
    created_from: AwareDatetime | None = None
    created_before: AwareDatetime | None = None
    addressed: bool | None = None
    updated_from: AwareDatetime | None = None
    updated_before: AwareDatetime | None = None


class FeedbackSummary(FeedbackCreate):
    id: UUID
    user_id: UUID
    status: FeedbackStatus
    created_at: datetime
    updated_at: datetime


class FeedbackRead(FeedbackSummary):
    attachments: list[FeedbackUploadRead] = Field(default_factory=list)


class FeedbackIssue(FeedbackTimestamps, table=True):
    __tablename__ = "feedback_issues"  # type: ignore

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    title: str
    description: str = Field(sa_type=Text)
    category: str
    priority: str
    status: FeedbackIssueStatus = Field(
        default=FeedbackIssueStatus.OPEN,
        sa_type=Enum(
            FeedbackIssueStatus,
            name="feedback_issue_status",
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
    )
    resolved_at: datetime | None = Field(
        default=None,
        sa_type=DateTime(timezone=True),
    )


class FeedbackIssueLink(SQLModel, table=True):
    __tablename__ = "feedback_issue_links"  # type: ignore

    feedback_id: UUID = Field(
        foreign_key="feedback.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    feedback_issue_id: UUID = Field(
        foreign_key="feedback_issues.id",
        primary_key=True,
        ondelete="CASCADE",
        index=True,
    )


class FeedbackAttachmentLink(SQLModel, table=True):
    __tablename__ = "feedback_attachements"  # type: ignore

    feedback_id: UUID = Field(
        foreign_key="feedback.id",
        primary_key=True,
        ondelete="RESTRICT",
    )
    file_id: UUID = Field(foreign_key="file.id", primary_key=True, ondelete="RESTRICT")
