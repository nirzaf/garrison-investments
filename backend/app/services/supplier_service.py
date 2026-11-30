import asyncio
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4

import structlog
from fastapi import UploadFile
from minio import Minio
from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models.activity_log import ActivityLog
from app.models.idempotency_record import IdempotencyRecord
from app.models.supplier import Supplier
from app.models.user import User
from app.schemas.suppliers import (
    SupplierAction,
    SupplierCreateRequest,
    SupplierResponse,
    SupplierUpdateRequest,
)
from app.services.audit_service import AuditService
from app.services.idempotency import bind, reserve_upload, upload_fingerprint
from app.services.storage_service import (
    ProtectedContent,
    actor_auth_session,
    discard_new_uploads,
    minio_upload_client,
    release_read_preflight,
    reload_verified_actor,
    run_storage_operation,
    settle_storage_operation,
    stream_protected_content,
)
from app.utils.exceptions import AppException, NotFoundException
from app.utils.permissions import (
    PERMISSION_SUPPLIERS_MANAGE,
    ensure_permission,
    has_permission,
)

logger = structlog.get_logger(__name__)

MAX_TDS_FILE_SIZE = 30 * 1024 * 1024
ALLOWED_SUPPLIER_FILE_MAGIC = {
    "application/pdf": (b"%PDF-",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
}
BLOCKED_EXTENSIONS = {".exe", ".sh", ".bat", ".cmd", ".js", ".ps1", ".php", ".py"}


class SupplierService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()
        self.audit = AuditService(session)

    def describe_suppliers(
        self, suppliers: list[Supplier], actor: User
    ) -> list[SupplierResponse]:
        can_manage = has_permission(actor, PERMISSION_SUPPLIERS_MANAGE)
        responses: list[SupplierResponse] = []
        for supplier in suppliers:
            allowed: list[SupplierAction] = []
            if can_manage:
                allowed.extend(["edit", "upload_tds"])
                if supplier.is_active:
                    allowed.append("deactivate")
            responses.append(
                SupplierResponse.model_validate(supplier).model_copy(
                    update={"allowed_actions": allowed}
                )
            )
        return responses

    def describe_supplier(self, supplier: Supplier, actor: User) -> SupplierResponse:
        return self.describe_suppliers([supplier], actor)[0]

    async def create_supplier(self, payload: SupplierCreateRequest, actor: User) -> Supplier:
        ensure_permission(actor, PERMISSION_SUPPLIERS_MANAGE)
        supplier = Supplier(**payload.model_dump())
        self.session.add(supplier)
        await self.session.flush()
        await self.audit.record(
            action="suppliers.created",
            user_id=actor.id,
            entity_type="suppliers",
            entity_id=supplier.id,
            new_values=payload.model_dump(mode="json"),
        )
        await self.session.commit()
        return supplier

    async def list_suppliers(
        self,
        *,
        active: bool | None,
        compliance_status: str | None,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Supplier], int]:
        query: Select[Supplier] = select(Supplier).where(Supplier.deleted_at.is_(None))
        if active is not None:
            query = query.where(Supplier.is_active.is_(active))
        if compliance_status:
            query = query.where(Supplier.compliance_status == compliance_status)
        if search:
            pattern = f"%{search.strip().lower()}%"
            query = query.where(
                or_(
                    func.lower(Supplier.name).like(pattern),
                    func.lower(Supplier.category).like(pattern),
                    func.lower(Supplier.tax_registration_number).like(pattern),
                )
            )
        total_query = select(func.count()).select_from(
            query.with_only_columns(Supplier.id).subquery()
        )
        suppliers = list(
            (
                await self.session.scalars(
                    query.order_by(Supplier.name.asc(), Supplier.id.asc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        total = int(await self.session.scalar(total_query) or 0)
        return suppliers, total

    async def update_supplier(
        self,
        supplier_id: UUID,
        payload: SupplierUpdateRequest,
        actor: User,
    ) -> Supplier:
        ensure_permission(actor, PERMISSION_SUPPLIERS_MANAGE)
        supplier = await self.get_supplier(supplier_id, for_update=True)
        self._check_revision(supplier, payload.expected_revision)
        proposed = payload.model_dump(exclude_unset=True, exclude={"expected_revision"})
        updates = {key: value for key, value in proposed.items() if getattr(supplier, key) != value}
        if not updates:
            return supplier
        old_values = {key: getattr(supplier, key) for key in updates}
        old_values["revision"] = supplier.revision
        for key, value in updates.items():
            setattr(supplier, key, value)
        supplier.revision += 1
        await self.audit.record(
            action="suppliers.updated",
            user_id=actor.id,
            entity_type="suppliers",
            entity_id=supplier.id,
            old_values={
                key: str(value) if value is not None else None for key, value in old_values.items()
            },
            new_values={
                **payload.model_dump(mode="json", include=set(updates)),
                "revision": supplier.revision,
            },
        )
        await self.session.commit()
        return supplier

    async def deactivate_supplier(
        self, supplier_id: UUID, actor: User, *, expected_revision: int
    ) -> Supplier:
        ensure_permission(actor, PERMISSION_SUPPLIERS_MANAGE)
        supplier = await self.get_supplier(supplier_id, for_update=True)
        self._check_revision(supplier, expected_revision)
        if not supplier.is_active:
            return supplier
        supplier.is_active = False
        supplier.revision += 1
        await self.audit.record(
            action="suppliers.deactivated",
            user_id=actor.id,
            entity_type="suppliers",
            entity_id=supplier.id,
            new_values={"is_active": False, "revision": supplier.revision},
        )
        await self.session.commit()
        return supplier

    async def upload_tds_document(
        self,
        supplier_id: UUID,
        file: UploadFile,
        actor: User,
        *,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> Supplier:
        """Upload or replace a supplier TDS document.

        Keyed requests must include ``expected_revision`` for optimistic concurrency.
        Legacy unkeyed callers without ``expected_revision`` retain serialized row
        locking without optimistic stale-edit protection.
        """
        ensure_permission(actor, PERMISSION_SUPPLIERS_MANAGE)
        if idempotency_key is not None and expected_revision is None:
            raise AppException(
                "Reload the supplier before retrying a keyed TDS document upload.",
                status_code=422,
                error_code="SUPPLIER_UPLOAD_REVISION_REQUIRED",
            )
        if expected_revision is not None and expected_revision < 1:
            raise AppException(
                "Expected revision must be at least 1.",
                status_code=422,
                error_code="INVALID_EXPECTED_REVISION",
            )
        caller_owned_tx = self.session.in_transaction()
        actor_id = actor.id
        actor_role = actor.role
        actor_revision = actor.access_revision
        auth_session_id = actor_auth_session(actor)
        if not caller_owned_tx:
            await release_read_preflight(self.session)

        data = await file.read(MAX_TDS_FILE_SIZE + 1)
        original_name = file.filename or "tds-document"
        mime_type = self._validate_file(original_name, data)
        extension = {
            "application/pdf": ".pdf",
            "image/jpeg": ".jpg",
            "image/png": ".png",
        }[mime_type]
        fingerprint: str | None = None
        if idempotency_key:
            fingerprint, _ = await asyncio.to_thread(
                upload_fingerprint,
                "supplier_tds",
                actor_id,
                supplier_id,
                original_name,
                mime_type,
                data,
                expected_revision=expected_revision,
            )

        if not caller_owned_tx:
            actor = await reload_verified_actor(
                self.session,
                actor_id=actor_id,
                expected_role=actor_role,
                expected_access_revision=actor_revision,
                auth_session_id=auth_session_id,
            )
        ensure_permission(actor, PERMISSION_SUPPLIERS_MANAGE)
        supplier = await self.get_supplier(supplier_id, for_update=True)
        route = f"suppliers.tds:{supplier_id}"
        if idempotency_key and fingerprint is not None:
            receipt = await reserve_upload(
                self.session,
                key=idempotency_key,
                user_id=actor.id,
                route=route,
                fingerprint=fingerprint,
            )
            if receipt.resource_id is not None:
                conflict = AppException(
                    "This upload key belongs to a different TDS upload.",
                    status_code=409,
                    error_code="SUPPLIER_UPLOAD_KEY_CONFLICT",
                )
                receipt_json = receipt.response_json
                if (
                    receipt.resource_type != "supplier_tds"
                    or receipt.resource_id != supplier.id
                    or receipt.request_fingerprint != fingerprint
                    or not isinstance(receipt_json, dict)
                    or receipt_json.get("supplier_id") != str(supplier.id)
                    or not isinstance(receipt_json.get("tds_document_key"), str)
                    or not receipt_json.get("tds_document_key")
                    or not isinstance(receipt_json.get("revision"), int)
                ):
                    raise conflict
                return supplier

        if expected_revision is not None:
            self._check_revision(supplier, expected_revision)

        object_key = f"suppliers/{supplier.id}/tds/{uuid4().hex}{extension}"
        put_started = False
        commit_attempted = False
        try:
            put_started = True
            await run_storage_operation(lambda: self._upload_object(object_key, data, mime_type))
            old_key = supplier.tds_document_key
            supplier.tds_document_key = object_key
            supplier.revision += 1
            await self.audit.record(
                action="suppliers.tds_uploaded",
                user_id=actor.id,
                entity_type="suppliers",
                entity_id=supplier.id,
                old_values={"tds_document_key": old_key},
                new_values={"tds_document_key": object_key, "revision": supplier.revision},
            )
            if idempotency_key:
                await bind(
                    self.session,
                    key=idempotency_key,
                    user_id=actor.id,
                    route=route,
                    resource_type="supplier_tds",
                    resource_id=supplier.id,
                    request_fingerprint=fingerprint,
                    response_json={
                        "supplier_id": str(supplier.id),
                        "tds_document_key": object_key,
                        "revision": supplier.revision,
                    },
                )
            commit_attempted = True
            await settle_storage_operation(self.session.commit())
        except BaseException as error:
            await settle_storage_operation(
                self._discard_uncommitted_tds(
                    supplier_id,
                    object_key if put_started else None,
                    commit_attempted=commit_attempted,
                )
            )
            if not isinstance(error, Exception) or isinstance(error, AppException):
                raise
            logger.warning("supplier_tds_write_failed", error_type=type(error).__name__)
            raise AppException(
                "The TDS document could not be saved. Retry the upload.",
                status_code=503,
                error_code="SUPPLIER_TDS_SAVE_FAILED",
            ) from error
        return supplier

    async def _discard_uncommitted_tds(
        self,
        supplier_id: UUID,
        object_key: str | None,
        *,
        commit_attempted: bool,
    ) -> None:
        try:
            await self.session.rollback()
            if object_key is None:
                return
            if commit_attempted:
                logger.warning(
                    "supplier_tds_cleanup_unverified",
                    reason="commit_outcome",
                    attempt_id=uuid4().hex,
                )
                return
            async with AsyncSessionLocal() as verifier:
                current_key = await verifier.scalar(
                    select(Supplier.tds_document_key).where(Supplier.id == supplier_id)
                )
                recorded = await verifier.scalar(
                    select(ActivityLog.id)
                    .where(
                        ActivityLog.entity_id == supplier_id,
                        ActivityLog.action == "suppliers.tds_uploaded",
                        or_(
                            ActivityLog.new_values["tds_document_key"].as_string() == object_key,
                            ActivityLog.old_values["tds_document_key"].as_string() == object_key,
                        ),
                    )
                    .limit(1)
                )
                receipt_ref = await verifier.scalar(
                    select(IdempotencyRecord.id)
                    .where(
                        IdempotencyRecord.resource_id == supplier_id,
                        IdempotencyRecord.resource_type == "supplier_tds",
                        IdempotencyRecord.response_json["tds_document_key"].as_string()
                        == object_key,
                    )
                    .limit(1)
                )
            if current_key != object_key and recorded is None and receipt_ref is None:
                failed = await discard_new_uploads(
                    self._client(), self.settings.minio_bucket, [object_key]
                )
                if failed:
                    logger.warning(
                        "supplier_tds_cleanup_unverified",
                        reason="delete_failed",
                        attempt_id=uuid4().hex,
                    )
        except Exception as error:
            logger.warning("supplier_tds_cleanup_unverified", error_type=type(error).__name__)

    async def resolve_tds_attachment(self, supplier_id: UUID, actor: User) -> str:
        ensure_permission(actor, PERMISSION_SUPPLIERS_MANAGE)
        supplier = await self.get_supplier(supplier_id)
        if not supplier.tds_document_key:
            raise NotFoundException("Supplier TDS document")
        return supplier.tds_document_key

    async def tds_attachment_content(
        self, supplier_id: UUID, actor: User, range_header: str | None
    ) -> Response:
        async def authorize(session: AsyncSession, current: User) -> ProtectedContent:
            key = await SupplierService(session).resolve_tds_attachment(supplier_id, current)
            return ProtectedContent(
                key, None, frozenset(ALLOWED_SUPPLIER_FILE_MAGIC),
                "Supplier TDS document" + Path(key).suffix,
                "attachment", (supplier_id,),
            )

        async def audit(session: AsyncSession, current: User) -> None:
            await AuditService(session).record(
                action="suppliers.tds_downloaded", user_id=current.id,
                entity_type="suppliers", entity_id=supplier_id,
                new_values={"delivery_phase": "content_started"},
            )

        return await stream_protected_content(
            self.session, actor, client=self._client(), bucket=self.settings.minio_bucket,
            limit=MAX_TDS_FILE_SIZE, range_header=range_header, authorize=authorize,
            audit_download=audit,
        )

    async def get_supplier(
        self,
        supplier_id: UUID,
        *,
        for_update: bool = False,
        populate_existing: bool = False,
    ) -> Supplier:
        query = select(Supplier).where(Supplier.id == supplier_id, Supplier.deleted_at.is_(None))
        if for_update:
            query = query.with_for_update()
        if for_update or populate_existing:
            query = query.execution_options(populate_existing=True)
        supplier = await self.session.scalar(query)
        if not supplier:
            raise NotFoundException("Supplier")
        return supplier

    async def get_active_supplier(
        self, supplier_id: UUID, *, lock_selection: bool = False
    ) -> Supplier:
        query = select(Supplier).where(
            Supplier.id == supplier_id,
            Supplier.is_active.is_(True),
            Supplier.deleted_at.is_(None),
        )
        if lock_selection:
            query = query.with_for_update(read=True)
        supplier = await self.session.scalar(query)
        if not supplier:
            raise NotFoundException("Active supplier")
        return supplier

    @staticmethod
    def _check_revision(supplier: Supplier, expected_revision: int) -> None:
        if expected_revision != supplier.revision:
            raise AppException(
                "This supplier changed. Compare your edits with the saved record.",
                status_code=409,
                error_code="SUPPLIER_REVISION_CONFLICT",
            )

    def _validate_file(self, filename: str, data: bytes) -> str:
        if len(data) > MAX_TDS_FILE_SIZE:
            raise AppException("File exceeds the 30 MiB limit.", status_code=413)
        if Path(filename).suffix.lower() in BLOCKED_EXTENSIONS:
            raise AppException("File type is blocked.", status_code=422)
        header = data[:32]
        for mime_type, signatures in ALLOWED_SUPPLIER_FILE_MAGIC.items():
            if header.startswith(signatures):
                return mime_type
        raise AppException("Unsupported supplier document type.", status_code=422)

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
