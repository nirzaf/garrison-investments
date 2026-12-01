"""Version-specific, copy-only archive operator. No business request imports this module."""

from __future__ import annotations

import calendar
import hashlib
import json
import re
import shutil
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryFile
from typing import BinaryIO, Literal, Self
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from minio import Minio
from minio.datatypes import Object
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import Text, cast, func, or_, select, text, tuple_
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import aliased, raiseload
from sqlalchemy.sql.elements import ColumnElement

from app.models.approval import Approval
from app.models.document import Document, DocumentVersion
from app.models.document_archive import (
    DocumentArchive,
    DocumentArchiveEvent,
    archive_source_fingerprint,
)
from app.models.finance import Invoice
from app.models.hr import HrDocumentVersion
from app.models.inventory import InventoryRegistration, MaterialRequest, MaterialRequestSubmission
from app.models.photo import Photo
from app.models.project import Project
from app.models.quotation import QuotationAttachment
from app.models.report_export import ReportExport
from app.models.supplier import Supplier
from app.models.task_outbox import TaskOutbox
from app.services.audit_service import AuditService
from app.services.document_service import MAX_DOCUMENT_SIZE
from app.services.evidence_classification import OPERATIONAL
from app.services.sharepoint_graph import (
    GraphArchiveClient,
    GraphArchiveError,
    GraphItem,
    SharePointDestination,
)
from app.services.storage_service import (
    CONTENT_CHUNK_SIZE,
    run_storage_operation,
    stat_verified_object,
)

MAX_BATCH_FILES = 25
MAX_BATCH_BYTES = 1024**3
PAGE_SIZE = 100
MAX_PLAN_LIFETIME = timedelta(hours=24)
CLAIM_LIFETIME = timedelta(minutes=45)
HEX_SHA256 = "^[0-9a-f]{64}$"
IDENTIFIER = r"^[A-Za-z0-9][A-Za-z0-9_.@-]{0,119}$"
ARCHIVE_POLICY_REQUIRED = "ARCHIVE_POLICY_REQUIRED"
ARCHIVE_VERIFICATION_FAILED = "ARCHIVE_VERIFICATION_FAILED"
ARCHIVE_RECLAIM_NOT_AUTHORIZED = "ARCHIVE_RECLAIM_NOT_AUTHORIZED"

# Reviewed dependency closure, pinned by the approved policy and exact source release.
# Links, notifications and idempotency receipts are metadata-only. Legacy upload
# replay uses the exact original or independently verified archive digest.
REFERENCE_REGISTRY = (
    "document_versions.storage_path:shared-object-key",
    "approvals.request_id:parent-or-version",
    "photos.entity_id:parent-or-version",
    "photos.storage_path,compressed_path,thumbnail_path:shared-object-key",
    "material_requests.draft_payload.supporting_document_ids:parent",
    "material_request_submissions.requirements.requirements.supporting_document_ids:parent",
    "material_request_submissions.requirements.evidence_versions:parent",
    "inventory_registrations.requirements.supporting_document_ids:parent",
    "task_outbox.args_json,kwargs_json:direct-parent-or-version",
    "invoices.attachment_key,suppliers.tds_document_key:shared-object-key",
    "hr_document_versions.object_key:shared-object-key",
    "quotation_attachments.storage_path,report_exports.object_key:shared-object-key",
    "report_evidence_and_supervisor_pdf:referenced-photo-objects-only",
    "notifications,activity_logs:metadata-only",
    "idempotency_records:exact-version-replay",
    "backup_set.references:original-object-closure",
)
REFERENCE_REGISTRY_SHA256 = hashlib.sha256("\n".join(REFERENCE_REGISTRY).encode()).hexdigest()


class ArchiveError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ArchiveInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)


class ArchivePolicy(ArchiveInput):
    policy_id: str = Field(pattern=IDENTIFIER)
    revision: str = Field(max_length=100, pattern=IDENTIFIER)
    source_environment: str = Field(pattern=IDENTIFIER)
    source_bucket: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
    source_namespace: Literal["documents/"]
    source_release_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_schema_head: str = Field(pattern=r"^2026[0-9]{8}$")
    destination: SharePointDestination
    project_id: UUID
    allowed_document_types: tuple[str, ...] = Field(min_length=1, max_length=25)
    permitted_mime: Literal["application/pdf"] = "application/pdf"
    minimum_age_months: Literal[12] = 12
    max_batch_files: int = Field(default=MAX_BATCH_FILES, ge=1, le=MAX_BATCH_FILES)
    max_batch_bytes: int = Field(default=MAX_BATCH_BYTES, ge=1, le=MAX_BATCH_BYTES)
    available_destination_bytes: int = Field(ge=1)
    minimum_spool_free_bytes: int = Field(ge=1)
    operator: str = Field(pattern=IDENTIFIER)
    operator_uid: int = Field(gt=0)
    approver: str = Field(pattern=IDENTIFIER)
    approval_ref: str = Field(pattern=IDENTIFIER)
    hold_register_sha256: str = Field(pattern=HEX_SHA256)
    reference_registry_sha256: str = Field(pattern=HEX_SHA256)
    effective_from_utc: AwareDatetime
    expires_at_utc: AwareDatetime
    reclaim_enabled: bool = False

    @model_validator(mode="after")
    def validate_envelope(self) -> Self:
        if (
            self.destination.purpose != "archive"
            or self.operator.casefold() == self.approver.casefold()
            or not _valid_window(self.effective_from_utc, self.expires_at_utc)
            or self.reference_registry_sha256 != REFERENCE_REGISTRY_SHA256
            or not all(
                re.fullmatch(r"[a-z0-9][a-z0-9 _-]{0,29}", value)
                and value == value.strip()
                and not any(
                    token in value
                    for token in (
                        "contract",
                        "invoice",
                        "financial",
                        "hr",
                        "payroll",
                        "supplier",
                        "quotation",
                        "photo",
                        "report",
                        "evidence",
                        "approval",
                    )
                )
                for value in self.allowed_document_types
            )
            or len(set(self.allowed_document_types)) != len(self.allowed_document_types)
        ):
            raise ValueError("Archive policy is not eligible for the operational PDF pilot.")
        return self


class ArchiveHoldRegister(ArchiveInput):
    project_id: UUID
    held_document_ids: tuple[UUID, ...] = Field(max_length=10000)
    held_version_ids: tuple[UUID, ...] = Field(max_length=10000)
    project_on_hold: bool
    complete: Literal[True]
    expires_at_utc: AwareDatetime


class ArchiveCandidate(ArchiveInput):
    document_id: UUID
    version_id: UUID
    source_key: str = Field(min_length=1, max_length=500)
    source_size: int = Field(gt=0, le=MAX_DOCUMENT_SIZE)
    source_timestamp: AwareDatetime
    source_fingerprint: str = Field(pattern=HEX_SHA256)
    eligibility_fingerprint: str = Field(pattern=HEX_SHA256)

    @property
    def remote_name(self) -> str:
        return f"{self.document_id}--{self.version_id}.pdf"


class PlannedVersion(ArchiveCandidate):
    source_etag: str = Field(min_length=1, max_length=255)
    source_version_id: str | None = Field(default=None, max_length=255)


class ArchivePlan(ArchiveInput):
    policy_sha256: str = Field(pattern=HEX_SHA256)
    hold_register_sha256: str = Field(pattern=HEX_SHA256)
    reference_registry_sha256: str = Field(pattern=HEX_SHA256)
    source_release_sha: str = Field(pattern=r"^[0-9a-f]{40}$")
    source_schema_head: str = Field(pattern=r"^2026[0-9]{8}$")
    source_environment: str
    source_bucket: str
    project_id: UUID
    destination: SharePointDestination
    as_of_utc: AwareDatetime
    expires_at_utc: AwareDatetime
    entries: tuple[PlannedVersion, ...] = Field(min_length=1, max_length=MAX_BATCH_FILES)
    total_bytes: int = Field(gt=0, le=MAX_BATCH_BYTES)

    @model_validator(mode="after")
    def validate_batch(self) -> Self:
        if (
            not _valid_window(self.as_of_utc, self.expires_at_utc)
            or self.expires_at_utc - self.as_of_utc > MAX_PLAN_LIFETIME
            or len({item.version_id for item in self.entries}) != len(self.entries)
            or len({item.source_key for item in self.entries}) != len(self.entries)
            or self.total_bytes != sum(item.source_size for item in self.entries)
        ):
            raise ValueError("Archive batch is invalid.")
        return self


class ArchiveApproval(ArchiveInput):
    purpose: Literal["copy", "retrieve"]
    plan_sha256: str = Field(pattern=HEX_SHA256)
    policy_sha256: str = Field(pattern=HEX_SHA256)
    operator: str = Field(pattern=IDENTIFIER)
    approver: str = Field(pattern=IDENTIFIER)
    approval_id: str = Field(pattern=IDENTIFIER)
    issued_at_utc: AwareDatetime
    expires_at_utc: AwareDatetime
    version_id: UUID | None = None
    recipient: str | None = Field(default=None, pattern=IDENTIFIER)
    signature: str = Field(pattern=r"^[0-9a-f]{128}$")


def canonical_archive_bytes(model: BaseModel) -> bytes:
    return _json_bytes(model.model_dump(mode="json"))


def _json_bytes(data: object) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def archive_digest(model: BaseModel) -> str:
    return hashlib.sha256(canonical_archive_bytes(model)).hexdigest()


def _valid_window(start: datetime, end: datetime) -> bool:
    return start.utcoffset() == end.utcoffset() == timedelta(0) and start < end


def age_cutoff(as_of: datetime) -> datetime:
    if as_of.utcoffset() != timedelta(0):
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
    year = as_of.year - 1
    return as_of.replace(year=year, day=min(as_of.day, calendar.monthrange(year, as_of.month)[1]))


def require_current_policy(
    policy: ArchivePolicy, holds: ArchiveHoldRegister, now: datetime
) -> None:
    if (
        not policy.effective_from_utc <= now < policy.expires_at_utc
        or holds.expires_at_utc.utcoffset() != timedelta(0)
        or holds.expires_at_utc <= now
        or holds.project_id != policy.project_id
        or policy.hold_register_sha256 != archive_digest(holds)
    ):
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)


def authorize_archive_plan(
    policy: ArchivePolicy,
    holds: ArchiveHoldRegister,
    plan: ArchivePlan,
    approval: ArchiveApproval,
    public_key: Ed25519PublicKey,
    *,
    now: datetime,
    version_id: UUID | None = None,
) -> None:
    require_current_policy(policy, holds, now)
    if (
        plan.policy_sha256 != archive_digest(policy)
        or plan.hold_register_sha256 != policy.hold_register_sha256
        or plan.reference_registry_sha256 != REFERENCE_REGISTRY_SHA256
        or plan.source_release_sha != policy.source_release_sha
        or plan.source_schema_head != policy.source_schema_head
        or plan.source_environment != policy.source_environment
        or plan.source_bucket != policy.source_bucket
        or plan.project_id != policy.project_id
        or plan.destination != policy.destination
        or not policy.effective_from_utc <= plan.as_of_utc <= now < plan.expires_at_utc
        or len(plan.entries) > policy.max_batch_files
        or plan.total_bytes > min(policy.max_batch_bytes, policy.available_destination_bytes)
        or approval.plan_sha256 != archive_digest(plan)
        or approval.policy_sha256 != plan.policy_sha256
        or approval.operator != policy.operator
        or approval.approver != policy.approver
        or not _valid_window(approval.issued_at_utc, approval.expires_at_utc)
        or not plan.as_of_utc <= approval.issued_at_utc <= now < approval.expires_at_utc
        or approval.expires_at_utc > plan.expires_at_utc
        or approval.purpose != ("retrieve" if version_id else "copy")
        or approval.version_id != version_id
        or bool(approval.recipient) != bool(version_id)
        or (version_id is not None and version_id not in {row.version_id for row in plan.entries})
    ):
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
    try:
        public_key.verify(
            bytes.fromhex(approval.signature),
            _json_bytes(approval.model_dump(mode="json", exclude={"signature"})),
        )
    except InvalidSignature:
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED) from None


def _linked_or_shared() -> ColumnElement[bool]:
    """Batch projection. Preserve parent-level and historical references."""
    other_version = aliased(DocumentVersion)
    doc_text = cast(DocumentVersion.document_id, Text)
    version_text = cast(DocumentVersion.id, Text)
    evidence_columns = (
        Invoice.attachment_key,
        Supplier.tds_document_key,
        Photo.storage_path,
        Photo.compressed_path,
        Photo.thumbnail_path,
        ReportExport.object_key,
        HrDocumentVersion.object_key,
        QuotationAttachment.storage_path,
    )
    request_refs = MaterialRequest.draft_payload["supporting_document_ids"]
    snapshot_refs = MaterialRequestSubmission.requirements["requirements"][
        "supporting_document_ids"
    ]
    pinned_refs = MaterialRequestSubmission.requirements["evidence_versions"]
    registration_refs = InventoryRegistration.requirements["supporting_document_ids"]
    return or_(
        select(other_version.id)
        .where(
            other_version.id != DocumentVersion.id,
            other_version.storage_path == DocumentVersion.storage_path,
        )
        .correlate(DocumentVersion)
        .exists(),
        *(
            select(column)
            .where(column == DocumentVersion.storage_path)
            .correlate(DocumentVersion)
            .exists()
            for column in evidence_columns
        ),
        select(Approval.id)
        .where(Approval.request_id.in_((DocumentVersion.id, DocumentVersion.document_id)))
        .correlate(DocumentVersion)
        .exists(),
        select(Photo.id)
        .where(Photo.entity_id.in_((DocumentVersion.id, DocumentVersion.document_id)))
        .correlate(DocumentVersion)
        .exists(),
        select(MaterialRequest.id)
        .where(request_refs.has_key(doc_text))
        .correlate(DocumentVersion)
        .exists(),
        select(MaterialRequestSubmission.request_id)
        .where(or_(snapshot_refs.has_key(doc_text), pinned_refs.has_key(doc_text)))
        .correlate(DocumentVersion)
        .exists(),
        select(InventoryRegistration.id)
        .where(registration_refs.has_key(doc_text))
        .correlate(DocumentVersion)
        .exists(),
        select(TaskOutbox.id)
        .where(
            TaskOutbox.status.in_(("pending", "dispatching", "dispatched", "processing")),
            or_(
                TaskOutbox.args_json.has_key(doc_text),
                TaskOutbox.args_json.has_key(version_text),
                # Retained kwargs can nest IDs. Match the full UUID, not arbitrary substrings.
                func.strpos(cast(TaskOutbox.kwargs_json, Text), doc_text) > 0,
                func.strpos(cast(TaskOutbox.kwargs_json, Text), version_text) > 0,
            ),
        )
        .correlate(DocumentVersion)
        .exists(),
    )


def _eligible_candidate(
    policy: ArchivePolicy,
    holds: ArchiveHoldRegister,
    document: Document,
    version: DocumentVersion,
    project: Project,
    operational: bool,
    referenced: bool,
    cutoff: datetime,
) -> tuple[ArchiveCandidate | None, str]:
    if project.deleted_at or document.deleted_at or version.deleted_at:
        return None, "deleted"
    if project.status != "active" or document.status != "active" or document.active_version is None:
        return None, "inactive_parent"
    if version.status != "superseded" or document.active_version == version.version:
        return None, "active_or_not_superseded"
    if (
        not operational
        or document.document_type.strip().lower() not in policy.allowed_document_types
    ):
        return None, "unsupported_classification_or_type"
    if (
        holds.project_on_hold
        or document.id in holds.held_document_ids
        or version.id in (holds.held_version_ids)
    ):
        return None, "hold"
    if referenced:
        return None, "referenced_or_shared_key"
    if document.metadata_json:
        return None, "unresolved_metadata"
    timestamps = (version.created_at, version.approved_at, version.updated_at)
    if any(value is None or value.utcoffset() is None for value in timestamps):
        return None, "unknown_age"
    if any(value >= cutoff for value in timestamps if value is not None):
        return None, "minimum_age"
    if (
        version.mime_type != policy.permitted_mime
        or not 0 < version.size_bytes <= MAX_DOCUMENT_SIZE
        or not re.fullmatch(
            rf"documents/{document.id}/v{version.version}/[0-9a-f]{{32}}\.pdf",
            version.storage_path,
        )
    ):
        return None, "unsupported_source_identity"
    fingerprint = archive_source_fingerprint(version)
    if fingerprint is None:
        return None, "unsupported_source_identity"
    eligibility = hashlib.sha256(
        _json_bytes(
            {
                "document_id": str(document.id),
                "version_id": str(version.id),
                "project_id": str(project.id),
                "document_type": document.document_type,
                "active_version": document.active_version,
                "source_key": version.storage_path,
                "source_mime": version.mime_type,
                "source_size": version.size_bytes,
                "approved_by": str(version.approved_by),
                "timestamps": [value.astimezone(UTC).isoformat() for value in timestamps if value],
            }
        )
    ).hexdigest()
    return ArchiveCandidate(
        document_id=document.id,
        version_id=version.id,
        source_key=version.storage_path,
        source_size=version.size_bytes,
        source_timestamp=version.created_at.astimezone(UTC),
        source_fingerprint=fingerprint,
        eligibility_fingerprint=eligibility,
    ), "eligible"


@dataclass
class ArchiveInventory:
    counts: Counter[str]
    bytes_by_reason: Counter[str]
    candidates: list[ArchiveCandidate]


class ArchiveOperator:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        minio: Minio,
        policy: ArchivePolicy,
        holds: ArchiveHoldRegister,
        spool: Path,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        refresh_policy: Callable[[], tuple[ArchivePolicy, ArchiveHoldRegister]] | None = None,
    ) -> None:
        self.sessions = sessions
        self.minio = minio
        self.policy = policy
        self.holds = holds
        self.spool = spool
        self.clock = clock
        self.refresh_policy = refresh_policy

    def check_current_policy(self) -> None:
        require_current_policy(self.policy, self.holds, self.clock())
        if self.refresh_policy is not None and self.refresh_policy() != (self.policy, self.holds):
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)

    async def check_schema(self, session: AsyncSession) -> None:
        heads = list(await session.scalars(text("SELECT version_num FROM alembic_version")))
        if heads != [self.policy.source_schema_head]:
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)

    def _query(self):
        retained_version = aliased(DocumentVersion)
        operational = (Document.classification == OPERATIONAL) & ~select(retained_version.id).where(
            retained_version.document_id == Document.id,
            retained_version.classification != OPERATIONAL,
        ).correlate(Document).exists()
        return (
            select(
                Document,
                DocumentVersion,
                Project,
                operational.label("operational"),
                _linked_or_shared().label("referenced"),
            )
            .options(raiseload(Document.versions))
            .join(DocumentVersion, DocumentVersion.document_id == Document.id)
            .join(Project, Document.project_id == Project.id)
            .where(Document.project_id == self.policy.project_id)
        )

    async def inventory(self, as_of: datetime) -> ArchiveInventory:
        self.check_current_policy()
        if not self.policy.effective_from_utc <= as_of <= self.clock():
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        cutoff = age_cutoff(as_of)
        inventory = ArchiveInventory(Counter(), Counter(), [])
        after: tuple[datetime, UUID] | None = None
        selected_bytes = 0
        byte_limit = min(self.policy.max_batch_bytes, self.policy.available_destination_bytes)
        async with self.sessions() as session, session.begin():
            await session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            await self.check_schema(session)
            while True:
                query = self._query().order_by(DocumentVersion.created_at, DocumentVersion.id)
                if after:
                    query = query.where(
                        tuple_(DocumentVersion.created_at, DocumentVersion.id) > tuple_(*after)
                    )
                rows = (await session.execute(query.limit(PAGE_SIZE))).all()
                for document, version, project, operational, referenced in rows:
                    candidate, disposition = _eligible_candidate(
                        self.policy,
                        self.holds,
                        document,
                        version,
                        project,
                        operational,
                        referenced,
                        cutoff,
                    )
                    inventory.counts[disposition] += 1
                    inventory.bytes_by_reason[disposition] += max(version.size_bytes, 0)
                    if (
                        candidate is not None
                        and len(inventory.candidates) < self.policy.max_batch_files
                        and selected_bytes + candidate.source_size <= byte_limit
                    ):
                        inventory.candidates.append(candidate)
                        selected_bytes += candidate.source_size
                    after = version.created_at, version.id
                if len(rows) < PAGE_SIZE:
                    return inventory

    async def _stat(self, item: ArchiveCandidate) -> Object:
        found = await stat_verified_object(
            self.minio,
            self.policy.source_bucket,
            item.source_key,
            expected_size=item.source_size,
            expected_mime=self.policy.permitted_mime,
        )
        if (
            not found.etag
            or len(found.etag) > 255
            or (found.version_id is not None and len(found.version_id) > 255)
        ):
            raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
        return found

    async def plan(self, as_of: datetime) -> ArchivePlan:
        inventory = await self.inventory(as_of)
        if not inventory.candidates:
            raise ArchiveError("ARCHIVE_NO_ELIGIBLE_VERSIONS")
        entries = []
        for candidate in inventory.candidates:
            self.check_current_policy()
            stat = await self._stat(candidate)
            if stat.etag is None:
                raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
            entries.append(
                PlannedVersion(
                    **candidate.model_dump(),
                    source_etag=stat.etag,
                    source_version_id=stat.version_id,
                )
            )
        return self._build_plan(as_of, tuple(entries))

    async def plan_retrieval(self, as_of: datetime, version_id: UUID) -> ArchivePlan:
        self.check_current_policy()
        if not self.policy.effective_from_utc <= as_of <= self.clock():
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        async with self.sessions() as session, session.begin():
            await self.check_schema(session)
            row = (
                await session.execute(self._query().where(DocumentVersion.id == version_id))
            ).one_or_none()
            record = await session.get(DocumentArchive, version_id)
            if (
                row is None
                or record is None
                or not record.source_etag
                or record.state not in {"verified_copy", "restored_live", "archived_only"}
            ):
                raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
            document, version, project, operational, referenced = row
            candidate, _ = _eligible_candidate(
                self.policy,
                self.holds,
                document,
                version,
                project,
                operational,
                referenced,
                age_cutoff(as_of),
            )
            if candidate is None:
                raise ArchiveError("ARCHIVE_SOURCE_CHANGED")
            item = PlannedVersion(
                **candidate.model_dump(),
                source_etag=record.source_etag,
                source_version_id=record.source_version_id,
            )
            self._ensure_record_identity(record, item)
        return self._build_plan(as_of, (item,))

    def _build_plan(self, as_of: datetime, entries: tuple[PlannedVersion, ...]) -> ArchivePlan:
        return ArchivePlan(
            policy_sha256=archive_digest(self.policy),
            hold_register_sha256=self.policy.hold_register_sha256,
            reference_registry_sha256=REFERENCE_REGISTRY_SHA256,
            source_release_sha=self.policy.source_release_sha,
            source_schema_head=self.policy.source_schema_head,
            source_environment=self.policy.source_environment,
            source_bucket=self.policy.source_bucket,
            project_id=self.policy.project_id,
            destination=self.policy.destination,
            as_of_utc=as_of,
            expires_at_utc=min(
                as_of + MAX_PLAN_LIFETIME,
                self.policy.expires_at_utc,
                self.holds.expires_at_utc,
            ),
            total_bytes=sum(row.source_size for row in entries),
            entries=entries,
        )

    async def _lock_candidate(
        self, session: AsyncSession, plan: ArchivePlan, item: PlannedVersion
    ) -> None:
        await self.check_schema(session)
        # Existing approvals and uploads lock the parent before touching versions.
        parent = await session.scalar(
            select(Document.id).where(Document.id == item.document_id).with_for_update()
        )
        if parent is None:
            raise ArchiveError("ARCHIVE_SOURCE_CHANGED")
        row = (
            await session.execute(
                self._query()
                .where(Document.id == item.document_id, DocumentVersion.id == item.version_id)
                .with_for_update(of=DocumentVersion)
            )
        ).one_or_none()
        if row is None:
            raise ArchiveError("ARCHIVE_SOURCE_CHANGED")
        document, version, project, operational, referenced = row
        candidate, _ = _eligible_candidate(
            self.policy,
            self.holds,
            document,
            version,
            project,
            operational,
            referenced,
            age_cutoff(plan.as_of_utc),
        )
        if candidate is None or candidate != ArchiveCandidate.model_validate(
            item.model_dump(exclude={"source_etag", "source_version_id"})
        ):
            raise ArchiveError("ARCHIVE_SOURCE_CHANGED")

    async def _check_source(self, item: PlannedVersion) -> None:
        stat = await self._stat(item)
        if (stat.etag, stat.version_id) != (item.source_etag, item.source_version_id):
            raise ArchiveError("ARCHIVE_SOURCE_CHANGED")

    def _spool_source(self, item: PlannedVersion, output: BinaryIO) -> str:
        self.check_spool(item)
        response = self.minio.get_object(
            self.policy.source_bucket,
            item.source_key,
            version_id=item.source_version_id,
            request_headers={"If-Match": f'"{item.source_etag}"'},
        )
        remaining = item.source_size
        hasher = hashlib.sha256()
        try:
            if not (
                response.headers.get("ETag", "").strip('"') == item.source_etag
                and response.headers.get("Content-Type") == self.policy.permitted_mime
                and response.headers.get("x-amz-version-id") == item.source_version_id
            ):
                raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
            while remaining:
                chunk = response.read(min(CONTENT_CHUNK_SIZE, remaining))
                if not chunk or (remaining == item.source_size and not chunk.startswith(b"%PDF-")):
                    raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
                hasher.update(chunk)
                output.write(chunk)
                remaining -= len(chunk)
            if response.read(1):
                raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
        finally:
            try:
                response.close()
            finally:
                response.release_conn()
        output.seek(0)
        return hasher.hexdigest()

    def _origin(self, item: PlannedVersion) -> dict[str, object]:
        return {
            "document_id": item.document_id,
            "source_bucket": self.policy.source_bucket,
            "source_key": item.source_key,
            "source_size": item.source_size,
            "source_mime": self.policy.permitted_mime,
            "source_etag": item.source_etag,
            "source_version_id": item.source_version_id,
            "source_timestamp": item.source_timestamp,
            "source_fingerprint": item.source_fingerprint,
        }

    def _destination(self, item: PlannedVersion) -> dict[str, object]:
        destination = self.policy.destination
        return {
            "tenant_id": destination.tenant_id,
            "site_id": destination.site_id,
            "list_id": destination.list_id,
            "drive_id": destination.drive_id,
            "parent_folder_id": destination.root_item_id,
            "remote_name": item.remote_name,
        }

    def _ensure_record_identity(self, record: DocumentArchive, item: PlannedVersion) -> None:
        if any(
            getattr(record, field) != value
            for field, value in (self._origin(item) | self._destination(item)).items()
        ):
            raise ArchiveError("ARCHIVE_DESTINATION_CONFLICT")

    @staticmethod
    def _verified_remote(record: DocumentArchive) -> tuple[GraphItem, str]:
        if (
            not record.remote_item_id
            or not record.remote_etag
            or not record.source_sha256
            or not record.receipt_digest
            or record.remote_size != record.source_size
            or record.remote_sha256 != record.source_sha256
        ):
            raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
        return GraphItem(
            item_id=record.remote_item_id,
            name=record.remote_name,
            parent_id=record.parent_folder_id,
            drive_id=record.drive_id,
            etag=record.remote_etag,
            size=record.remote_size,
            mime_type=record.source_mime,
            set_id=None,
        ), record.source_sha256

    async def _claim(self, plan: ArchivePlan, item: PlannedVersion) -> UUID | tuple[GraphItem, str]:
        self.check_current_policy()
        async with self.sessions() as session, session.begin():
            await self._lock_candidate(session, plan, item)
            row = await session.get(DocumentArchive, item.version_id, with_for_update=True)
            now = self.clock()
            claim_id = uuid4()
            if row is None:
                row = DocumentArchive(
                    document_version_id=item.version_id,
                    **(self._origin(item) | self._destination(item)),
                )
                session.add(row)
            else:
                self._ensure_record_identity(row, item)
                if row.state in {"verified_copy", "restored_live"}:
                    return self._verified_remote(row)
                if row.state not in {"copying", "copy_failed"} or (
                    row.claim_expires_at is not None and row.claim_expires_at > now
                ):
                    raise ArchiveError("ARCHIVE_CLAIM_UNAVAILABLE")
            row.state = "copying"
            row.claim_id = claim_id
            row.claim_expires_at = min(now + CLAIM_LIFETIME, plan.expires_at_utc)
            row.policy_revision = self.policy.revision
            row.policy_digest = plan.policy_sha256
            row.batch_id = archive_digest(plan)
            row.last_verification_result = None
            return claim_id

    def _read_existing(
        self,
        graph: GraphArchiveClient,
        item: PlannedVersion,
        remote: GraphItem,
        sha256: str,
        output: BinaryIO | None,
    ) -> GraphItem:
        candidate = graph.lookup_by_name(item.remote_name)
        if candidate != remote:
            raise ArchiveError("ARCHIVE_DESTINATION_CONFLICT")
        return graph.read_verified(
            remote,
            output,
            size=item.source_size,
            sha256=sha256,
            mime_type=self.policy.permitted_mime,
        )

    async def _record_event(
        self,
        session: AsyncSession,
        record: DocumentArchive,
        approval: ArchiveApproval,
        receipt_key: Ed25519PrivateKey,
        action: str,
        outcome: str,
    ) -> str:
        private_record = {
            "document_version_id": str(record.document_version_id),
            "source_key": record.source_key,
            "source_bucket": record.source_bucket,
            "source_version_id": record.source_version_id,
            "source_etag": record.source_etag,
            "source_fingerprint": record.source_fingerprint,
            "destination": asdict(self.policy.destination),
            "remote_item_id": record.remote_item_id,
            "remote_etag": record.remote_etag,
            "sha256": record.source_sha256,
            "size": record.source_size,
            "policy_revision": self.policy.revision,
            "policy_digest": approval.policy_sha256,
            "batch_id": approval.plan_sha256,
            "verified_operator": approval.operator,
            "approval_id": approval.approval_id,
            "recipient": approval.recipient,
            "event_time_utc": self.clock().isoformat(),
            "action": action,
            "outcome": outcome,
        }
        receipt = {
            "evidence": private_record,
            "signature": receipt_key.sign(_json_bytes(private_record)).hex(),
        }
        digest = hashlib.sha256(_json_bytes(receipt)).hexdigest()
        session.add(
            DocumentArchiveEvent(
                document_version_id=record.document_version_id,
                event_type=action,
                operator_id=approval.operator,
                approval_id=approval.approval_id,
                batch_id=approval.plan_sha256,
                policy_digest=approval.policy_sha256,
                receipt_digest=digest,
                receipt=receipt,
            )
        )
        await AuditService(session).record(
            action=action,
            entity_type="document_version_archive",
            entity_id=record.document_version_id,
            source_service="document-archive-operator",
            context_payload={
                "outcome": outcome,
                "batch_id": approval.plan_sha256,
                "approval_id": approval.approval_id,
                "policy_revision": self.policy.revision,
                "policy_digest": approval.policy_sha256,
                "size": record.source_size,
                "digest": record.source_sha256,
            },
        )
        return digest

    async def _commit_verified(
        self,
        plan: ArchivePlan,
        item: PlannedVersion,
        approval: ArchiveApproval,
        receipt_key: Ed25519PrivateKey,
        claim: UUID,
        remote: GraphItem,
        digest: str,
        *,
        reconciled: bool = False,
    ) -> None:
        self.check_current_policy()
        if (
            remote.drive_id != self.policy.destination.drive_id
            or remote.parent_id != self.policy.destination.root_item_id
            or remote.name != item.remote_name
            or remote.size != item.source_size
            or remote.mime_type != self.policy.permitted_mime
            or remote.set_id is not None
        ):
            raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
        async with self.sessions() as session, session.begin():
            await self._lock_candidate(session, plan, item)
            record = await session.get(DocumentArchive, item.version_id, with_for_update=True)
            if (
                record is None
                or record.state != "copying"
                or record.claim_id != claim
                or record.claim_expires_at is None
                or record.claim_expires_at <= self.clock()
            ):
                raise ArchiveError("ARCHIVE_CLAIM_UNAVAILABLE")
            self._ensure_record_identity(record, item)
            record.source_sha256 = record.remote_sha256 = digest
            record.remote_item_id = remote.item_id
            record.remote_etag = remote.etag
            record.remote_size = remote.size
            record.state = "verified_copy"
            record.claim_id = record.claim_expires_at = None
            record.verified_at = self.clock()
            record.last_verification_result = "verified"
            if not reconciled:
                await self._record_event(
                    session, record, approval, receipt_key, "documents.archive.copied", "copied"
                )
            record.receipt_digest = await self._record_event(
                session, record, approval, receipt_key, "documents.archive.verified", "verified"
            )

    async def _record_failure(
        self,
        item: PlannedVersion,
        approval: ArchiveApproval,
        receipt_key: Ed25519PrivateKey,
        claim: UUID,
        outcome: str,
    ) -> None:
        async with self.sessions() as session, session.begin():
            record = await session.get(DocumentArchive, item.version_id, with_for_update=True)
            if record is None or record.state != "copying" or record.claim_id != claim:
                return
            record.state = "copy_failed"
            record.claim_id = record.claim_expires_at = None
            record.last_verification_result = outcome
            await self._record_event(
                session, record, approval, receipt_key, "documents.archive.failed", outcome
            )

    async def _confirm_verified_record(
        self,
        session: AsyncSession,
        plan: ArchivePlan,
        item: PlannedVersion,
        expected: tuple[GraphItem, str],
    ) -> DocumentArchive:
        await self._lock_candidate(session, plan, item)
        record = await session.get(
            DocumentArchive, item.version_id, populate_existing=True, with_for_update=True
        )
        if (
            record is None
            or record.state not in {"verified_copy", "restored_live", "archived_only"}
            or self._verified_remote(record) != expected
        ):
            raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
        self._ensure_record_identity(record, item)
        return record

    async def _confirm_receipt(
        self,
        session: AsyncSession,
        record: DocumentArchive,
        verification_key: Ed25519PublicKey,
    ) -> None:
        event = await session.scalar(
            select(DocumentArchiveEvent).where(
                DocumentArchiveEvent.document_version_id == record.document_version_id,
                DocumentArchiveEvent.event_type == "documents.archive.verified",
                DocumentArchiveEvent.receipt_digest == record.receipt_digest,
            )
        )
        if event is None or hashlib.sha256(_json_bytes(event.receipt)).hexdigest() != (
            record.receipt_digest
        ):
            raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
        evidence = event.receipt.get("evidence")
        signature = event.receipt.get("signature")
        expected = {
            "document_version_id": str(record.document_version_id),
            "destination": asdict(self.policy.destination),
            "source_key": record.source_key,
            "source_bucket": record.source_bucket,
            "source_etag": record.source_etag,
            "source_version_id": record.source_version_id,
            "source_fingerprint": record.source_fingerprint,
            "batch_id": record.batch_id,
            "policy_digest": record.policy_digest,
            "remote_item_id": record.remote_item_id,
            "remote_etag": record.remote_etag,
            "size": record.source_size,
            "sha256": record.source_sha256,
        }
        if (
            not isinstance(evidence, dict)
            or not isinstance(signature, str)
            or not re.fullmatch(r"[0-9a-f]{128}", signature)
            or any(evidence.get(key) != value for key, value in expected.items())
        ):
            raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
        try:
            verification_key.verify(bytes.fromhex(signature), _json_bytes(evidence))
        except InvalidSignature:
            raise ArchiveError(ARCHIVE_VERIFICATION_FAILED) from None

    async def copy_version(
        self,
        graph: GraphArchiveClient,
        plan: ArchivePlan,
        item: PlannedVersion,
        approval: ArchiveApproval,
        approval_key: Ed25519PublicKey,
        receipt_key: Ed25519PrivateKey,
        *,
        reconcile: bool = False,
    ) -> str:
        def reauthorize() -> None:
            self.check_current_policy()
            authorize_archive_plan(
                self.policy, self.holds, plan, approval, approval_key, now=self.clock()
            )

        reauthorize()
        if item not in plan.entries or graph.destination != self.policy.destination:
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        claim = await self._claim(plan, item)
        try:
            await self._check_source(item)
            with TemporaryFile("w+b", dir=self.spool) as spool:
                digest = await run_storage_operation(lambda: self._spool_source(item, spool))
                reauthorize()
                remote = await run_storage_operation(lambda: graph.lookup_by_name(item.remote_name))
                adopted_existing = remote is not None
                if isinstance(claim, tuple) and (remote, digest) != claim:
                    raise ArchiveError("ARCHIVE_DESTINATION_CONFLICT")
                if remote is not None:
                    verified = remote
                    await run_storage_operation(
                        lambda: graph.read_verified(
                            verified,
                            None,
                            size=item.source_size,
                            sha256=digest,
                            mime_type=self.policy.permitted_mime,
                        )
                    )
                elif reconcile:
                    raise ArchiveError("ARCHIVE_REMOTE_ITEM_MISSING")
                else:
                    remote = await run_storage_operation(
                        lambda: graph.upload_verified(
                            item.remote_name,
                            spool,
                            size=item.source_size,
                            sha256=digest,
                            mime_type=self.policy.permitted_mime,
                        )
                    )
            await self._check_source(item)
            reauthorize()
            if isinstance(claim, tuple):
                async with self.sessions() as session, session.begin():
                    await self._confirm_verified_record(session, plan, item, (remote, digest))
                return "already_verified"
            await self._commit_verified(
                plan,
                item,
                approval,
                receipt_key,
                claim,
                remote,
                digest,
                reconciled=adopted_existing,
            )
            return "reconciled" if adopted_existing else "verified_copy"
        except Exception as error:
            outcome = archive_failure_code(error)
            if isinstance(claim, UUID):
                await self._record_failure(item, approval, receipt_key, claim, outcome)
            raise ArchiveError(outcome) from None

    def check_spool(self, item: ArchiveCandidate) -> None:
        if (
            shutil.disk_usage(self.spool).free
            < self.policy.minimum_spool_free_bytes + item.source_size
        ):
            raise ArchiveError("ARCHIVE_SPOOL_CAPACITY")

    async def retrieve_version(
        self,
        graph: GraphArchiveClient,
        plan: ArchivePlan,
        item: PlannedVersion,
        approval: ArchiveApproval,
        approval_key: Ed25519PublicKey,
        receipt_key: Ed25519PrivateKey,
        output: BinaryIO,
    ) -> None:
        def reauthorize() -> None:
            self.check_current_policy()
            authorize_archive_plan(
                self.policy,
                self.holds,
                plan,
                approval,
                approval_key,
                now=self.clock(),
                version_id=item.version_id,
            )

        reauthorize()
        if item not in plan.entries or graph.destination != self.policy.destination:
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        async with self.sessions() as session, session.begin():
            record = await session.get(DocumentArchive, item.version_id)
            if record is None:
                raise ArchiveError(ARCHIVE_VERIFICATION_FAILED)
            expected = self._verified_remote(record)
            record = await self._confirm_verified_record(session, plan, item, expected)
            await self._confirm_receipt(session, record, receipt_key.public_key())
        self.check_spool(item)
        remote, digest = expected
        await run_storage_operation(
            lambda: self._read_existing(graph, item, remote, digest, output)
        )
        reauthorize()
        async with self.sessions() as session, session.begin():
            record = await self._confirm_verified_record(session, plan, item, expected)
            await self._confirm_receipt(session, record, receipt_key.public_key())
            await self._record_event(
                session, record, approval, receipt_key, "documents.archive.retrieved", "verified"
            )


def archive_failure_code(error: Exception) -> str:
    if isinstance(error, (ArchiveError, GraphArchiveError)):
        return error.code
    return ARCHIVE_VERIFICATION_FAILED
