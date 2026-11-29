"""Add the quotation register and retained PDF versions."""

import sqlalchemy as sa

from alembic import op

revision = "202605310117"
down_revision = "202605310116"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quotations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("quotation_number", sa.String(120), nullable=False),
        sa.Column("client_name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("quotation_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column(
            "created_by_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "updated_by_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("record_revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("create_request_digest", sa.String(64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("length(btrim(quotation_number)) > 0", name="number_nonblank"),
        sa.CheckConstraint("length(btrim(client_name)) > 0", name="client_nonblank"),
        sa.CheckConstraint(
            "description ~ '[^[:space:]]' AND length(description) <= 4000", name="description_valid"
        ),
        sa.CheckConstraint("amount BETWEEN 0 AND 999999999999.99", name="amount_range"),
        sa.CheckConstraint("currency IN ('USD', 'LKR', 'QAR')", name="currency_valid"),
        sa.CheckConstraint("status IN ('pending', 'accepted', 'rejected')", name="status_valid"),
        sa.CheckConstraint("record_revision >= 1", name="revision_positive"),
    )
    op.create_index(
        "uq_quotations_normalized_number",
        "quotations",
        [sa.text("lower(btrim(quotation_number))")],
        unique=True,
    )
    op.create_index(
        "ix_quotations_owner_date_id", "quotations", ["created_by_id", "quotation_date", "id"]
    )
    op.create_index("ix_quotations_date_id", "quotations", ["quotation_date", "id"])
    op.create_table(
        "quotation_attachments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "quotation_id",
            sa.Uuid(),
            sa.ForeignKey("quotations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(500), nullable=False, unique=True),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(80), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column(
            "uploaded_by_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "uploaded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("upload_request_digest", sa.String(64), nullable=False),
        sa.UniqueConstraint("quotation_id", "version", name="uq_quotation_attachments_version"),
        sa.CheckConstraint("version >= 1", name="version_positive"),
        sa.CheckConstraint("mime_type = 'application/pdf'", name="pdf_only"),
        sa.CheckConstraint("size_bytes BETWEEN 1 AND 62914560", name="size_range"),
    )


def downgrade() -> None:
    op.drop_table("quotation_attachments")
    op.drop_table("quotations")
