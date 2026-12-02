import asyncio
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

import structlog
from fastapi import UploadFile
from minio import Minio
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement
from starlette.responses import Response

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models.document import Document, DocumentVersion
from app.models.document_archive import archive_source_fingerprint
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.schemas.documents import (
    DocumentAction,
    DocumentResponse,
    DocumentStorageAvailability,
    DocumentVersionAction,
    DocumentVersionResponse,
)
from app.services.audit_service import AuditService
from app.services.authorization import (
    document_scope_filter,
    ensure_document_access,
    ensure_entity_access,
    ensure_project_access,
)
from app.services.evidence_classification import (
    FINANCIAL,
    OPERATIONAL,
    UNCLASSIFIED,
    EvidenceClassification,
    effective_document_classification,
    ensure_evidence_classification_access,
    ensure_evidence_classification_reviewer,
    operational_document_predicate,
)
from app.services.idempotency import bind, reserve_upload, upload_fingerprint
from app.services.notification_service import NotificationService
from app.services.storage_service import (
    ProtectedContent,
    actor_auth_session,
    discard_new_uploads,
    minio_upload_client,
    original_digest,
    release_read_preflight,
    reload_verified_actor,
    run_storage_operation,
    settle_storage_operation,
    stream_protected_content,
)
from app.utils.exceptions import AppException, NotFoundException
from app.utils.links import append_link, document_url
from app.utils.permissions import (
    COMPANY_RESOURCE_ROLES,
    PERMISSION_DOCUMENTS_MANAGE,
    PERMISSION_FINANCIAL_VIEW,
    ensure_permission,
    has_permission,
)
from app.utils.security import utc_now

MAX_DOCUMENT_SIZE = 60 * 1024 * 1024
DOCUMENT_CREATE_IDEMPOTENCY_ROUTE = "documents.create"
ALLOWED_DOCUMENT_MAGIC = {
    "application/pdf": (b"%PDF-",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
}
BLOCKED_EXTENSIONS = {".exe", ".sh", ".bat", ".cmd", ".js", ".ps1", ".php", ".py"}
FINANCIAL_DOCUMENT_TYPES = {"contract", "invoice"}
logger = structlog.get_logger(__name__)
DOCUMENT_VERSION_ARCHIVED = "Archived — contact an administrator."
DOCUMENT_VERSION_RECOVERY_PENDING = "Recovery in progress — contact an administrator."


def _storage_availability(state: str | None) -> DocumentStorageAvailability:
    if state == "archived_only":
        return "archived"
    if state in {"reclaim_pending", "rehydrating"}:
        return "recovery_pending"
    return "live"


class DocumentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.documents = DocumentRepository(session)
        self.audit = AuditService(session)
        self.notifications = NotificationService(session)

    async def describe_documents(
        self, documents: list[Document], actor: User
    ) -> list[DocumentResponse]:
        """Project actor-specific actions and per-version availability in batches."""
        if not documents:
            return []
        if sa_inspect(actor).expired:
            await self.session.refresh(actor)
        project_ids = {doc.project_id for doc in documents if doc.project_id is not None}
        if project_ids:
            if actor.role in COMPANY_RESOURCE_ROLES:
                accessible_projects = set(
                    await self.session.scalars(
                        select(Project.id).where(
                            Project.id.in_(project_ids),
                            Project.deleted_at.is_(None),
                        )
                    )
                )
            else:
                accessible_projects = set(
                    await self.session.scalars(
                        select(ProjectMember.project_id)
                        .join(Project, Project.id == ProjectMember.project_id)
                        .where(
                            ProjectMember.project_id.in_(project_ids),
                            ProjectMember.user_id == actor.id,
                            ProjectMember.deleted_at.is_(None),
                            Project.deleted_at.is_(None),
                        )
                    )
                )
        else:
            accessible_projects = set()

        company_wide = actor.role in COMPANY_RESOURCE_ROLES
        can_manage = has_permission(actor, PERMISSION_DOCUMENTS_MANAGE)
        has_financial = has_permission(actor, PERMISSION_FINANCIAL_VIEW)
        archive_states = await self.documents.archive_states(
            [
                version.id for doc in documents for version in doc.versions
                if version.deleted_at is None
            ]
        )
        responses: list[DocumentResponse] = []
        for doc in documents:
            has_access = (doc.project_id is None and company_wide) or (
                doc.project_id is not None and doc.project_id in accessible_projects
            )
            effective_cls = effective_document_classification(doc)
            is_financial_doc = doc.document_type.strip().lower() in FINANCIAL_DOCUMENT_TYPES
            can_view_cls = has_financial or (not is_financial_doc and effective_cls == OPERATIONAL)
            can_modify = can_manage and has_access and can_view_cls and doc.status != "archived"

            doc_actions: list[DocumentAction] = []
            if can_modify:
                doc_actions.append("upload_version")
            if (
                can_manage
                and has_access
                and company_wide
                and has_financial
                and doc.classification == UNCLASSIFIED
                and doc.uploaded_by != actor.id
            ):
                doc_actions.append("review_classification")

            version_responses: list[DocumentVersionResponse] = []
            for version in doc.versions:
                availability = _storage_availability(archive_states.get(version.id))
                ver_actions: list[DocumentVersionAction] = []
                if (
                    can_modify
                    and version.status == "pending_approval"
                    and version.uploaded_by != actor.id
                ):
                    ver_actions.append("approve")
                version_responses.append(
                    DocumentVersionResponse.model_validate(version).model_copy(
                        update={
                            "allowed_actions": ver_actions,
                            "storage_availability": availability,
                        }
                    )
                )

            responses.append(
                DocumentResponse.model_validate(doc).model_copy(
                    update={
                        "allowed_actions": doc_actions,
                        "versions": version_responses,
                    }
                )
            )
        return responses

    async def describe_document(self, document: Document, actor: User) -> DocumentResponse:
        return (await self.describe_documents([document], actor))[0]

    async def upload_document(
        self,
        *,
        title: str,
        document_type: str,
        project_id: UUID | None,
        expiry_date: date | None,
        file: UploadFile,
        actor: User,
        classification: EvidenceClassification = UNCLASSIFIED,
        idempotency_key: str | None = None,
    ) -> Document:
        if classification not in {UNCLASSIFIED, OPERATIONAL, FINANCIAL}:
            raise AppException("Invalid evidence classification.", status_code=422)
        caller_owned_tx = self.session.in_transaction()
        actor_id = actor.id
        actor_role = actor.role
        actor_revision = actor.access_revision
        auth_session_id = actor_auth_session(actor)
        if project_id is not None:
            await ensure_entity_access(self.session, "project", project_id, actor)
        if not caller_owned_tx:
            await release_read_preflight(self.session)
        data = await file.read(MAX_DOCUMENT_SIZE + 1)
        original_name = file.filename or "document"
        mime_type = self._validate_file(original_name, data)
        effective_classification = (
            FINANCIAL
            if document_type.strip().lower() in FINANCIAL_DOCUMENT_TYPES
            else classification
        )
        fingerprint: str | None = None
        if idempotency_key:
            fingerprint, _ = await asyncio.to_thread(
                upload_fingerprint,
                "document_create",
                actor_id,
                project_id,
                original_name,
                mime_type,
                data,
                title=title,
                document_type=document_type,
                expiry_date=expiry_date.isoformat() if expiry_date is not None else None,
                classification=effective_classification,
            )

        if not caller_owned_tx:
            actor = await reload_verified_actor(
                self.session,
                actor_id=actor_id,
                expected_role=actor_role,
                expected_access_revision=actor_revision,
                auth_session_id=auth_session_id,
            )
        ensure_permission(actor, PERMISSION_DOCUMENTS_MANAGE)
        if project_id is not None:
            await ensure_entity_access(self.session, "project", project_id, actor)

        if idempotency_key and fingerprint is not None:
            receipt = await reserve_upload(
                self.session,
                key=idempotency_key,
                user_id=actor.id,
                route=DOCUMENT_CREATE_IDEMPOTENCY_ROUTE,
                fingerprint=fingerprint,
            )
            if receipt.resource_id is not None:
                conflict = AppException(
                    "This upload key belongs to a different upload.",
                    status_code=409,
                    error_code="DOCUMENT_CREATE_KEY_CONFLICT",
                )
                if (
                    receipt.resource_type != "document"
                    or receipt.request_fingerprint != fingerprint
                ):
                    raise conflict
                existing = await self.documents.get_document(receipt.resource_id)
                if existing is None:
                    raise NotFoundException("Document")
                await ensure_document_access(self.session, existing, actor)
                self._ensure_evidence_classification_access(existing, actor)
                return existing

        object_key = None
        commit_attempted = False
        try:
            document = await self.documents.add_document(
                Document(
                    title=title,
                    document_type=document_type,
                    classification=effective_classification,
                    project_id=project_id,
                    status="pending_approval",
                    active_version=None,
                    metadata_json={},
                    expiry_date=expiry_date,
                    uploaded_by=actor.id,
                )
            )
            document_id = document.id
            object_key = self._version_object_key(document_id, 1, mime_type)
            version = await self._store_version(
                document,
                1,
                original_name,
                mime_type,
                data,
                actor,
                object_key,
                classification=effective_classification,
            )
            await self.audit.record(
                action="documents.uploaded",
                user_id=actor.id,
                entity_type="documents",
                entity_id=document.id,
                new_values={
                    "version_id": str(version.id),
                    "status": document.status,
                    "classification": document.classification,
                },
            )
            await self.notifications.create(
                user_id=actor.id,
                title="Document uploaded",
                body=append_link(
                    f"{title} is pending approval.",
                    label="Open document",
                    url=document_url(document.id, version_id=version.id),
                ),
                notification_type="approval",
                reference_type="document",
                reference_id=document.id,
            )
            if idempotency_key:
                await bind(
                    self.session,
                    key=idempotency_key,
                    user_id=actor.id,
                    route=DOCUMENT_CREATE_IDEMPOTENCY_ROUTE,
                    resource_type="document",
                    resource_id=document.id,
                    request_fingerprint=fingerprint,
                )
            commit_attempted = True
            await settle_storage_operation(self.session.commit())
        except BaseException as error:
            await settle_storage_operation(
                self._discard_uncommitted_version(object_key, commit_attempted=commit_attempted)
            )
            if not isinstance(error, Exception) or isinstance(error, AppException):
                raise
            logger.warning("document_upload_write_failed", error_type=type(error).__name__)
            raise AppException(
                "The document could not be saved.",
                status_code=503,
                error_code="DOCUMENT_UPLOAD_SAVE_FAILED",
            ) from error
        self.session.expire_all()
        return await self._get_required(document_id)

    async def upload_version(
        self,
        document_id: UUID,
        file: UploadFile,
        actor: User,
        idempotency_key: str | None = None,
        *,
        classification: EvidenceClassification = UNCLASSIFIED,
    ) -> Document:
        if classification not in {UNCLASSIFIED, OPERATIONAL, FINANCIAL}:
            raise AppException("Invalid evidence classification.", status_code=422)
        caller_owned_tx = self.session.in_transaction()
        actor_id = actor.id
        actor_role = actor.role
        actor_revision = actor.access_revision
        auth_session_id = actor_auth_session(actor)
        preflight = await self._get_required(document_id)
        await ensure_document_access(self.session, preflight, actor)
        self._ensure_evidence_classification_access(preflight, actor)
        if preflight.status == "archived":
            raise AppException("Archived documents cannot be versioned.", status_code=409)
        canonical_financial = preflight.document_type.strip().lower() in FINANCIAL_DOCUMENT_TYPES
        version_classification = FINANCIAL if canonical_financial else classification
        if not caller_owned_tx:
            await release_read_preflight(self.session)

        route = f"documents.version:{document_id}"
        data = await file.read(MAX_DOCUMENT_SIZE + 1)
        original_name = file.filename or "document"
        mime_type = self._validate_file(original_name, data)
        fingerprint: str | None = None
        digest: str | None = None
        if idempotency_key:
            fingerprint, digest = await asyncio.to_thread(
                upload_fingerprint, "document_version", actor_id, document_id,
                original_name, mime_type, data, classification=version_classification,
            )

        if not caller_owned_tx:
            actor = await reload_verified_actor(
                self.session,
                actor_id=actor_id,
                expected_role=actor_role,
                expected_access_revision=actor_revision,
                auth_session_id=auth_session_id,
            )
        ensure_permission(actor, PERMISSION_DOCUMENTS_MANAGE)
        document = await self.documents.lock_document(document_id)
        if document is None:
            raise NotFoundException("Document")
        await ensure_document_access(self.session, document, actor)
        self._ensure_evidence_classification_access(document, actor)
        canonical_financial = document.document_type.strip().lower() in FINANCIAL_DOCUMENT_TYPES
        version_classification = FINANCIAL if canonical_financial else classification
        effective_classification = max(
            (document.classification, version_classification),
            key={OPERATIONAL: 0, UNCLASSIFIED: 1, FINANCIAL: 2}.__getitem__,
        )
        if idempotency_key and fingerprint is not None:
            receipt = await reserve_upload(
                self.session, key=idempotency_key, user_id=actor.id, route=route,
                fingerprint=fingerprint,
            )
            if receipt.resource_id is not None:
                existing = await self.documents.get_version(receipt.resource_id)
                conflict = AppException(
                    "This upload key belongs to a different upload.",
                    status_code=409, error_code="DOCUMENT_VERSION_KEY_CONFLICT",
                )
                if (
                    receipt.resource_type != "document_version"
                    or existing is None
                    or existing.document_id != document_id
                    or existing.uploaded_by != actor.id
                    or existing.classification != version_classification
                ):
                    raise conflict
                if receipt.request_fingerprint is not None:
                    if receipt.request_fingerprint != fingerprint:
                        raise conflict
                else:
                    if (existing.original_name, existing.mime_type, existing.size_bytes) != (
                        original_name, mime_type, len(data)
                    ):
                        raise conflict
                    if digest is None or await self._original_version_digest(existing) != digest:
                        raise conflict
                return await self._get_required(document_id)
        object_key = None
        commit_attempted = False
        try:
            if document.status == "archived":
                raise AppException("Archived documents cannot be versioned.", status_code=409)
            version_number = await self.documents.next_version(document.id)
            object_key = self._version_object_key(document_id, version_number, mime_type)
            version = await self._store_version(
                document,
                version_number,
                original_name,
                mime_type,
                data,
                actor,
                object_key,
                version_classification,
            )
            if document.active_version is None:
                document.status = "pending_approval"
            if effective_classification != document.classification:
                previous_classification = document.classification
                document.classification = effective_classification
            else:
                previous_classification = None
            await self.audit.record(
                action="documents.version_uploaded",
                user_id=actor.id,
                entity_type="documents",
                entity_id=document.id,
                old_values=(
                    {"classification": previous_classification}
                    if previous_classification is not None
                    else None
                ),
                new_values={
                    "version": version_number,
                    "classification": document.classification,
                },
            )
            if idempotency_key:
                await bind(
                    self.session,
                    key=idempotency_key,
                    user_id=actor.id,
                    route=route,
                    resource_type="document_version",
                    resource_id=version.id,
                )
            commit_attempted = True
            await settle_storage_operation(self.session.commit())
        except BaseException as error:
            await settle_storage_operation(
                self._discard_uncommitted_version(object_key, commit_attempted=commit_attempted)
            )
            if not isinstance(error, Exception) or isinstance(error, AppException):
                raise
            logger.warning("document_version_write_failed", error_type=type(error).__name__)
            raise AppException(
                "The replacement version could not be saved. Retry the upload.",
                status_code=503,
                error_code="DOCUMENT_VERSION_SAVE_FAILED",
            ) from error
        self.session.expire_all()
        return await self._get_required(document_id)

    async def approve_version(
        self,
        document_id: UUID,
        version_id: UUID,
        actor: User,
        comments: str | None,
    ) -> Document:
        # Lock the parent row first so two approvers cannot both activate a version and
        # leave the document pointing at a superseded one.
        locked = await self.documents.lock_document(document_id)
        if not locked:
            raise NotFoundException("Document")
        document = await self._get_required(document_id)
        await self._ensure_approver(actor, document)
        self._ensure_evidence_classification_access(document, actor)
        if document.status == "archived":
            raise AppException("Archived documents cannot be revised.", status_code=409)
        version = await self.documents.get_version(version_id)
        if not version or version.document_id != document.id:
            raise NotFoundException("Document version")
        if version.uploaded_by == actor.id:
            raise AppException(
                "The person who uploaded a document version cannot approve that version.",
                status_code=403,
                error_code="DOCUMENT_SELF_APPROVAL_FORBIDDEN",
            )
        if version.status != "pending_approval":
            raise AppException(
                "Only versions pending approval can be approved.",
                status_code=409,
                error_code="DOCUMENT_VERSION_NOT_PENDING",
            )
        for existing in document.versions:
            if existing.status == "active":
                existing.status = "superseded"
        version.status = "active"
        version.approved_by = actor.id
        version.approved_at = utc_now()
        version.approval_comments = comments
        document.status = "active"
        document.active_version = version.version
        await self.audit.record(
            action="documents.approved",
            user_id=actor.id,
            entity_type="documents",
            entity_id=document.id,
            comments=comments,
            new_values={"active_version": version.version},
        )
        if document.uploaded_by:
            await self.notifications.create(
                user_id=document.uploaded_by,
                title="Document version approved",
                body=append_link(
                    f"{document.title} version {version.version} is now active.",
                    label="Open document",
                    url=document_url(document.id, version_id=version.id),
                ),
                notification_type="approval",
                reference_type="document",
                reference_id=document.id,
            )
        document_id = document.id
        await self.session.commit()
        self.session.expire_all()
        return await self._get_required(document_id)

    async def get(self, document_id: UUID, actor: User) -> Document:
        document = await self._get_required(document_id)
        await ensure_document_access(self.session, document, actor)
        self._ensure_evidence_classification_access(document, actor)
        return document

    async def list_document_versions(self, document_id: UUID, actor: User) -> list[DocumentVersion]:
        document = await self.get(document_id, actor)
        return list(document.versions)

    async def list_documents(
        self,
        *,
        project_id: UUID | None,
        document_type: str | None,
        search: str | None,
        actor: User,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Document], int]:
        return await self.documents.list_documents(
            project_id=project_id,
            document_type=document_type,
            search=search,
            limit=limit,
            offset=offset,
            scope_filter=await document_scope_filter(self.session, actor),
            classification_filter=self._classification_filter(actor),
            exclude_document_types=(
                None
                if has_permission(actor, PERMISSION_FINANCIAL_VIEW)
                else FINANCIAL_DOCUMENT_TYPES
            ),
        )

    async def classify_document(
        self,
        document_id: UUID,
        classification: EvidenceClassification,
        reason: str,
        actor: User,
        expected_classification: EvidenceClassification,
        expected_updated_at: datetime,
    ) -> Document:
        document = await self.documents.lock_document(document_id)
        if document is None:
            raise NotFoundException("Document")
        await ensure_document_access(self.session, document, actor)
        ensure_evidence_classification_reviewer(actor, document.uploaded_by, classification)
        if (
            document.classification != expected_classification
            or document.updated_at != expected_updated_at
        ):
            raise AppException(
                "Evidence classification changed. Reload it before reviewing.",
                status_code=409,
                error_code="EVIDENCE_CLASSIFICATION_CONFLICT",
            )
        if (
            document.document_type.strip().lower() in FINANCIAL_DOCUMENT_TYPES
            and classification != FINANCIAL
        ):
            raise AppException(
                "Financial document types must retain the financial classification.",
                status_code=422,
                error_code="EVIDENCE_CLASSIFICATION_INVALID",
            )
        if document.classification == FINANCIAL and classification != FINANCIAL:
            raise AppException(
                "Financial evidence cannot be reclassified as operational.",
                status_code=422,
                error_code="EVIDENCE_CLASSIFICATION_INVALID",
            )
        if classification == OPERATIONAL and any(
            version.classification == FINANCIAL for version in document.versions
        ):
            raise AppException(
                "A document with a financial version cannot be reclassified as operational.",
                status_code=422,
                error_code="EVIDENCE_CLASSIFICATION_INVALID",
            )
        if document.classification == classification:
            raise AppException(
                "Choose a stricter or unresolved classification for this review.",
                status_code=409,
                error_code="EVIDENCE_CLASSIFICATION_ALREADY_REVIEWED",
            )
        self._ensure_evidence_classification_access(document, actor)
        old_classification = document.classification
        for version in document.versions:
            if version.classification == UNCLASSIFIED:
                version.classification = classification
        document.classification = classification
        await self.audit.record(
            action="documents.classification_reviewed",
            user_id=actor.id,
            entity_type="documents",
            entity_id=document.id,
            comments=reason,
            old_values={"classification": old_classification},
            new_values={"classification": classification},
        )
        await self.session.commit()
        self.session.expire_all()
        return await self._get_required(document_id)

    async def resolve_download_version(
        self, document_id: UUID, version_id: UUID | None, actor: User
    ) -> DocumentVersion:
        version, _ = await self._resolve_live_download_version(document_id, version_id, actor)
        return version

    async def _resolve_live_download_version(
        self, document_id: UUID, version_id: UUID | None, actor: User
    ) -> tuple[DocumentVersion, str | None]:
        document = await self._get_required(document_id)
        await ensure_document_access(self.session, document, actor)
        self._ensure_evidence_classification_access(document, actor)
        version = self._select_version(document, version_id)
        state = (await self.documents.archive_states([version.id])).get(version.id)
        availability = _storage_availability(state)
        if availability == "archived":
            raise AppException(
                DOCUMENT_VERSION_ARCHIVED, status_code=409, error_code="DOCUMENT_VERSION_ARCHIVED"
            )
        if availability == "recovery_pending":
            raise AppException(
                DOCUMENT_VERSION_RECOVERY_PENDING,
                status_code=409,
                error_code="DOCUMENT_VERSION_RECOVERY_PENDING",
            )
        return version, state

    async def _original_version_digest(self, version: DocumentVersion) -> str | None:
        archive = await self.documents.get_archive(version.id)
        if archive is not None:
            if archive.state == "archived_only":
                if (
                    archive.document_id == version.document_id
                    and archive.source_bucket == self.settings.minio_bucket
                    and archive.source_key == version.storage_path
                    and archive.source_size == version.size_bytes == archive.remote_size
                    and archive.source_mime == version.mime_type
                    and archive.source_fingerprint == archive_source_fingerprint(version)
                    and archive.source_sha256 is not None
                    and archive.source_sha256 == archive.remote_sha256
                    and archive.verified_at is not None
                    and archive.receipt_digest is not None
                    and await self.documents.has_archive_verification(archive)
                ):
                    return archive.source_sha256
                return None
            if _storage_availability(archive.state) == "recovery_pending":
                return None
        return await original_digest(
            self._client(), self.settings.minio_bucket, version.storage_path,
            version.size_bytes, MAX_DOCUMENT_SIZE,
        )

    async def download_content(
        self, document_id: UUID, version_id: UUID | None, actor: User,
        range_header: str | None,
    ) -> Response:
        async def authorize(session: AsyncSession, current: User) -> ProtectedContent:
            version, archive_state = await DocumentService(session)._resolve_live_download_version(
                document_id, version_id, current,
            )
            return ProtectedContent(
                key=version.storage_path, size=version.size_bytes, mime=version.mime_type,
                filename=version.original_name, disposition="attachment",
                identity=(
                    version.id,
                    version.updated_at,
                    version.status,
                    version.classification,
                    archive_state,
                ),
            )

        async def audit_download(session: AsyncSession, current: User) -> None:
            version = await DocumentService(session).resolve_download_version(
                document_id, version_id, current,
            )
            await AuditService(session).record(
                action="documents.downloaded",
                user_id=current.id,
                entity_type="documents",
                entity_id=document_id,
                new_values={
                    "version": version.version,
                    "superseded": version.status == "superseded",
                    "delivery_phase": "content",
                },
            )

        return await stream_protected_content(
            self.session, actor, client=minio_upload_client(self.settings),
            bucket=self.settings.minio_bucket, limit=MAX_DOCUMENT_SIZE, range_header=range_header,
            authorize=authorize, audit_download=audit_download,
        )

    @staticmethod
    def _ensure_evidence_classification_access(document: Document, actor: User) -> None:
        ensure_evidence_classification_access(
            effective_document_classification(document),
            document.uploaded_by,
            actor,
            financial_document=document.document_type.strip().lower() in FINANCIAL_DOCUMENT_TYPES,
        )

    @staticmethod
    def _classification_filter(actor: User) -> ColumnElement[bool]:
        if has_permission(actor, PERMISSION_FINANCIAL_VIEW):
            return Document.classification.in_({UNCLASSIFIED, OPERATIONAL, FINANCIAL})
        return operational_document_predicate()

    async def _store_version(
        self,
        document: Document,
        version_number: int,
        original_name: str,
        mime_type: str,
        data: bytes,
        actor: User,
        object_key: str,
        classification: EvidenceClassification = UNCLASSIFIED,
    ) -> DocumentVersion:
        await run_storage_operation(
            lambda: self._upload_object(object_key, data, mime_type)
        )
        return await self.documents.add_version(
            DocumentVersion(
                document_id=document.id,
                version=version_number,
                status="pending_approval",
                classification=classification,
                storage_path=object_key,
                original_name=original_name,
                mime_type=mime_type,
                size_bytes=len(data),
                uploaded_by=actor.id,
            )
        )

    def _version_object_key(self, document_id: UUID, version: int, mime_type: str) -> str:
        extension = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png"}[
            mime_type
        ]
        return f"documents/{document_id}/v{version}/{uuid4().hex}{extension}"

    async def _discard_uncommitted_version(
        self, object_key: str | None, *, commit_attempted: bool
    ) -> None:
        try:
            await self.session.rollback()
            if object_key is None:
                return
            if commit_attempted:
                logger.warning("document_version_cleanup_unverified", reason="commit_outcome")
                return
            async with AsyncSessionLocal() as verifier:
                referenced = await verifier.scalar(
                    select(
                        select(DocumentVersion.id)
                        .where(DocumentVersion.storage_path == object_key)
                        .exists()
                    )
                )
            if referenced is False:
                failed = await discard_new_uploads(
                    self._client(), self.settings.minio_bucket, [object_key]
                )
                if failed:
                    logger.warning(
                        "document_version_cleanup_unverified",
                        reason="delete_failed",
                        attempt_id=uuid4().hex,
                    )
        except Exception as error:
            logger.warning("document_version_cleanup_unverified", error_type=type(error).__name__)

    async def _get_required(
        self, document_id: UUID, *, populate_existing: bool = False
    ) -> Document:
        document = await self.documents.get_document(
            document_id, populate_existing=populate_existing
        )
        if not document:
            raise NotFoundException("Document")
        return document

    def _select_version(self, document: Document, version_id: UUID | None) -> DocumentVersion:
        if version_id:
            for version in document.versions:
                if version.id == version_id and version.deleted_at is None:
                    return version
            raise NotFoundException("Document version")
        for version in document.versions:
            if version.version == document.active_version and version.deleted_at is None:
                return version
        raise NotFoundException("Document version")

    async def _ensure_approver(self, actor: User, document: Document) -> None:
        ensure_permission(actor, PERMISSION_DOCUMENTS_MANAGE)
        if document.project_id is not None:
            await ensure_project_access(self.session, document.project_id, actor)

    def _validate_file(self, filename: str, data: bytes) -> str:
        if len(data) > MAX_DOCUMENT_SIZE:
            raise AppException("Document exceeds the 60 MiB limit.", status_code=413)
        if Path(filename).suffix.lower() in BLOCKED_EXTENSIONS:
            raise AppException("File type is blocked.", status_code=422)
        header = data[:32]
        for mime_type, signatures in ALLOWED_DOCUMENT_MAGIC.items():
            if header.startswith(signatures):
                return mime_type
        raise AppException("Unsupported document type.", status_code=422)

    def _client(self) -> Minio:
        return minio_upload_client(self.settings)

    def _upload_object(self, object_key: str, data: bytes, content_type: str) -> None:
        client = self._client()
        if not client.bucket_exists(self.settings.minio_bucket):
            client.make_bucket(self.settings.minio_bucket)
        client.put_object(
            self.settings.minio_bucket,
            object_key,
            BytesIO(data),
            length=len(data),
            content_type=content_type,
        )
