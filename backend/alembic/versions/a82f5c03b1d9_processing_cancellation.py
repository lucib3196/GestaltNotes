"""Persist processing cancellation intent and vector-write safety deadline."""

import sqlalchemy as sa

from alembic import op

revision = "a82f5c03b1d9"
down_revision = "d03880bdf6d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "processing_run",
        sa.Column(
            "cancellation_requested_at", sa.DateTime(timezone=True), nullable=True
        ),
    )
    op.add_column(
        "processing_run",
        sa.Column("write_safe_after", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("processing_run", "write_safe_after")
    op.drop_column("processing_run", "cancellation_requested_at")
