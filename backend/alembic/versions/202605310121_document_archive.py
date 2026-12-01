"""Add a document version archive catalogue and append-only receipts."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "202605310121"
down_revision = "202605310120"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_document_versions_id_document_id", "document_versions", ["id", "document_id"]
    )
    op.create_table(
        "document_archive",
        sa.Column("document_version_id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("source_bucket", sa.String(255), nullable=False),
        sa.Column("source_key", sa.String(500), nullable=False),
        sa.Column("source_size", sa.BigInteger(), nullable=False),
        sa.Column("source_mime", sa.String(80), nullable=False),
        sa.Column("source_sha256", sa.String(64)),
        sa.Column("source_etag", sa.String(255)),
        sa.Column("source_version_id", sa.String(255)),
        sa.Column("source_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_fingerprint", sa.String(64), nullable=False),
        sa.Column("tenant_id", sa.String(255), nullable=False),
        sa.Column("site_id", sa.String(255), nullable=False),
        sa.Column("list_id", sa.String(255), nullable=False),
        sa.Column("drive_id", sa.String(255), nullable=False),
        sa.Column("parent_folder_id", sa.String(255), nullable=False),
        sa.Column("remote_name", sa.String(255), nullable=False),
        sa.Column("remote_item_id", sa.String(255)),
        sa.Column("remote_etag", sa.String(255)),
        sa.Column("remote_size", sa.BigInteger()),
        sa.Column("remote_sha256", sa.String(64)),
        sa.Column("policy_revision", sa.String(100), nullable=False),
        sa.Column("policy_digest", sa.String(64), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("last_verification_result", sa.String(80)),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("claim_id", sa.Uuid()),
        sa.Column("claim_expires_at", sa.DateTime(timezone=True)),
        sa.Column("batch_id", sa.String(64), nullable=False),
        sa.Column("receipt_digest", sa.String(64)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ("document_version_id", "document_id"),
            ("document_versions.id", "document_versions.document_id"),
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "tenant_id", "drive_id", "remote_item_id", name="uq_document_archive_remote_item"
        ),
        sa.UniqueConstraint(
            "tenant_id",
            "drive_id",
            "parent_folder_id",
            "remote_name",
            name="uq_document_archive_remote_name",
        ),
        sa.CheckConstraint(
            "state IN ('copying', 'verified_copy', 'copy_failed', 'reclaim_pending', "
            "'archived_only', 'rehydrating', 'restored_live')",
            name="state",
        ),
        sa.CheckConstraint("source_size >= 0 AND remote_size >= 0", name="nonnegative_size"),
        sa.CheckConstraint("(claim_id IS NULL) = (claim_expires_at IS NULL)", name="claim_pair"),
        sa.CheckConstraint(
            "state IN ('copying', 'copy_failed') OR ("
            "source_sha256 IS NOT NULL AND remote_item_id IS NOT NULL AND remote_etag IS NOT NULL "
            "AND remote_size IS NOT NULL AND remote_size = source_size "
            "AND remote_sha256 IS NOT NULL "
            "AND remote_sha256 = source_sha256 AND verified_at IS NOT NULL "
            "AND last_verification_result IS NOT NULL AND receipt_digest IS NOT NULL)",
            name="verified_metadata",
        ),
        *(
            sa.CheckConstraint(f"{field} ~ '^[0-9a-f]{{64}}$'", name=field)
            for field in (
                "source_sha256",
                "source_fingerprint",
                "remote_sha256",
                "policy_digest",
                "receipt_digest",
            )
        ),
    )
    op.create_table(
        "document_archive_events",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("document_version_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("operator_id", sa.String(255), nullable=False),
        sa.Column("approval_id", sa.String(255), nullable=False),
        sa.Column("batch_id", sa.String(64), nullable=False),
        sa.Column("policy_digest", sa.String(64), nullable=False),
        sa.Column("receipt_digest", sa.String(64), nullable=False),
        sa.Column("receipt", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(
            ("document_version_id",), ("document_archive.document_version_id",), ondelete="RESTRICT"
        ),
        sa.CheckConstraint("policy_digest ~ '^[0-9a-f]{64}$'", name="policy_digest"),
        sa.CheckConstraint("receipt_digest ~ '^[0-9a-f]{64}$'", name="receipt_digest"),
    )
    op.create_index(
        "ix_document_archive_events_document_version_id",
        "document_archive_events",
        ["document_version_id"],
    )
    op.execute("""
        CREATE FUNCTION preserve_document_archive_source() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF ROW(NEW.document_version_id, NEW.document_id, NEW.source_bucket, NEW.source_key,
                   NEW.source_size, NEW.source_mime, NEW.source_etag, NEW.source_version_id,
                   NEW.source_timestamp, NEW.source_fingerprint)
                IS DISTINCT FROM
                ROW(OLD.document_version_id, OLD.document_id, OLD.source_bucket, OLD.source_key,
                   OLD.source_size, OLD.source_mime, OLD.source_etag, OLD.source_version_id,
                   OLD.source_timestamp, OLD.source_fingerprint)
                OR (OLD.source_sha256 IS NOT NULL
                    AND NEW.source_sha256 IS DISTINCT FROM OLD.source_sha256)
            THEN
                RAISE EXCEPTION 'Document archive source identity is immutable.';
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER document_archive_source_immutable
        BEFORE UPDATE ON document_archive
        FOR EACH ROW EXECUTE FUNCTION preserve_document_archive_source()
    """)
    op.execute("""
        CREATE FUNCTION reject_document_archive_event_change() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Document archive events are append-only.';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER document_archive_events_append_only
        BEFORE UPDATE OR DELETE ON document_archive_events
        FOR EACH ROW EXECUTE FUNCTION reject_document_archive_event_change()
    """)
    op.execute("""
        CREATE TRIGGER document_archive_events_no_truncate
        BEFORE TRUNCATE ON document_archive_events
        FOR EACH STATEMENT EXECUTE FUNCTION reject_document_archive_event_change()
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Keep the document archive catalogue and receipts during application rollback."
    )
