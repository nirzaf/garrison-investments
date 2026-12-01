import asyncio
import json
from collections.abc import AsyncIterator, Callable, Coroutine
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from hashlib import sha256
from typing import BinaryIO, Literal, cast
from uuid import UUID, uuid4

import structlog
from minio.error import S3Error
from sqlalchemy import Select, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile
from starlette.responses import Response

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models.idempotency_record import IdempotencyRecord
from app.models.quotation import QUOTATION_NUMBER_INDEX, Quotation, QuotationAttachment
from app.models.user import User
from app.schemas.quotations import (
    QuotationAttachmentListResponse,
    QuotationAttachmentResponse,
    QuotationCreateRequest,
    QuotationDownloadResponse,
    QuotationListResponse,
    QuotationPdfGenerateRequest,
    QuotationPdfGenerateResponse,
    QuotationPdfPreviewRequest,
    QuotationResponse,
    QuotationStatus,
    QuotationStatusCounts,
    QuotationUpdateRequest,
    has_control_characters,
)
from app.services.audit_service import AuditService
from app.services.document_service import (
    ALLOWED_DOCUMENT_MAGIC,
    MAX_DOCUMENT_SIZE,
)
from app.services.idempotency import bind, resolve_or_reserve, validate_key
from app.services.pdf_delivery import render_pdf_with_limits
from app.services.pdf_rendering import MAX_PDF_BYTES
from app.services.quotation_pdf import QuotationPrintSource, quotation_print_source
from app.services.storage_service import (
    ProtectedContent,
    actor_auth_session,
    discard_new_uploads,
    minio_client,
    minio_upload_client,
    original_digest,
    release_read_preflight,
    reload_verified_actor,
    run_storage_operation,
    stat_verified_object,
    stream_protected_content,
)
from app.utils.exceptions import (
    AppException,
    BusinessRuleException,
    NotFoundException,
    PermissionDeniedException,
)
from app.utils.permissions import (
    PERMISSION_QUOTATIONS_MANAGE,
    PERMISSION_QUOTATIONS_VIEW,
    ROLE_GROUP_PROJECT_MANAGER,
    ROLE_MANAGING_DIRECTOR,
    ROLE_MEP_PROJECT_MANAGER,
    ROLE_OPERATIONS_DIRECTOR,
    ensure_permission,
)
from app.utils.time import utc_now

logger = structlog.get_logger(__name__)
WRITERS = {ROLE_GROUP_PROJECT_MANAGER, ROLE_MEP_PROJECT_MANAGER}
DIRECTORS = {ROLE_MANAGING_DIRECTOR, ROLE_OPERATIONS_DIRECTOR}
CREATE_ROUTE = "quotations.create"
ATTACH_ROUTE = "quotations.attachment"
PDF_GENERATE_ROUTE = "quotations.pdf.generate"
PDF = "application/pdf"


@dataclass(frozen=True)
class QuotationPdf:
    name: str
    stream: BinaryIO
    size_bytes: int
    digest: str


async def read_quotation_pdf(file: UploadFile) -> QuotationPdf:
    filename = file.filename or ""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if (
        not 4 < len(name) <= 255
        or not name.lower().endswith(".pdf")
        or has_control_characters(filename)
        or file.content_type not in {PDF, "application/octet-stream"}
    ):
        raise AppException(
            "Select a valid PDF file.", status_code=422, error_code="QUOTATION_PDF_INVALID"
        )
    return await _settle(asyncio.to_thread(_inspect_pdf, name, file.file))


async def _settle[T](operation: Coroutine[object, object, T]) -> T:
    task = asyncio.create_task(operation)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.exception()
        raise


def _inspect_pdf(name: str, stream: BinaryIO) -> QuotationPdf:
    stream.seek(0)
    size = 0
    digest = sha256()
    header = b""
    while chunk := stream.read(min(1024 * 1024, MAX_DOCUMENT_SIZE + 1 - size)):
        size += len(chunk)
        if size > MAX_DOCUMENT_SIZE:
            raise AppException(
                "PDF exceeds the 60 MiB limit.",
                status_code=413,
                error_code="QUOTATION_PDF_TOO_LARGE",
            )
        header += chunk[: max(0, 5 - len(header))]
        digest.update(chunk)
    if not header.startswith(ALLOWED_DOCUMENT_MAGIC[PDF]):
        raise AppException(
            "Select a valid PDF file.", status_code=422, error_code="QUOTATION_PDF_INVALID"
        )
    stream.seek(0)
    return QuotationPdf(name, stream, size, digest.hexdigest())


def _fingerprint(payload: dict) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _required_key(value: str | None) -> str:
    key = validate_key(value)
    if key is None:
        raise AppException(
            "An Idempotency-Key header is required.",
            status_code=422,
            error_code="QUOTATION_IDEMPOTENCY_KEY_REQUIRED",
        )
    return key


def _check_replay(matches: bool) -> None:
    if not matches:
        raise BusinessRuleException(
            "This request key was used for different input.", error_code="QUOTATION_REPLAY_CONFLICT"
        )


class QuotationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    def _scope(self, actor: User, *, write: bool = False) -> Select[Quotation]:
        permission = PERMISSION_QUOTATIONS_MANAGE if write else PERMISSION_QUOTATIONS_VIEW
        ensure_permission(actor, permission)
        if not actor.is_active or actor.deleted_at is not None:
            raise PermissionDeniedException(permission)
        query = select(Quotation)
        if actor.role in WRITERS:
            return query.where(Quotation.created_by_id == actor.id)
        if not write and actor.role in DIRECTORS:
            return query
        raise PermissionDeniedException(permission)

    async def _get(
        self, actor: User, quotation_id: UUID, *, write: bool = False, lock: bool = False
    ) -> Quotation:
        query = self._scope(actor, write=write).where(Quotation.id == quotation_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        quotation = await self.session.scalar(query)
        if quotation is None:
            raise NotFoundException("Quotation")
        if lock:
            self._scope(await self._reload_actor(actor.id), write=write)
        return quotation

    async def check_attachment_scope(self, actor: User, quotation_id: UUID) -> None:
        await self._get(actor, quotation_id, write=True)

    async def _current(self, quotation_id: UUID) -> QuotationAttachment | None:
        return await self.session.scalar(
            select(QuotationAttachment)
            .where(QuotationAttachment.quotation_id == quotation_id)
            .order_by(QuotationAttachment.version.desc())
            .limit(1)
        )

    def _response(
        self, actor: User, quotation: Quotation, attachment: QuotationAttachment | None
    ) -> QuotationResponse:
        return QuotationResponse.model_validate(quotation).with_attachment(
            QuotationAttachmentResponse.model_validate(attachment) if attachment else None,
            can_edit=actor.role in WRITERS and quotation.created_by_id == actor.id,
        )

    async def list_quotations(
        self,
        actor: User,
        *,
        limit: int,
        offset: int,
        search: str,
        status: QuotationStatus | None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> QuotationListResponse:
        query = self._scope(actor)
        if search:
            query = query.where(
                or_(
                    Quotation.quotation_number.icontains(search, autoescape=True),
                    Quotation.client_name.icontains(search, autoescape=True),
                )
            )
        if date_from is not None:
            query = query.where(Quotation.quotation_date >= date_from)
        if date_to is not None:
            query = query.where(Quotation.quotation_date <= date_to)
        async with self._transaction():
            base = query.subquery()
            groups = await self.session.execute(
                select(base.c.status, func.count()).group_by(base.c.status)
            )
            counts = {"pending": 0, "accepted": 0, "rejected": 0}
            counts.update(dict(groups.all()))
            status_counts = QuotationStatusCounts(total=sum(counts.values()), **counts)
            total = counts[status] if status else status_counts.total
            if status is not None:
                query = query.where(Quotation.status == status)
            records = (
                await self.session.scalars(
                    query.order_by(Quotation.quotation_date.desc(), Quotation.id.desc())
                    .offset(offset)
                    .limit(limit)
                )
            ).all()
            attachments = {}
            if records:
                current = await self.session.scalars(
                    select(QuotationAttachment)
                    .where(QuotationAttachment.quotation_id.in_([item.id for item in records]))
                    .ext(distinct_on(QuotationAttachment.quotation_id))
                    .order_by(QuotationAttachment.quotation_id, QuotationAttachment.version.desc())
                )
                attachments = {item.quotation_id: item for item in current}
            return QuotationListResponse(
                items=[self._response(actor, item, attachments.get(item.id)) for item in records],
                total=total,
                status_counts=status_counts,
            )

    async def get(self, actor: User, quotation_id: UUID) -> QuotationResponse:
        quotation = await self._get(actor, quotation_id)
        return self._response(actor, quotation, await self._current(quotation_id))

    async def create(
        self,
        actor: User,
        payload: QuotationCreateRequest,
        pdf: QuotationPdf | None,
        header: str | None,
    ) -> QuotationResponse:
        self._scope(actor, write=True)
        key = _required_key(header)
        digest = _fingerprint(
            {
                "fields": payload.model_dump(mode="json"),
                "file": {"name": pdf.name, "sha256": pdf.digest} if pdf else None,
            }
        )
        actor_id = actor.id
        async with self._transaction() as uploaded:
            actor = await self._reload_actor(actor_id)
            self._scope(actor, write=True)
            existing = await resolve_or_reserve(
                self.session, key=key, user_id=actor_id, route=CREATE_ROUTE
            )
            if existing is not None:
                return await self._replay_create(actor, existing, digest)
            quotation = Quotation(
                **payload.model_dump(exclude={"amount"}),
                amount=Decimal(payload.amount),
                currency=self.settings.business_currency,
                created_by_id=actor.id,
                updated_by_id=actor.id,
                record_revision=1,
                create_request_digest=digest,
            )
            self.session.add(quotation)
            await self.session.flush()
            winner = await bind(
                self.session,
                key=key,
                user_id=actor.id,
                route=CREATE_ROUTE,
                resource_type="quotations",
                resource_id=quotation.id,
            )
            if winner != quotation.id:
                await self.session.rollback()
                actor = await self._reload_actor(actor_id)
                return await self._replay_create(actor, winner, digest)
            attachment = None
            await self._audit(actor, quotation, "created", status=quotation.status)
            if pdf is not None:
                attachment = await self._save_pdf(actor, quotation, pdf, 1, digest, uploaded)
            return await self._commit_response(actor, quotation, attachment)

    async def _replay_create(
        self, actor: User, quotation_id: UUID, digest: str
    ) -> QuotationResponse:
        quotation = await self._get(actor, quotation_id, write=True)
        _check_replay(quotation.create_request_digest == digest)
        return self._response(actor, quotation, await self._current(quotation_id))

    async def _reload_actor(self, actor_id: UUID) -> User:
        actor = await self.session.get(User, actor_id, populate_existing=True)
        if actor is None:
            raise PermissionDeniedException(PERMISSION_QUOTATIONS_MANAGE)
        return actor

    async def update(
        self, actor: User, quotation_id: UUID, payload: QuotationUpdateRequest
    ) -> QuotationResponse:
        async with self._transaction():
            quotation = await self._get(actor, quotation_id, write=True, lock=True)
            self._check_revision(quotation, payload.expected_revision)
            changes = payload.model_dump(exclude={"expected_revision", "amount"})
            changes["amount"] = Decimal(payload.amount)
            differences = {
                key: value for key, value in changes.items() if value != getattr(quotation, key)
            }
            attachment = await self._current(quotation_id)
            if not differences:
                return self._response(actor, quotation, attachment)
            old_status = quotation.status
            for field, value in differences.items():
                setattr(quotation, field, value)
            quotation.record_revision += 1
            quotation.updated_by_id = actor.id
            status_change = (
                {"previous_status": old_status, "status": quotation.status}
                if "status" in differences
                else {}
            )
            await self._audit(
                actor, quotation, "updated", changed_fields=sorted(differences), **status_change
            )
            return await self._commit_response(actor, quotation, attachment)

    async def attach(
        self,
        actor: User,
        quotation_id: UUID,
        expected_revision: int,
        pdf: QuotationPdf,
        header: str | None,
    ) -> QuotationResponse:
        await self.check_attachment_scope(actor, quotation_id)
        actor_id = actor.id
        key = _required_key(header)
        digest = _fingerprint(
            {
                "quotation_id": str(quotation_id),
                "revision": expected_revision,
                "name": pdf.name,
                "sha256": pdf.digest,
            }
        )
        async with self._transaction() as uploaded:
            existing = await resolve_or_reserve(
                self.session, key=key, user_id=actor.id, route=ATTACH_ROUTE
            )
            quotation = await self._get(actor, quotation_id, write=True, lock=True)
            if existing is not None:
                return await self._replay_attachment(actor, quotation, existing, digest)
            self._check_revision(quotation, expected_revision)
            current = await self._current(quotation_id)
            if current and current.sha256 == pdf.digest and current.size_bytes == pdf.size_bytes:
                raise BusinessRuleException(
                    "This PDF is already attached. Select a different PDF to replace it.",
                    error_code="QUOTATION_PDF_UNCHANGED",
                )
            attachment_id = uuid4()
            winner = await bind(
                self.session,
                key=key,
                user_id=actor.id,
                route=ATTACH_ROUTE,
                resource_type="quotation_attachments",
                resource_id=attachment_id,
            )
            if winner != attachment_id:
                await self.session.rollback()
                actor = await self._reload_actor(actor_id)
                quotation = await self._get(actor, quotation_id, write=True)
                return await self._replay_attachment(actor, quotation, winner, digest)
            quotation.record_revision += 1
            quotation.updated_by_id = actor.id
            attachment = await self._save_pdf(
                actor,
                quotation,
                pdf,
                current.version + 1 if current else 1,
                digest,
                uploaded,
                attachment_id=attachment_id,
            )
            return await self._commit_response(actor, quotation, attachment)

    async def _replay_attachment(
        self, actor: User, quotation: Quotation, attachment_id: UUID, digest: str
    ) -> QuotationResponse:
        replay = await self.session.scalar(
            select(QuotationAttachment).where(
                QuotationAttachment.id == attachment_id,
                QuotationAttachment.quotation_id == quotation.id,
            )
        )
        _check_replay(replay is not None and replay.upload_request_digest == digest)
        return self._response(actor, quotation, await self._current(quotation.id))

    async def preview_source(
        self,
        actor: User,
        quotation_id: UUID,
        payload: QuotationPdfPreviewRequest,
    ) -> QuotationPrintSource:
        quotation = await self._get(actor, quotation_id, write=True)
        self._check_revision(quotation, payload.expected_revision)
        return quotation_print_source(quotation, payload.composition)

    async def generate_pdf(
        self,
        actor: User,
        quotation_id: UUID,
        payload: QuotationPdfGenerateRequest,
        header: str | None,
    ) -> QuotationPdfGenerateResponse:
        quotation = await self._get(actor, quotation_id, write=True)
        key = _required_key(header)
        fingerprint = _fingerprint(
            {
                "quotation_id": str(quotation_id),
                "payload": payload.model_dump(mode="json"),
            }
        )
        previous = await self.session.scalar(
            select(IdempotencyRecord.resource_id).where(
                IdempotencyRecord.user_id == actor.id,
                IdempotencyRecord.key == key,
                IdempotencyRecord.route == PDF_GENERATE_ROUTE,
            )
        )
        actor_id, role, revision = actor.id, actor.role, actor.access_revision
        auth_session_id = actor_auth_session(actor)
        if previous is not None:
            actor = await reload_verified_actor(
                self.session, actor_id=actor_id, expected_role=role,
                expected_access_revision=revision, auth_session_id=auth_session_id,
            )
            quotation = await self._get(actor, quotation_id, write=True)
            return await self._generated_result(actor, quotation, previous, fingerprint)

        source = self._confirm_pdf_preview(quotation, payload)
        await release_read_preflight(self.session)
        rendered = await render_pdf_with_limits(source.document)
        object_key = f"quotations/{quotation_id}/generated/{uuid4().hex}.pdf"
        try:
            async with self._transaction() as uploaded:
                uploaded.append(object_key)
                pdf = QuotationPdf(
                    rendered.filename,
                    cast(BinaryIO, rendered.stream),
                    rendered.size,
                    rendered.sha256,
                )
                await self._stage_generated_pdf(object_key, pdf)
                existing = await resolve_or_reserve(
                    self.session,
                    key=key,
                    user_id=actor_id,
                    route=PDF_GENERATE_ROUTE,
                )
                actor = await reload_verified_actor(
                    self.session,
                    actor_id=actor_id,
                    expected_role=role,
                    expected_access_revision=revision,
                    auth_session_id=auth_session_id,
                )
                quotation = await self._get(actor, quotation_id, write=True, lock=True)
                actor = await reload_verified_actor(
                    self.session,
                    actor_id=actor_id,
                    expected_role=role,
                    expected_access_revision=revision,
                    auth_session_id=auth_session_id,
                )
                if existing is not None:
                    result = await self._generated_result(
                        actor,
                        quotation,
                        existing,
                        fingerprint,
                    )
                else:
                    self._confirm_pdf_preview(quotation, payload)
                    current = await self._current(quotation_id)
                    attachment = QuotationAttachment(
                        id=uuid4(),
                        quotation_id=quotation_id,
                        version=current.version + 1 if current else 1,
                        storage_path=object_key,
                        original_name=pdf.name,
                        mime_type=PDF,
                        size_bytes=pdf.size_bytes,
                        sha256=pdf.digest,
                        uploaded_by_id=actor_id,
                        upload_request_digest=fingerprint,
                        source_kind="generated",
                        generated_from_revision=payload.expected_revision,
                        generation_digest=source.digest,
                        template_version=rendered.template_version,
                        generation_snapshot=source.snapshot,
                        generated_at=utc_now(),
                    )
                    self.session.add(attachment)
                    winner = await bind(
                        self.session,
                        key=key,
                        user_id=actor_id,
                        route=PDF_GENERATE_ROUTE,
                        resource_type="quotation_attachments",
                        resource_id=attachment.id,
                        request_fingerprint=fingerprint,
                    )
                    _check_replay(winner == attachment.id)
                    quotation.record_revision += 1
                    quotation.updated_by_id = actor_id
                    await self._audit(
                        actor,
                        quotation,
                        "pdf_generated",
                        attachment_id=str(attachment.id),
                        attachment_version=attachment.version,
                        source_digest=source.digest,
                        sha256=pdf.digest,
                        template_version=rendered.template_version,
                        as_of=attachment.generated_at.isoformat()
                        if attachment.generated_at
                        else None,
                    )
                    record = await self._commit_response(actor, quotation, attachment)
                    return QuotationPdfGenerateResponse(
                        record=record,
                        generated_attachment=QuotationAttachmentResponse.model_validate(attachment),
                    )
            await release_read_preflight(self.session)
            await _settle(self._discard_staged([object_key]))
            return result
        finally:
            rendered.stream.close()

    def _confirm_pdf_preview(
        self,
        quotation: Quotation,
        payload: QuotationPdfGenerateRequest,
    ) -> QuotationPrintSource:
        self._check_revision(quotation, payload.expected_revision)
        source = quotation_print_source(quotation, payload.composition)
        if source.digest != payload.preview_digest:
            raise BusinessRuleException(
                "The quotation inputs changed. Preview them again before saving.",
                error_code="QUOTATION_PDF_PREVIEW_CHANGED",
            )
        return source

    async def _generated_result(
        self,
        actor: User,
        quotation: Quotation,
        attachment_id: UUID,
        fingerprint: str,
    ) -> QuotationPdfGenerateResponse:
        attachment = await self.session.scalar(
            select(QuotationAttachment).where(
                QuotationAttachment.id == attachment_id,
                QuotationAttachment.quotation_id == quotation.id,
                QuotationAttachment.source_kind == "generated",
            )
        )
        if attachment is None or attachment.upload_request_digest != fingerprint:
            _check_replay(False)
            raise AssertionError("Incompatible quotation replay")
        record = self._response(actor, quotation, await self._current(quotation.id))
        return QuotationPdfGenerateResponse(
            record=record,
            generated_attachment=QuotationAttachmentResponse.model_validate(attachment),
        )

    async def _stage_generated_pdf(self, key: str, pdf: QuotationPdf) -> None:
        try:
            await run_storage_operation(lambda: self._put_pdf(key, pdf))
            client = minio_upload_client(self.settings)
            bucket = self.settings.minio_bucket
            await stat_verified_object(
                client,
                bucket,
                key,
                expected_size=pdf.size_bytes,
                expected_mime=PDF,
            )
            if (
                await original_digest(client, bucket, key, pdf.size_bytes, MAX_PDF_BYTES)
                != pdf.digest
            ):
                raise ValueError("PDF verification failed")
        except Exception:
            raise AppException(
                "Quotation file storage is temporarily unavailable.",
                status_code=503,
                error_code="QUOTATION_STORAGE_UNAVAILABLE",
            ) from None

    async def list_attachments(
        self,
        actor: User,
        quotation_id: UUID,
        limit: int,
        offset: int,
    ) -> QuotationAttachmentListResponse:
        await self._get(actor, quotation_id)
        criteria = QuotationAttachment.quotation_id == quotation_id
        total = await self.session.scalar(
            select(func.count()).select_from(QuotationAttachment).where(criteria)
        )
        rows = await self.session.scalars(
            select(QuotationAttachment)
            .where(criteria)
            .order_by(QuotationAttachment.version.desc())
            .offset(offset)
            .limit(limit)
        )
        return QuotationAttachmentListResponse(
            total=total or 0,
            items=[QuotationAttachmentResponse.model_validate(row) for row in rows],
        )

    async def _download_attachment(
        self,
        actor: User,
        quotation_id: UUID,
        attachment_id: UUID | None = None,
    ) -> tuple[Quotation, QuotationAttachment]:
        quotation = await self._get(actor, quotation_id)
        attachment = (
            await self._current(quotation_id)
            if attachment_id is None
            else (
                await self.session.scalar(
                    select(QuotationAttachment).where(
                        QuotationAttachment.quotation_id == quotation_id,
                        QuotationAttachment.id == attachment_id,
                    )
                )
            )
        )
        if attachment is None:
            raise AppException(
                "Quotation attachment not found.",
                status_code=404,
                error_code="QUOTATION_ATTACHMENT_NOT_FOUND",
            )
        return quotation, attachment

    async def attachment_locator(
        self, actor: User, quotation_id: UUID, variant: Literal["download", "preview"]
    ) -> QuotationDownloadResponse:
        await self._download_attachment(actor, quotation_id)
        return QuotationDownloadResponse(
            url=f"/api/v1/quotations/{quotation_id}/{variant}/content",
            expires_in_seconds=0,
            requires_auth=True,
        )

    async def attachment_content(
        self,
        actor: User,
        quotation_id: UUID,
        variant: Literal["download", "preview"],
        range_header: str | None,
        *,
        attachment_id: UUID | None = None,
    ) -> Response:
        checksum: str | None = None

        async def authorize(session: AsyncSession, current: User) -> ProtectedContent:
            nonlocal checksum
            _, attachment = await QuotationService(session)._download_attachment(
                current,
                quotation_id,
                attachment_id,
            )
            if checksum is None:
                checksum = attachment.sha256
            return ProtectedContent(
                attachment.storage_path,
                attachment.size_bytes,
                PDF,
                attachment.original_name,
                "inline" if variant == "preview" else "attachment",
                (quotation_id, attachment.id, attachment.version),
            )

        async def audit(session: AsyncSession, current: User) -> None:
            service = QuotationService(session)
            quotation, attachment = await service._download_attachment(
                current,
                quotation_id,
                attachment_id,
            )
            await service._audit(
                current,
                quotation,
                "preview_url_issued" if variant == "preview" else "download_url_issued",
                attachment_id=str(attachment.id),
                attachment_version=attachment.version,
            )

        response = await stream_protected_content(
            self.session,
            actor,
            client=minio_upload_client(self.settings),
            bucket=self.settings.minio_bucket,
            limit=MAX_DOCUMENT_SIZE,
            range_header=range_header,
            authorize=authorize,
            audit_download=audit,
            object_error_codes=(
                "QUOTATION_ATTACHMENT_OBJECT_MISSING",
                "QUOTATION_ATTACHMENT_OBJECT_INVALID",
            ),
        )
        if response.status_code == 200 and checksum and attachment_id is not None:
            response.headers["X-Document-SHA256"] = checksum
        return response

    @staticmethod
    def _check_revision(quotation: Quotation, expected: int) -> None:
        if quotation.record_revision != expected:
            raise BusinessRuleException(
                "This quotation changed. Reload it before saving.",
                error_code="QUOTATION_REVISION_CONFLICT",
            )

    async def _commit_response(
        self, actor: User, quotation: Quotation, attachment: QuotationAttachment | None
    ) -> QuotationResponse:
        await self.session.flush()
        await self.session.refresh(quotation)
        response = self._response(actor, quotation, attachment)
        await self.session.commit()
        return response

    async def _save_pdf(
        self,
        actor: User,
        quotation: Quotation,
        pdf: QuotationPdf,
        version: int,
        digest: str,
        uploaded: list[str],
        *,
        attachment_id: UUID | None = None,
    ) -> QuotationAttachment:
        key = f"quotations/{quotation.id}/v{version}/{uuid4().hex}.pdf"
        uploaded.append(key)
        await _settle(self._storage_call(lambda: self._put_pdf(key, pdf)))
        attachment = QuotationAttachment(
            id=attachment_id or uuid4(),
            quotation_id=quotation.id,
            version=version,
            storage_path=key,
            original_name=pdf.name,
            mime_type=PDF,
            size_bytes=pdf.size_bytes,
            sha256=pdf.digest,
            uploaded_by_id=actor.id,
            upload_request_digest=digest,
        )
        self.session.add(attachment)
        await self.session.flush()
        await self._audit(
            actor,
            quotation,
            "attachment_uploaded",
            attachment_id=str(attachment.id),
            attachment_version=version,
        )
        return attachment

    def _put_pdf(self, key: str, pdf: QuotationPdf) -> None:
        client = minio_client(self.settings)
        bucket = self.settings.minio_bucket
        if self.settings.app_env.lower() in {"development", "local", "test"}:
            if not client.bucket_exists(bucket):
                try:
                    client.make_bucket(bucket)
                except S3Error as error:
                    if error.code != "BucketAlreadyOwnedByYou":
                        raise
        pdf.stream.seek(0)
        client.put_object(
            bucket,
            key,
            pdf.stream,
            length=pdf.size_bytes,
            content_type=PDF,
            part_size=5 * 1024 * 1024,
            num_parallel_uploads=1,
        )

    async def _storage_call[T](self, operation: Callable[[], T]) -> T:
        try:
            return await asyncio.to_thread(operation)
        except Exception:
            raise AppException(
                "Quotation file storage is temporarily unavailable.",
                status_code=503,
                error_code="QUOTATION_STORAGE_UNAVAILABLE",
            ) from None

    async def _audit(
        self, actor: User, quotation: Quotation, event: str, **metadata: object
    ) -> None:
        await AuditService(self.session).record(
            action=f"quotations.{event}",
            entity_type="quotations",
            entity_id=quotation.id,
            user_id=actor.id,
            context_payload={"revision": quotation.record_revision, **metadata},
        )

    async def _discard_staged(self, keys: list[str]) -> None:
        for key in keys:
            async with AsyncSessionLocal() as check:
                referenced = await check.scalar(
                    select(QuotationAttachment.id).where(QuotationAttachment.storage_path == key)
                )
            if referenced is None:
                await discard_new_uploads(
                    minio_upload_client(self.settings), self.settings.minio_bucket, [key]
                )

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[list[str]]:
        uploaded: list[str] = []
        try:
            yield uploaded
        except BaseException as error:
            try:
                await self.session.rollback()
                if uploaded:
                    await _settle(self._discard_staged(uploaded))
            except Exception as cleanup_error:
                logger.warning(
                    "quotation_cleanup_unverified", error_type=type(cleanup_error).__name__
                )
            if isinstance(error, IntegrityError):
                cause: BaseException | None = error.orig
                while cause is not None:
                    if getattr(cause, "constraint_name", None) == QUOTATION_NUMBER_INDEX:
                        raise BusinessRuleException(
                            "That quotation number is already in use.",
                            error_code="QUOTATION_NUMBER_EXISTS",
                        ) from None
                    cause = cause.__cause__
            if isinstance(error, SQLAlchemyError):
                # SQLAlchemy exception strings can include bound quotation data.
                logger.error("quotation_database_error", error_type=type(error).__name__)
                raise AppException(
                    "The quotation request could not be completed.",
                    status_code=500,
                    error_code="QUOTATION_DATABASE_ERROR",
                ) from None
            raise
