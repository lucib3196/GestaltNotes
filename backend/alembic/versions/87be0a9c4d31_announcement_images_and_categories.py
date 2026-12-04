"""Add announcement categories and scoped image links.

Revision ID: 87be0a9c4d31
Revises: d03880bdf6d7
"""

import sqlalchemy as sa

from alembic import op

revision = "87be0a9c4d31"
down_revision = "d03880bdf6d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Backfill categories and create the image association table."""
    with op.batch_alter_table("announcements") as batch:
        batch.add_column(
            sa.Column(
                "category", sa.String(24), nullable=False, server_default="general"
            )
        )
        batch.create_check_constraint(
            "ck_announcements_category",
            "category IN ('general', 'feature', 'fix', 'maintenance')",
        )
    op.create_table(
        "announcement_images",
        sa.Column("announcement_id", sa.Uuid(), nullable=False),
        sa.Column("file_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["announcement_id"], ["announcements.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["file_id"], ["file.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("announcement_id", "file_id"),
        sa.UniqueConstraint("file_id"),
    )


def downgrade() -> None:
    """Drop the association table and category."""
    op.drop_table("announcement_images")
    with op.batch_alter_table("announcements") as batch:
        batch.drop_constraint("ck_announcements_category", type_="check")
        batch.drop_column("category")
