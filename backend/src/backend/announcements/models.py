from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel
from sqlalchemy import CheckConstraint, Column, DateTime, String
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class AnnouncementCategory(StrEnum):
    GENERAL = "general"
    FEATURE = "feature"
    FIX = "fix"
    MAINTENANCE = "maintenance"


class AnnouncementBase(SQLModel):
    category: AnnouncementCategory = Field(default=AnnouncementCategory.GENERAL)

    title: str = Field(
        min_length=1,
        max_length=150,
        description="Short heading shown to recipients.",
    )
    message: str = Field(
        min_length=1,
        max_length=5000,
        description="Announcement content shown to recipients.",
    )
    version: str = Field(
        min_length=1,
        max_length=50,
        description="App version associated with this announcement, such as 1.2.0.",
    )
    audience_summary: str | None = Field(
        default=None,
        max_length=255,
        description="Short audience summary, such as 'All students'.",
    )
    published: bool = Field(
        default=False,
        description="Whether this announcement is visible to recipients.",
    )


class AnnoucementUpdate(SQLModel):
    category: AnnouncementCategory | None = None

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Short heading shown to recipients.",
    )
    message: str | None = Field(
        default=None,
        min_length=1,
        max_length=5000,
        description="Announcement content shown to recipients.",
    )
    version: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
        description="App version associated with this announcement, such as 1.2.0.",
    )
    published: bool = Field(
        default=False,
        description="Whether this announcement is visible to recipients.",
    )


class Announcement(AnnouncementBase, table=True):
    __tablename__ = "announcements"  # type: ignore
    __table_args__ = (
        CheckConstraint(
            "category IN ('general', 'feature', 'fix', 'maintenance')",
            name="ck_announcements_category",
        ),
    )

    category: AnnouncementCategory = Field(
        default=AnnouncementCategory.GENERAL,
        sa_column=Column(String(24), nullable=False, server_default="general"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    created_by_id: UUID | None = Field(
        default=None,
        foreign_key="user.id",
        nullable=True,
        ondelete="SET NULL",
        index=True,
    )
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=utc_now,
        ),
    )

    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=utc_now,
            onupdate=utc_now,
        ),
    )
    published_at: datetime | None = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
        description="UTC time the announcement was published.",
    )


class AnnouncementRecipient(SQLModel, table=True):
    __tablename__ = "announcement_recipients"  # type: ignore

    announcement_id: UUID = Field(
        foreign_key="announcements.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    user_id: UUID = Field(
        foreign_key="user.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    read_at: datetime | None = Field(default=None)


class AnnouncementAudiencePreview(BaseModel):
    announcement_id: UUID
    published: bool
    total_users: int
    existing_recipients: int
    new_recipients: int
    read_recipients: int
    unread_recipients: int
    conflicting_recipients: int = 0


class AnnouncementHistoryItem(BaseModel):
    announcement: Announcement
    read_at: datetime | None


class AnnouncementHistoryPage(BaseModel):
    items: list[AnnouncementHistoryItem]
    total: int
    limit: int
    offset: int


class AnnouncementImageLink(SQLModel, table=True):
    __tablename__ = "announcement_images"  # type: ignore

    announcement_id: UUID = Field(
        foreign_key="announcements.id", primary_key=True, ondelete="CASCADE"
    )
    file_id: UUID = Field(
        foreign_key="file.id", primary_key=True, unique=True, ondelete="RESTRICT"
    )


class AnnouncementImageRead(BaseModel):
    id: UUID
    file_id: UUID
    filename: str
