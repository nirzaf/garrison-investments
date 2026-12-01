"""Record provenance for generated quotation PDF versions."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "202605310119"
down_revision = "202605310118"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "quotation_attachments",
        sa.Column("source_kind", sa.String(16), nullable=False, server_default="uploaded"),
    )
    op.add_column("quotation_attachments", sa.Column("generated_from_revision", sa.Integer()))
    op.add_column("quotation_attachments", sa.Column("generation_digest", sa.String(64)))
    op.add_column("quotation_attachments", sa.Column("template_version", sa.String(40)))
    op.add_column("quotation_attachments", sa.Column("generation_snapshot", JSONB()))
    op.add_column("quotation_attachments", sa.Column("generated_at", sa.DateTime(timezone=True)))
    op.create_check_constraint(
        "pdf_provenance",
        "quotation_attachments",
        """(
            source_kind = 'uploaded'
            AND generated_from_revision IS NULL AND generation_digest IS NULL
            AND template_version IS NULL AND generation_snapshot IS NULL AND generated_at IS NULL
        ) OR (
            source_kind = 'generated'
            AND generated_from_revision IS NOT NULL AND generated_from_revision >= 1
            AND generation_digest IS NOT NULL AND generation_digest ~ '^[0-9a-f]{64}$'
            AND template_version IS NOT NULL AND length(template_version) > 0
            AND generation_snapshot IS NOT NULL AND jsonb_typeof(generation_snapshot) = 'object'
            AND octet_length(generation_snapshot::text) <= 1048576 AND generated_at IS NOT NULL
        )""",
    )


def downgrade() -> None:
    raise RuntimeError("Keep quotation PDF provenance during application rollback.")
