"""Record the original SHA-256 for retained daily report PDFs."""

import sqlalchemy as sa

from alembic import op

revision = "202605310120"
down_revision = "202605310119"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("report_exports", sa.Column("sha256", sa.String(64)))
    op.create_check_constraint("sha256", "report_exports", "sha256 ~ '^[0-9a-f]{64}$'")

    # Earlier generation events identify the report, not an individual export.
    # Count all versions and events so a deleted or superseded version cannot
    # supply the checksum for a different retained file.
    op.execute(sa.text("""
        WITH single_exports AS (
            SELECT report_id
            FROM report_exports
            GROUP BY report_id
            HAVING count(*) = 1
        ), generation_events AS (
            SELECT log.entity_id AS report_id,
                   min(log.new_values ->> 'sha256') AS sha256,
                   min(log.created_at) AS recorded_at
            FROM activity_log AS log
            JOIN single_exports AS exports ON exports.report_id = log.entity_id
            WHERE log.entity_type = 'daily_reports' AND log.action = 'report_exports.generated'
            GROUP BY log.entity_id
            HAVING count(*) = 1
                   AND bool_and(log.deleted_at IS NULL
                                AND jsonb_typeof(log.new_values -> 'sha256') = 'string')
        )
        UPDATE report_exports AS export
        SET sha256 = event.sha256
        FROM generation_events AS event
        WHERE event.report_id = export.report_id
          AND export.status = 'ready'
          AND export.deleted_at IS NULL
          AND event.recorded_at >= export.generated_at
          AND event.sha256 ~ '^[0-9a-f]{64}$'
    """))


def downgrade() -> None:
    raise RuntimeError("Keep report export checksums during application rollback.")
