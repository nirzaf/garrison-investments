"""Let a past-dated daily report carry the engineer's reason for being late."""

import sqlalchemy as sa

from alembic import op

revision = "202612110001"
down_revision = "202605310122"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("daily_reports", sa.Column("late_reason", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("daily_reports", "late_reason")
