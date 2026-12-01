import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin
from app.models.document import DocumentVersion


def archive_source_fingerprint(version: DocumentVersion) -> str | None:
    """Bind archive evidence to the original immutable version and file metadata."""
    if version.created_at is None or version.created_at.utcoffset() is None:
        return None
    payload = json.dumps(
        {
            "document_id": str(version.document_id),
            "version_id": str(version.id),
            "source_key": version.storage_path,
            "source_name": version.original_name,
            "source_mime": version.mime_type,
            "source_size": version.size_bytes,
            "created_at": version.created_at.astimezone(UTC).isoformat(),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


class DocumentArchive(TimestampMixin, Base):
    __tablename__ = "document_archive"
    __table_args__ = (
        ForeignKeyConstraint(
            ("document_version_id", "document_id"),
            ("document_versions.id", "document_versions.document_id"),
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "tenant_id", "drive_id", "remote_item_id", name="uq_document_archive_remote_item"
        ),
        UniqueConstraint(
            "tenant_id",
            "drive_id",
            "parent_folder_id",
            "remote_name",
            name="uq_document_archive_remote_name",
        ),
        CheckConstraint(
            "state IN ('copying', 'verified_copy', 'copy_failed', 'reclaim_pending', "
            "'archived_only', 'rehydrating', 'restored_live')",
            name="state",
        ),
        CheckConstraint("source_size >= 0 AND remote_size >= 0", name="nonnegative_size"),
        CheckConstraint("(claim_id IS NULL) = (claim_expires_at IS NULL)", name="claim_pair"),
        CheckConstraint(
            "state IN ('copying', 'copy_failed') OR ("
            "source_sha256 IS NOT NULL AND remote_item_id IS NOT NULL AND remote_etag IS NOT NULL "
            "AND remote_size IS NOT NULL AND remote_size = source_size "
            "AND remote_sha256 IS NOT NULL "
            "AND remote_sha256 = source_sha256 AND verified_at IS NOT NULL "
            "AND last_verification_result IS NOT NULL AND receipt_digest IS NOT NULL)",
            name="verified_metadata",
        ),
        *(
            CheckConstraint(f"{field} ~ '^[0-9a-f]{{64}}$'", name=field)
            for field in (
                "source_sha256",
                "source_fingerprint",
                "remote_sha256",
                "policy_digest",
                "receipt_digest",
            )
        ),
    )

    document_version_id: Mapped[UUID] = mapped_column(primary_key=True)
    document_id: Mapped[UUID]
    source_bucket: Mapped[str] = mapped_column(String(255))
    source_key: Mapped[str] = mapped_column(String(500))
    source_size: Mapped[int] = mapped_column(BigInteger)
    source_mime: Mapped[str] = mapped_column(String(80))
    source_sha256: Mapped[str | None] = mapped_column(String(64))
    source_etag: Mapped[str | None] = mapped_column(String(255))
    source_version_id: Mapped[str | None] = mapped_column(String(255))
    source_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source_fingerprint: Mapped[str] = mapped_column(String(64))
    tenant_id: Mapped[str] = mapped_column(String(255))
    site_id: Mapped[str] = mapped_column(String(255))
    list_id: Mapped[str] = mapped_column(String(255))
    drive_id: Mapped[str] = mapped_column(String(255))
    parent_folder_id: Mapped[str] = mapped_column(String(255))
    remote_name: Mapped[str] = mapped_column(String(255))
    remote_item_id: Mapped[str | None] = mapped_column(String(255))
    remote_etag: Mapped[str | None] = mapped_column(String(255))
    remote_size: Mapped[int | None] = mapped_column(BigInteger)
    remote_sha256: Mapped[str | None] = mapped_column(String(64))
    policy_revision: Mapped[str] = mapped_column(String(100))
    policy_digest: Mapped[str] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_verification_result: Mapped[str | None] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(24))
    claim_id: Mapped[UUID | None]
    claim_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    batch_id: Mapped[str] = mapped_column(String(64))
    receipt_digest: Mapped[str | None] = mapped_column(String(64))


class DocumentArchiveEvent(Base):
    __tablename__ = "document_archive_events"
    __table_args__ = (
        CheckConstraint("policy_digest ~ '^[0-9a-f]{64}$'", name="policy_digest"),
        CheckConstraint("receipt_digest ~ '^[0-9a-f]{64}$'", name="receipt_digest"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("uuid_generate_v4()"))
    document_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("document_archive.document_version_id", ondelete="RESTRICT"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(64))
    operator_id: Mapped[str] = mapped_column(String(255))
    approval_id: Mapped[str] = mapped_column(String(255))
    batch_id: Mapped[str] = mapped_column(String(64))
    policy_digest: Mapped[str] = mapped_column(String(64))
    receipt_digest: Mapped[str] = mapped_column(String(64))
    receipt: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
