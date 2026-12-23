"""Let HR set rest-day attendance per calendar and final-day credit per leave policy."""

import sqlalchemy as sa

from alembic import op

revision = "202612230001"
down_revision = "202612110001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "hr_work_calendars",
        sa.Column(
            "expect_attendance_on_rest_days",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "hr_leave_policies",
        sa.Column(
            "count_last_working_day",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("hr_leave_policies", "count_last_working_day")
    op.drop_column("hr_work_calendars", "expect_attendance_on_rest_days")
