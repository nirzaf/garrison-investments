import asyncio
import base64
import csv
import json
import posixpath
import re
import tempfile
import zipfile
import zlib
from array import array
from collections.abc import Callable, Iterator
from datetime import date, datetime
from decimal import Decimal
from functools import partial
from hashlib import sha256
from io import BytesIO, TextIOWrapper
from pathlib import Path
from typing import IO, Any
from uuid import UUID
from weakref import WeakKeyDictionary
from xml.etree import ElementTree

from cryptography.fernet import Fernet, InvalidToken
from fastapi import UploadFile
from sqlalchemy import String, any_, literal, select
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.config import get_settings
from app.models.boq_item import BoqItem
from app.models.document import Document
from app.models.idempotency_record import IdempotencyRecord
from app.models.import_batch import ImportBatch
from app.models.inventory import InventoryItem, InventoryMovement, StorageLocation
from app.models.project import Project
from app.models.supplier import Supplier
from app.models.task_outbox import TaskOutbox
from app.models.user import User
from app.repositories.user_repository import UserRepository, is_super_admin_only_account
from app.schemas.imports import ImportErrorItem, ImportPreviewResponse, ImportRunResponse
from app.schemas.inventory import InventoryItemCreateRequest, MovementCreateRequest
from app.services.audit_service import AuditService
from app.services.idempotency import resolve_or_reserve
from app.services.import_validation import ImportRow, normalize_import_row
from app.services.inventory_service import InventoryService
from app.services.storage_service import settle_storage_operation
from app.utils.exceptions import AppException, NotFoundException
from app.utils.permissions import (
    COMPANY_RESOURCE_ROLES,
    PERMISSION_DOCUMENTS_MANAGE,
    PERMISSION_INVENTORY_MANAGE,
    PERMISSION_PROJECTS_MANAGE,
    PERMISSION_SUPPLIERS_MANAGE,
    PERMISSION_USERS_MANAGE,
    can_assign_user_role,
    ensure_permission,
    validate_role,
)
from app.utils.security import hash_password

XLSX_NAMESPACE = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
XLSX_RELATIONSHIP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XLSX_ROW_TAG = f"{{{XLSX_NAMESPACE['x']}}}row"
XLSX_CELL_TAG = f"{{{XLSX_NAMESPACE['x']}}}c"
XLSX_SI_TAG = f"{{{XLSX_NAMESPACE['x']}}}si"
XLSX_T_TAG = f"{{{XLSX_NAMESPACE['x']}}}t"
MAX_IMPORT_FILE_BYTES = 30 * 1024 * 1024
MAX_IMPORT_ROWS = 50_000
MAX_IMPORT_CELL_BYTES = 64 * 1024
MAX_IMPORT_RETAINED_ERRORS = 1_000
IMPORT_BATCH_SIZE = 500
IMPORT_READ_CHUNK_BYTES = 1024 * 1024
MAX_CONCURRENT_IMPORT_PARSERS = 2
MAX_XLSX_ENTRIES = 1_000
MAX_XLSX_EXPANDED_BYTES = 200 * 1024 * 1024
MAX_XLSX_COLUMNS = 16_384
MAX_XLSX_CELLS = 1_000_000
IMPORT_SUBMISSION_ROUTE = "imports.submit"
_parser_semaphores: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
    WeakKeyDictionary()
)


def import_parser_semaphore() -> asyncio.Semaphore:
    """Return the import parser concurrency limiter owned by the active event loop."""
    loop = asyncio.get_running_loop()
    semaphore = _parser_semaphores.get(loop)
    if semaphore is None:
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_IMPORT_PARSERS)
        _parser_semaphores[loop] = semaphore
    return semaphore


async def run_import_parser_operation[T](operation: Callable[[], T]) -> T:
    """Run blocking import parsing off the event loop under a bounded parser permit."""
    async with import_parser_semaphore():
        return await settle_storage_operation(asyncio.to_thread(operation))


def _import_too_large(
    message: str = "The spreadsheet exceeds the import size limit.",
) -> AppException:
    return AppException(message, status_code=413, error_code="IMPORT_FILE_TOO_LARGE")


def _bounded_zlib_decompress(compressed: bytes) -> bytes:
    decompressor = zlib.decompressobj()
    chunk = decompressor.decompress(compressed, MAX_IMPORT_FILE_BYTES + 1)
    if len(chunk) > MAX_IMPORT_FILE_BYTES or decompressor.unconsumed_tail:
        raise ValueError("Compressed import payload exceeds the maximum allowed size.")
    tail = decompressor.flush()
    if not decompressor.eof or len(chunk) + len(tail) > MAX_IMPORT_FILE_BYTES:
        raise ValueError("Compressed import payload is truncated or oversized.")
    return chunk + tail if tail else chunk


async def spool_upload_file(
    file: UploadFile, *, max_bytes: int = MAX_IMPORT_FILE_BYTES
) -> tuple[tempfile.SpooledTemporaryFile[bytes], int, str]:
    """Stream an UploadFile in 1 MiB chunks into a disk-backed spool, enforcing byte limits."""
    spool: tempfile.SpooledTemporaryFile[bytes] = tempfile.SpooledTemporaryFile(
        max_size=IMPORT_READ_CHUNK_BYTES, mode="w+b"
    )
    total = 0
    digest = sha256()
    try:
        while True:
            chunk = await file.read(IMPORT_READ_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise _import_too_large("The uploaded import exceeds the 30 MiB limit.")
            digest.update(chunk)
            spool.write(chunk)
        spool.seek(0)
        return spool, total, digest.hexdigest()
    except BaseException:
        spool.close()
        raise


def spool_path_file(
    path: Path, *, max_bytes: int = MAX_IMPORT_FILE_BYTES
) -> tuple[tempfile.SpooledTemporaryFile[bytes], int, str]:
    """Stream a local file into a 1 MiB-threshold spool, enforcing byte limits before full load."""
    file_size = path.stat().st_size
    if file_size > max_bytes:
        raise _import_too_large("The import file exceeds the 30 MiB limit.")
    spool: tempfile.SpooledTemporaryFile[bytes] = tempfile.SpooledTemporaryFile(
        max_size=IMPORT_READ_CHUNK_BYTES, mode="w+b"
    )
    total = 0
    digest = sha256()
    try:
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(IMPORT_READ_CHUNK_BYTES)
                if not chunk:
                    break
                total += len(chunk)
                if total > max_bytes:
                    raise _import_too_large("The import file exceeds the 30 MiB limit.")
                digest.update(chunk)
                spool.write(chunk)
        spool.seek(0)
        return spool, total, digest.hexdigest()
    except BaseException:
        spool.close()
        raise


IMPORT_OUTBOX_ENVELOPE_PREFIX = "v2:"


def import_outbox_dedupe_key(batch_id: UUID) -> str:
    return f"import-batch:{batch_id}"


def _derive_import_key_entry(seed: str) -> tuple[str, Fernet]:
    digest = sha256(f"garrisons-import-outbox-key-v2:{seed}".encode()).digest()
    key_id = sha256(b"key-id:" + digest).hexdigest()[:16]
    return key_id, Fernet(base64.urlsafe_b64encode(digest))


def _legacy_import_outbox_fernet(seed: str) -> Fernet:
    derived = base64.urlsafe_b64encode(sha256(seed.encode("utf-8")).digest())
    return Fernet(derived)


def _fallback_import_outbox_seed() -> str:
    settings = get_settings()
    if settings.hr_encryption_key is not None and settings.hr_encryption_key.get_secret_value():
        return settings.hr_encryption_key.get_secret_value()
    if settings.backup_encryption_password:
        return settings.backup_encryption_password
    return f"{settings.database_url}:{settings.minio_root_password}:garrisons-import-outbox-v1"


def _configured_previous_import_seeds() -> list[str]:
    settings = get_settings()
    raw = (
        settings.import_outbox_previous_encryption_keys.get_secret_value()
        if settings.import_outbox_previous_encryption_keys is not None
        else ""
    )
    return [part.strip() for part in raw.split(",") if part.strip()]


def _primary_import_key_entry() -> tuple[str, Fernet]:
    settings = get_settings()
    if (
        settings.import_outbox_encryption_key is not None
        and settings.import_outbox_encryption_key.get_secret_value().strip()
    ):
        seed = settings.import_outbox_encryption_key.get_secret_value().strip()
    else:
        seed = _fallback_import_outbox_seed()
    return _derive_import_key_entry(seed)


def _import_outbox_keyring() -> dict[str, Fernet]:
    primary_id, primary_fernet = _primary_import_key_entry()
    ring: dict[str, Fernet] = {primary_id: primary_fernet}
    for seed in _configured_previous_import_seeds():
        key_id, fernet = _derive_import_key_entry(seed)
        ring.setdefault(key_id, fernet)
    return ring


def encrypt_import_payload_with_key_id(content: bytes) -> tuple[str, str]:
    compressed = zlib.compress(content, level=6)
    key_id, fernet = _primary_import_key_entry()
    token = fernet.encrypt(compressed).decode("ascii")
    return f"{IMPORT_OUTBOX_ENVELOPE_PREFIX}{key_id}:{token}", key_id


def encrypt_import_payload(content: bytes) -> str:
    ciphertext, _ = encrypt_import_payload_with_key_id(content)
    return ciphertext


def parse_import_payload_key_id(token: str) -> str | None:
    if not token.startswith(IMPORT_OUTBOX_ENVELOPE_PREFIX):
        return None
    remainder = token[len(IMPORT_OUTBOX_ENVELOPE_PREFIX) :]
    key_id, sep, raw = remainder.partition(":")
    if not sep or not key_id or not raw:
        raise InvalidToken("Malformed versioned import payload envelope.")
    return key_id


def decrypt_import_payload(token: str, *, expected_key_id: str | None = None) -> bytes:
    if token.startswith(IMPORT_OUTBOX_ENVELOPE_PREFIX):
        key_id = parse_import_payload_key_id(token)
        assert key_id is not None
        if expected_key_id is not None and expected_key_id != key_id:
            raise InvalidToken("Import payload key version mismatch.")
        raw_token = token[len(IMPORT_OUTBOX_ENVELOPE_PREFIX) + len(key_id) + 1 :]
        fernet = _import_outbox_keyring().get(key_id)
        if fernet is None:
            raise InvalidToken("Import outbox encryption key version is unavailable.")
        compressed = fernet.decrypt(raw_token.encode("ascii"))
        return _bounded_zlib_decompress(compressed)

    if expected_key_id is not None:
        raise InvalidToken("Legacy unversioned payload cannot match a versioned key identifier.")
    legacy_candidates = [
        _legacy_import_outbox_fernet(_fallback_import_outbox_seed()),
        *(_legacy_import_outbox_fernet(seed) for seed in _configured_previous_import_seeds()),
    ]
    for candidate in legacy_candidates:
        try:
            compressed = candidate.decrypt(token.encode("ascii"))
            return _bounded_zlib_decompress(compressed)
        except InvalidToken:
            continue
    raise InvalidToken("Unable to decrypt legacy import payload.")


__all__ = [
    "IMPORT_BATCH_SIZE",
    "ImportService",
    "MAX_IMPORT_CELL_BYTES",
    "MAX_IMPORT_FILE_BYTES",
    "MAX_IMPORT_RETAINED_ERRORS",
    "MAX_IMPORT_ROWS",
    "TEMPLATE_COLUMNS",
    "InvalidToken",
    "decrypt_import_payload",
    "encrypt_import_payload",
    "encrypt_import_payload_with_key_id",
    "import_outbox_dedupe_key",
    "import_parser_semaphore",
    "parse_import_payload_key_id",
    "run_import_parser_operation",
    "spool_path_file",
    "spool_upload_file",
]

TEMPLATE_COLUMNS = {
    "users": [
        "email",
        "full_name",
        "role",
        "employee_code",
        "phone",
        "designation",
        "temporary_password",
    ],
    "projects": [
        "code",
        "name",
        "location",
        "scope_of_work",
        "status",
        "budget_amount",
        "start_date",
        "target_end_date",
        "client_name",
        "contract_number",
    ],
    "suppliers": [
        "name",
        "category",
        "rating",
        "payment_terms",
        "contact_person",
        "phone",
        "email",
        "address",
        "tax_registration_number",
        "tds_certificate_number",
        "tds_expiry_date",
        "compliance_status",
    ],
    "materials": [
        "name",
        "item_code",
        "category",
        "item_type",
        "unit",
        "minimum_stock",
        "reorder_level",
        "unit_cost",
        "supplier_name",
    ],
    "documents": ["title", "document_type", "project_code", "revision", "description", "file_name"],
    "boq": [
        "project_code",
        "item_code",
        "description",
        "discipline",
        "phase",
        "unit",
        "planned_quantity",
        "unit_rate",
    ],
    "opening_stock": ["item_code", "location_code", "quantity", "notes"],
}


class ImportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditService(session)

    def template_path(self, template_type: str, actor: User) -> Path:
        self._ensure_template(template_type)
        self.ensure_template_access(actor, template_type)
        return (
            Path(__file__).resolve().parents[3]
            / "docs"
            / "import_templates"
            / f"{template_type}.csv"
        )

    async def preview(
        self, template_type: str, content: bytes | IO[bytes], actor: User
    ) -> ImportPreviewResponse:
        # Preview is read-only. A row lock held until request teardown can block the
        # separate request-audit transaction on the users foreign key. The actual
        # import path repeats this check under a lock before it writes anything.
        actor = await self._lock_and_validate_actor(actor, lock=False)
        self.ensure_template_access(actor, template_type)
        self._ensure_template(template_type)
        actor_role = actor.role
        stream, close_stream, size_bytes, _ = self._prepare_binary_source(content)
        if size_bytes > MAX_IMPORT_FILE_BYTES:
            if close_stream:
                stream.close()
            raise _import_too_large("The spreadsheet exceeds the import size limit.")
        prepared_spool: tempfile.SpooledTemporaryFile[bytes] = tempfile.SpooledTemporaryFile(
            max_size=IMPORT_READ_CHUNK_BYTES, mode="w+b"
        )
        try:
            prep = await run_import_parser_operation(
                partial(
                    self._prepare_stream_sync,
                    template_type,
                    stream,
                    actor_role,
                    prepared_spool,
                )
            )
            errors = list(prep["errors"])
            total_error_count = int(prep["total_error_count"])
            if total_error_count == 0 and prep["row_count"] > 0:
                ref_errors, ref_total = await self._validate_references_streaming(
                    template_type,
                    prepared_spool,
                    prep["distinct_refs"],
                    lock=False,
                )
                errors = ref_errors
                total_error_count = ref_total
            return ImportPreviewResponse(
                template_type=template_type,
                row_count=prep["row_count"],
                errors=errors,
                valid=total_error_count == 0,
                total_error_count=total_error_count,
                errors_truncated=total_error_count > len(errors),
            )
        finally:
            prepared_spool.close()
            if close_stream:
                stream.close()

    async def run_import(
        self,
        *,
        template_type: str,
        file_name: str,
        content: bytes | IO[bytes],
        actor: User,
        batch_id: UUID | None = None,
        idempotency_key: str | None = None,
        content_sha256: str | None = None,
    ) -> ImportRunResponse:
        # User imports and interactive account changes share the same lock as
        # the one-time role cutover. Acquire it before locking the actor row so
        # all user-writing paths use the same lock order.
        if template_type == "users":
            await UserRepository(self.session).lock_access_management()
        actor = await self._lock_and_validate_actor(actor)
        self.ensure_template_access(actor, template_type)
        self._ensure_template(template_type)
        actor_role = actor.role
        stream, close_stream, size_bytes, digest = self._prepare_binary_source(
            content, precomputed_sha256=content_sha256
        )
        if size_bytes > MAX_IMPORT_FILE_BYTES:
            if close_stream:
                stream.close()
            raise _import_too_large("The spreadsheet exceeds the import size limit.")

        prepared_spool: tempfile.SpooledTemporaryFile[bytes] = tempfile.SpooledTemporaryFile(
            max_size=IMPORT_READ_CHUNK_BYTES, mode="w+b"
        )
        try:
            submission = None
            if batch_id is None:
                submission = await self._reserve_submission(
                    template_type,
                    file_name,
                    b"",
                    actor.id,
                    idempotency_key,
                    content_sha256=digest,
                )
                if submission is not None and submission.resource_id is not None:
                    replay = await self._get_submitted_batch(submission.resource_id)
                    # Release the actor row lock before request-audit middleware writes
                    # its separate event with a foreign key to this user.
                    await self.session.commit()
                    return self._batch_response(replay)
                batch = ImportBatch(
                    template_type=template_type,
                    file_name=file_name,
                    created_by=actor.id,
                )
            else:
                # The completed marker and imported rows commit together. A second
                # delivery waits here until it can see the first delivery's result.
                existing_batch = await self.session.get(
                    ImportBatch, batch_id, with_for_update=True, populate_existing=True
                )
                if existing_batch is None or existing_batch.deleted_at is not None:
                    raise NotFoundException("Import batch")
                if (
                    existing_batch.created_by != actor.id
                    or existing_batch.template_type != template_type
                ):
                    raise NotFoundException("Import batch")
                batch = existing_batch
                if batch.status == "completed":
                    await self.session.commit()
                    return self._batch_response(batch)
                if batch.status not in {"queued", "processing"}:
                    raise AppException(
                        "Queued import is no longer eligible for processing.",
                        status_code=409,
                        error_code="IMPORT_BATCH_NOT_ELIGIBLE",
                    )

            prep = await run_import_parser_operation(
                partial(
                    self._prepare_stream_sync,
                    template_type,
                    stream,
                    actor_role,
                    prepared_spool,
                )
            )
            errors = list(prep["errors"])
            total_error_count = int(prep["total_error_count"])
            resolved_refs: dict[str, dict[str, UUID]] = {}
            if total_error_count == 0 and prep["row_count"] > 0:
                ref_errors, ref_total, resolved_refs = (
                    await self._validate_and_resolve_references_streaming(
                        template_type,
                        prepared_spool,
                        prep["distinct_refs"],
                        lock=True,
                    )
                )
                errors = ref_errors
                total_error_count = ref_total

            batch.status = "failed" if total_error_count else "completed"
            batch.row_count = prep["row_count"]
            batch.error_count = total_error_count
            batch.summary = {
                "errors": [error.model_dump() for error in errors],
                "total_error_count": total_error_count,
                "errors_truncated": total_error_count > len(errors),
            }
            if batch_id is None:
                self.session.add(batch)
            await self.session.flush()
            try:
                if total_error_count == 0:
                    created = await self._import_prepared_batches(
                        template_type,
                        prepared_spool,
                        resolved_refs,
                        actor,
                        batch.id,
                    )
                    batch.summary = {
                        "created": created,
                        "skipped": prep["row_count"] - created,
                        "total_error_count": 0,
                        "errors_truncated": False,
                    }
                await self.audit.record(
                    action="imports.run",
                    user_id=actor.id,
                    entity_type="import_batches",
                    entity_id=batch.id,
                    new_values={
                        "template_type": template_type,
                        "row_count": prep["row_count"],
                        "error_count": total_error_count,
                    },
                )
                if submission is not None:
                    submission.resource_type = "import_batch"
                    submission.resource_id = batch.id
                await self.session.commit()
            except Exception:
                await self.session.rollback()
                raise
            return self._batch_response(batch)
        finally:
            prepared_spool.close()
            if close_stream:
                stream.close()

    async def queue_import(
        self,
        *,
        template_type: str,
        file_name: str,
        content: bytes | IO[bytes],
        actor: User,
        idempotency_key: str | None,
        content_sha256: str | None = None,
    ) -> ImportRunResponse:
        actor = await self._lock_and_validate_actor(actor)
        self.ensure_template_access(actor, template_type)
        self._ensure_template(template_type)
        stream, close_stream, size_bytes, digest = self._prepare_binary_source(
            content, precomputed_sha256=content_sha256
        )
        try:
            if size_bytes > MAX_IMPORT_FILE_BYTES:
                raise _import_too_large("The spreadsheet exceeds the import size limit.")
            submission = await self._reserve_submission(
                template_type,
                file_name,
                b"",
                actor.id,
                idempotency_key,
                content_sha256=digest,
            )
            if submission is not None and submission.resource_id is not None:
                replay = await self._get_submitted_batch(submission.resource_id)
                await self.session.commit()
                return self._batch_response(replay)
            if isinstance(content, (bytes, bytearray)):
                raw_bytes = bytes(content)
            else:
                stream.seek(0)
                raw_bytes = stream.read(MAX_IMPORT_FILE_BYTES + 1)
                if len(raw_bytes) > MAX_IMPORT_FILE_BYTES:
                    raise _import_too_large("The spreadsheet exceeds the import size limit.")
            batch = ImportBatch(
                template_type=template_type,
                file_name=file_name,
                created_by=actor.id,
                status="queued",
                row_count=0,
                error_count=0,
                summary={},
            )
            self.session.add(batch)
            await self.session.flush()
            safe_file_name = Path(file_name or "import.csv").name[:255] or "import.csv"
            ciphertext, key_id = encrypt_import_payload_with_key_id(raw_bytes)
            self.session.add(
                TaskOutbox(
                    dedupe_key=import_outbox_dedupe_key(batch.id),
                    task_name="run_import_async",
                    args_json=[str(batch.id), str(actor.id)],
                    kwargs_json={
                        "template_type": template_type,
                        "file_name": safe_file_name,
                        "content_sha256": digest,
                        "content_key_id": key_id,
                        "content_ciphertext": ciphertext,
                    },
                    status="pending",
                )
            )
            if submission is not None:
                submission.resource_type = "import_batch"
                submission.resource_id = batch.id
            await self.session.commit()
            return self._batch_response(batch)
        finally:
            if close_stream:
                stream.close()

    async def _reserve_submission(
        self,
        template_type: str,
        file_name: str,
        content: bytes,
        user_id: UUID,
        key: str | None,
        *,
        content_sha256: str | None = None,
    ) -> IdempotencyRecord | None:
        if key is None:
            return None
        file_digest = content_sha256 or sha256(content).hexdigest()
        fingerprint = sha256(f"{template_type}\0{file_name}\0{file_digest}".encode()).hexdigest()
        await resolve_or_reserve(
            self.session, key=key, user_id=user_id, route=IMPORT_SUBMISSION_ROUTE
        )
        record = await self.session.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.key == key,
                IdempotencyRecord.user_id == user_id,
                IdempotencyRecord.route == IMPORT_SUBMISSION_ROUTE,
            )
        )
        assert record is not None
        if record.resource_id is None:
            record.request_fingerprint = fingerprint
        elif record.request_fingerprint != fingerprint:
            raise AppException(
                "This import key was used for a different file or template.",
                status_code=409,
                error_code="IMPORT_REPLAY_CONFLICT",
            )
        return record

    async def _get_submitted_batch(self, batch_id: UUID) -> ImportBatch:
        batch = await self.session.get(ImportBatch, batch_id)
        if batch is None or batch.deleted_at is not None:
            raise NotFoundException("Import batch")
        return batch

    @staticmethod
    def _batch_response(batch: ImportBatch) -> ImportRunResponse:
        return ImportRunResponse(
            batch_id=batch.id,
            template_type=batch.template_type,
            file_name=batch.file_name,
            status=batch.status,
            row_count=batch.row_count,
            error_count=batch.error_count,
            summary=batch.summary or {},
        )

    async def _import_rows(
        self,
        template_type: str,
        rows: list[ImportRow],
        actor: User,
        batch_id: UUID,
        *,
        row_offset: int = 0,
    ) -> int:
        if template_type == "users":
            return await self._import_users(rows, actor)
        if template_type == "projects":
            return await self._import_projects(rows, actor)
        if template_type == "suppliers":
            return await self._import_suppliers(rows)
        if template_type == "materials":
            return await self._import_materials(rows)
        if template_type == "documents":
            return await self._import_documents(rows, actor)
        if template_type == "boq":
            return await self._import_boq(rows)
        if template_type == "opening_stock":
            return await self._import_opening_stock(rows, actor, batch_id, row_offset=row_offset)
        raise AppException("Unknown import template.", status_code=404, error_code="IMPORT_UNKNOWN")

    async def _import_users(self, rows: list[ImportRow], actor: User) -> int:
        created = 0
        for row in rows:
            role = validate_role(row["role"])
            if not can_assign_user_role(actor.role, role):
                raise AppException(
                    "Your role cannot assign one or more requested user roles.",
                    status_code=403,
                    error_code="USER_ROLE_ASSIGNMENT_FORBIDDEN",
                )
            email = row["email"].strip().lower()
            if is_super_admin_only_account(email):
                continue
            existing = await self.session.scalar(
                select(User).where(User.email == email, User.deleted_at.is_(None))
            )
            if existing:
                continue
            self.session.add(
                User(
                    email=email,
                    full_name=row["full_name"].strip(),
                    role=role,
                    employee_code=row["employee_code"].strip(),
                    phone=row["phone"].strip(),
                    designation=row.get("designation") or None,
                    password_hash=hash_password(row["temporary_password"]),
                    must_change_password=True,
                )
            )
            created += 1
        return created

    async def _import_projects(self, rows: list[ImportRow], actor: User) -> int:
        created = 0
        for row in rows:
            inserted = await self.session.scalar(
                insert(Project)
                .values(
                    code=row["code"].strip(),
                    name=row["name"].strip(),
                    location=row.get("location") or None,
                    description=row.get("scope_of_work") or None,
                    scope_of_work=row["scope_of_work"],
                    status=row["status"],
                    budget_amount=row["budget_amount"],
                    start_date=row["start_date"],
                    target_end_date=row["target_end_date"],
                    client_name=row.get("client_name") or None,
                    contract_number=row.get("contract_number") or None,
                    created_by=actor.id,
                )
                .on_conflict_do_nothing(
                    index_elements=[Project.code], index_where=Project.deleted_at.is_(None)
                )
                .returning(Project.id)
            )
            created += int(inserted is not None)
        return created

    async def _import_suppliers(self, rows: list[ImportRow]) -> int:
        created = 0
        for row in rows:
            existing = await self.session.scalar(
                select(Supplier).where(
                    Supplier.tax_registration_number == row["tax_registration_number"],
                    Supplier.deleted_at.is_(None),
                )
            )
            if existing:
                continue
            self.session.add(
                Supplier(
                    name=row["name"],
                    category=row["category"],
                    rating=row["rating"],
                    payment_terms=row["payment_terms"],
                    contact_person=row["contact_person"],
                    phone=row["phone"],
                    email=row["email"],
                    address=row["address"],
                    tax_registration_number=row["tax_registration_number"],
                    tds_certificate_number=row.get("tds_certificate_number") or None,
                    tds_expiry_date=row["tds_expiry_date"],
                    compliance_status=row["compliance_status"],
                )
            )
            created += 1
        return created

    async def _import_materials(self, rows: list[ImportRow]) -> int:
        created = 0
        for row in rows:
            item_code = row["item_code"].strip()
            existing = await self.session.scalar(
                select(InventoryItem).where(
                    InventoryItem.item_code == item_code,
                    InventoryItem.deleted_at.is_(None),
                )
            )
            if existing:
                continue
            item = InventoryItemCreateRequest.model_validate(row)
            self.session.add(InventoryItem(**item.model_dump()))
            created += 1
        return created

    async def _import_documents(self, rows: list[ImportRow], actor: User) -> int:
        created = 0
        for row in rows:
            project_id = row["project_code_id"]
            existing = await self.session.scalar(
                select(Document).where(
                    Document.title == row["title"],
                    Document.project_id == project_id,
                    Document.deleted_at.is_(None),
                )
            )
            if existing:
                continue
            self.session.add(
                Document(
                    title=row["title"],
                    document_type=row["document_type"],
                    project_id=project_id,
                    status="pending_approval",
                    active_version=None,
                    metadata_json={
                        "revision": row["revision"],
                        "description": row.get("description"),
                        "file_name": row.get("file_name"),
                    },
                    uploaded_by=actor.id,
                )
            )
            created += 1
        return created

    async def _import_boq(self, rows: list[ImportRow]) -> int:
        created = 0
        for row in rows:
            project_id = row["project_code_id"]
            item_code = row["item_code"].strip()
            existing = await self.session.scalar(
                select(BoqItem).where(
                    BoqItem.project_id == project_id,
                    BoqItem.item_code == item_code,
                    BoqItem.deleted_at.is_(None),
                )
            )
            if existing:
                continue
            planned_quantity = row["planned_quantity"]
            unit_rate = row["unit_rate"]
            self.session.add(
                BoqItem(
                    project_id=project_id,
                    item_code=item_code,
                    description=row["description"],
                    discipline=row.get("discipline") or None,
                    phase=row.get("phase") or None,
                    unit=row["unit"],
                    planned_quantity=planned_quantity,
                    unit_rate=unit_rate,
                    planned_amount=row["planned_amount"],
                )
            )
            created += 1
        return created

    async def _import_opening_stock(
        self, rows: list[ImportRow], actor: User, batch_id: UUID, *, row_offset: int = 0
    ) -> int:
        created = 0
        inventory = InventoryService(self.session)
        # run_import holds the batch lock through commit, so the recorded rows
        # cannot change between this read and applying the remaining rows.
        applied_rows = set(
            await self.session.scalars(
                select(InventoryMovement.import_row_index).where(
                    InventoryMovement.import_batch_id == batch_id
                )
            )
        )
        for index, row in enumerate(rows):
            row_index = row_offset + index
            if row_index in applied_rows:
                continue
            await inventory.create_movement(
                MovementCreateRequest(
                    item_id=row["item_code_id"],
                    movement_type="receive",
                    quantity=row["quantity"],
                    to_location_id=row["location_code_id"],
                    notes=row.get("notes") or "Opening stock import",
                ),
                actor,
                commit=False,
                import_row=(batch_id, row_index),
            )
            created += 1
        return created

    @staticmethod
    def _prepare_binary_source(
        content: bytes | IO[bytes], *, precomputed_sha256: str | None = None
    ) -> tuple[IO[bytes], bool, int, str]:
        if isinstance(content, (bytes, bytearray)):
            raw = bytes(content)
            digest = precomputed_sha256 or sha256(raw).hexdigest()
            return BytesIO(raw), True, len(raw), digest
        content.seek(0)
        total = 0
        hasher = None if precomputed_sha256 else sha256()
        while True:
            chunk = content.read(IMPORT_READ_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_IMPORT_FILE_BYTES:
                raise _import_too_large("The spreadsheet exceeds the import size limit.")
            if hasher is not None:
                hasher.update(chunk)
        content.seek(0)
        digest = precomputed_sha256 or (hasher.hexdigest() if hasher is not None else "")
        return content, False, total, digest

    @staticmethod
    def _encode_prepared_value(value: Any) -> Any:
        if isinstance(value, Decimal):
            return {"__t__": "Decimal", "v": str(value)}
        if isinstance(value, datetime):
            return {"__t__": "datetime", "v": value.isoformat()}
        if isinstance(value, date):
            return {"__t__": "date", "v": value.isoformat()}
        if isinstance(value, UUID):
            return {"__t__": "UUID", "v": str(value)}
        if isinstance(value, dict):
            return {k: ImportService._encode_prepared_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [ImportService._encode_prepared_value(item) for item in value]
        return value

    @staticmethod
    def _decode_prepared_value(value: Any) -> Any:
        if isinstance(value, dict):
            tag = value.get("__t__")
            raw = value.get("v")
            if len(value) == 2 and isinstance(tag, str) and isinstance(raw, str):
                if tag == "Decimal":
                    return Decimal(raw)
                if tag == "datetime":
                    return datetime.fromisoformat(raw)
                if tag == "date":
                    return date.fromisoformat(raw)
                if tag == "UUID":
                    return UUID(raw)
            return {k: ImportService._decode_prepared_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [ImportService._decode_prepared_value(item) for item in value]
        return value

    def _encode_prepared_row(self, row: ImportRow) -> bytes:
        encoded = json.dumps(
            self._encode_prepared_value(row),
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        return encoded.encode("utf-8") + b"\n"

    def _decode_prepared_row(self, line: bytes) -> ImportRow:
        decoded = self._decode_prepared_value(json.loads(line.decode("utf-8")))
        assert isinstance(decoded, dict)
        return decoded

    @staticmethod
    def _check_cell_bytes(value: str) -> None:
        if len(value.encode("utf-8")) > MAX_IMPORT_CELL_BYTES:
            raise _import_too_large("An import cell exceeds the 64 KiB limit.")

    def _prepare_stream_sync(
        self,
        template_type: str,
        stream: IO[bytes],
        actor_role: str,
        prepared_spool: IO[bytes],
    ) -> dict[str, Any]:
        columns = TEMPLATE_COLUMNS[template_type]
        ref_fields = self._reference_field_names(template_type)
        distinct_refs: dict[str, set[str]] = {field: set() for field in ref_fields}
        errors: list[ImportErrorItem] = []
        total_error_count = 0
        row_count = 0
        seen_headers: list[str] | None = None

        def record_error(item: ImportErrorItem) -> None:
            nonlocal total_error_count
            total_error_count += 1
            if len(errors) < MAX_IMPORT_RETAINED_ERRORS:
                errors.append(item)

        prepared_spool.seek(0)
        for row_index, raw, headers in self._iter_rows_with_headers(template_type, stream):
            if seen_headers is None:
                seen_headers = headers
                for column in columns:
                    if column not in headers:
                        record_error(
                            ImportErrorItem(row=1, field=column, message="Required column missing.")
                        )
            row_count += 1
            normalized_row, issues = normalize_import_row(template_type, row_index, raw, columns)
            for issue in issues:
                record_error(issue)
            if template_type == "users" and not issues:
                if not can_assign_user_role(actor_role, normalized_row["role"]):
                    record_error(
                        ImportErrorItem(
                            row=row_index,
                            field="role",
                            message="Your role cannot assign this role.",
                        )
                    )
            if total_error_count == 0:
                for field in ref_fields:
                    val = normalized_row.get(field)
                    if isinstance(val, str):
                        distinct_refs[field].add(val)
                prepared_spool.write(self._encode_prepared_row(normalized_row))

        if row_count == 0:
            for column in columns:
                record_error(
                    ImportErrorItem(row=1, field=column, message="Required column missing.")
                )
        prepared_spool.seek(0)
        return {
            "row_count": row_count,
            "errors": errors,
            "total_error_count": total_error_count,
            "distinct_refs": distinct_refs,
        }

    def _parse(self, template_type: str, content: bytes) -> list[dict[str, str]]:
        self._ensure_template(template_type)
        if len(content) > MAX_IMPORT_FILE_BYTES:
            raise _import_too_large("The spreadsheet exceeds the import size limit.")
        return [row for _, row, _ in self._iter_rows_with_headers(template_type, BytesIO(content))]

    def _iter_rows_with_headers(
        self, template_type: str, stream: IO[bytes]
    ) -> Iterator[tuple[int, dict[str, str], list[str]]]:
        self._ensure_template(template_type)
        stream.seek(0)
        magic = stream.read(2)
        stream.seek(0)
        if magic == b"PK":
            yield from self._iter_xlsx_rows(stream)
            return
        yield from self._iter_csv_rows(stream)

    def _iter_csv_rows(
        self, stream: IO[bytes]
    ) -> Iterator[tuple[int, dict[str, str], list[str]]]:
        stream.seek(0)
        wrapper = TextIOWrapper(stream, encoding="utf-8-sig", newline="")
        try:
            reader = csv.DictReader(wrapper, strict=True)
            headers = list(reader.fieldnames or [])
            if len(headers) > MAX_XLSX_COLUMNS:
                raise _import_too_large()
            for header in headers:
                self._check_cell_bytes(header)
            if len(headers) != len(set(headers)):
                raise csv.Error("Duplicate CSV headers")
            cells_read = len(headers)
            if cells_read > MAX_XLSX_CELLS:
                raise _import_too_large()
            data_rows = 0
            for row_number, row in enumerate(reader, start=2):
                if None in row or any(value is None for value in row.values()):
                    raise csv.Error("Malformed CSV")
                data_rows += 1
                if data_rows > MAX_IMPORT_ROWS:
                    raise _import_too_large("The import exceeds the 50,000-row limit.")
                cells_read += max(1, len(headers))
                if cells_read > MAX_XLSX_CELLS:
                    raise _import_too_large()
                for value in row.values():
                    self._check_cell_bytes(value)
                yield row_number, row, headers
        except (UnicodeDecodeError, csv.Error) as error:
            raise AppException(
                "Upload a well-formed UTF-8 CSV file.",
                status_code=422,
                error_code="IMPORT_INVALID_CSV",
            ) from error
        finally:
            try:
                wrapper.detach()
            except ValueError:
                pass

    def _parse_xlsx(self, content: bytes) -> list[dict[str, str]]:
        return [row for _, row, _ in self._iter_xlsx_rows(BytesIO(content))]

    def _iter_xlsx_rows(
        self, stream: IO[bytes]
    ) -> Iterator[tuple[int, dict[str, str], list[str]]]:
        class _ExpandedBudget:
            def __init__(self, limit: int) -> None:
                self.remaining = limit

            def consume(self, count: int) -> None:
                self.remaining -= count
                if self.remaining < 0:
                    raise _import_too_large()

        class _BoundedMemberReader:
            def __init__(self, inner: IO[bytes], budget: _ExpandedBudget) -> None:
                self._inner = inner
                self._budget = budget

            def read(self, size: int = -1) -> bytes:
                data = self._inner.read(size)
                if data:
                    self._budget.consume(len(data))
                return data

        class _DiskSharedStrings:
            def __init__(self) -> None:
                self._spool: tempfile.SpooledTemporaryFile[bytes] = (
                    tempfile.SpooledTemporaryFile(max_size=IMPORT_READ_CHUNK_BYTES, mode="w+b")
                )
                self._offsets = array("Q", [0])
                self._pos = 0

            def append(self, text: str) -> None:
                encoded = text.encode("utf-8")
                if len(encoded) > MAX_IMPORT_CELL_BYTES:
                    raise _import_too_large("An import cell exceeds the 64 KiB limit.")
                self._spool.write(encoded)
                self._pos += len(encoded)
                self._offsets.append(self._pos)

            def get(self, index: int) -> str:
                if 0 <= index < len(self._offsets) - 1:
                    start = self._offsets[index]
                    length = self._offsets[index + 1] - start
                    self._spool.seek(start)
                    return self._spool.read(length).decode("utf-8")
                raise AppException(
                    "The spreadsheet contains an invalid shared string reference.",
                    status_code=422,
                    error_code="IMPORT_SHARED_STRING_INVALID",
                )

            def close(self) -> None:
                self._spool.close()

        def read_member_bytes(
            archive: zipfile.ZipFile, name: str, budget: _ExpandedBudget
        ) -> bytes:
            chunks: list[bytes] = []
            with archive.open(name, "r") as raw_member:
                bounded = _BoundedMemberReader(raw_member, budget)
                while True:
                    chunk = bounded.read(65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
            return b"".join(chunks)

        budget = _ExpandedBudget(MAX_XLSX_EXPANDED_BYTES)
        shared_strings = _DiskSharedStrings()
        try:
            with zipfile.ZipFile(stream) as archive:
                entries = archive.infolist()
                if (
                    len(entries) > MAX_XLSX_ENTRIES
                    or sum(entry.file_size for entry in entries) > MAX_XLSX_EXPANDED_BYTES
                ):
                    raise _import_too_large()

                names = set(archive.namelist())
                if "xl/sharedStrings.xml" in names:
                    with archive.open("xl/sharedStrings.xml", "r") as ss_raw:
                        bounded_ss = _BoundedMemberReader(ss_raw, budget)
                        for _event, elem in ElementTree.iterparse(bounded_ss, events=("end",)):
                            if elem.tag == XLSX_SI_TAG:
                                shared_strings.append(
                                    "".join(
                                        t.text or "" for t in elem.iterfind(f".//{XLSX_T_TAG}")
                                    )
                                )
                                elem.clear()

                sheet_name = self._xlsx_sheet_path_bounded(
                    archive, names, partial(read_member_bytes, archive, budget=budget)
                )
                cells_read = 0
                headers: list[str] | None = None
                data_rows = 0
                with archive.open(sheet_name, "r") as sheet_raw:
                    bounded_sheet = _BoundedMemberReader(sheet_raw, budget)
                    for _event, elem in ElementTree.iterparse(bounded_sheet, events=("end",)):
                        if elem.tag != XLSX_ROW_TAG:
                            continue
                        values: list[str] = []
                        for cell in elem.iterfind(XLSX_CELL_TAG):
                            column_index = self._xlsx_column_index(cell.attrib.get("r", ""))
                            if column_index >= MAX_XLSX_COLUMNS:
                                raise _import_too_large()
                            values.extend([""] * max(0, column_index - len(values)))
                            val = self._xlsx_cell_value_from_store(cell, shared_strings)
                            self._check_cell_bytes(val)
                            values.append(val)
                        cells_read += max(1, len(values))
                        if cells_read > MAX_XLSX_CELLS:
                            raise _import_too_large()
                        elem.clear()

                        if headers is None:
                            if len(values) != len(set(values)):
                                raise AppException(
                                    "Upload a well-formed spreadsheet.",
                                    status_code=422,
                                    error_code="IMPORT_INVALID_XLSX",
                                )
                            headers = values
                            continue
                        if len(values) > len(headers):
                            raise AppException(
                                "Upload a well-formed spreadsheet.",
                                status_code=422,
                                error_code="IMPORT_INVALID_XLSX",
                            )
                        data_rows += 1
                        if data_rows > MAX_IMPORT_ROWS:
                            raise _import_too_large("The import exceeds the 50,000-row limit.")
                        row_dict = {
                            header: values[index] if index < len(values) else ""
                            for index, header in enumerate(headers)
                        }
                        yield data_rows + 1, row_dict, headers
        except (
            zipfile.BadZipFile,
            zipfile.LargeZipFile,
            zlib.error,
            ElementTree.ParseError,
            NotImplementedError,
            RuntimeError,
            UnicodeDecodeError,
        ) as exc:
            raise AppException(
                "The spreadsheet could not be read.",
                status_code=422,
                error_code="IMPORT_INVALID_XLSX",
            ) from exc
        finally:
            shared_strings.close()

    @staticmethod
    def _xlsx_too_large() -> AppException:
        return _import_too_large()

    @staticmethod
    def _xlsx_sheet_path_bounded(
        archive: zipfile.ZipFile, names: set[str], read_member: Any
    ) -> str:
        workbook_path = "xl/workbook.xml"
        relationships_path = "xl/_rels/workbook.xml.rels"
        if workbook_path not in names and relationships_path not in names:
            if "xl/worksheets/sheet1.xml" in names:
                return "xl/worksheets/sheet1.xml"
        elif workbook_path in names and relationships_path in names:
            workbook = ElementTree.fromstring(read_member(name=workbook_path))
            relationships = ElementTree.fromstring(read_member(name=relationships_path))
            targets = {
                relationship.get("Id"): relationship.get("Target", "")
                for relationship in relationships
                if relationship.get("TargetMode") != "External"
                and relationship.get("Type", "").endswith("/worksheet")
            }
            for sheet in workbook.iterfind("x:sheets/x:sheet", XLSX_NAMESPACE):
                target = targets.get(sheet.get(f"{{{XLSX_RELATIONSHIP_NS}}}id"))
                if not target:
                    continue
                path = posixpath.normpath(
                    target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target)
                )
                if path.startswith("xl/") and path in names:
                    return path
                break
        raise AppException(
            "The spreadsheet has no readable worksheet.",
            status_code=422,
            error_code="IMPORT_SHEET_NOT_FOUND",
        )

    @staticmethod
    def _xlsx_sheet_path(archive: zipfile.ZipFile) -> str:
        names = set(archive.namelist())
        return ImportService._xlsx_sheet_path_bounded(
            archive, names, lambda *, name: archive.read(name)
        )

    @staticmethod
    def _xlsx_cell_value(cell: ElementTree.Element, shared_strings: list[str]) -> str:
        class _ListStore:
            def get(self, idx: int) -> str:
                if 0 <= idx < len(shared_strings):
                    return shared_strings[idx]
                raise AppException(
                    "The spreadsheet contains an invalid shared string reference.",
                    status_code=422,
                    error_code="IMPORT_SHARED_STRING_INVALID",
                )

        return ImportService._xlsx_cell_value_from_store(cell, _ListStore())

    @staticmethod
    def _xlsx_cell_value_from_store(cell: ElementTree.Element, shared_strings: Any) -> str:
        if cell.get("t") == "inlineStr":
            return "".join(text.text or "" for text in cell.iterfind(".//x:t", XLSX_NAMESPACE))
        value = cell.findtext("x:v", default="", namespaces=XLSX_NAMESPACE)
        if cell.get("t") != "s" or not value:
            return value
        try:
            index = int(value)
        except ValueError:
            raise AppException(
                "The spreadsheet contains an invalid shared string reference.",
                status_code=422,
                error_code="IMPORT_SHARED_STRING_INVALID",
            ) from None
        return str(shared_strings.get(index))

    def _xlsx_column_index(self, cell_reference: str) -> int:
        match = re.match(r"([A-Z]+)", cell_reference)
        if not match:
            return 0
        index = 0
        for character in match.group(1):
            index = index * 26 + ord(character) - ord("A") + 1
            if index > MAX_XLSX_COLUMNS:
                return MAX_XLSX_COLUMNS
        return index - 1

    @staticmethod
    def _reference_specs(
        template_type: str,
    ) -> list[
        tuple[
            str,
            type[Supplier] | type[StorageLocation] | type[InventoryItem] | type[Project],
            InstrumentedAttribute,
        ]
    ]:
        type ReferenceModel = (
            type[Supplier] | type[StorageLocation] | type[InventoryItem] | type[Project]
        )
        references: dict[str, list[tuple[str, ReferenceModel, InstrumentedAttribute]]] = {
            "materials": [("supplier_name", Supplier, Supplier.name)],
            "documents": [("project_code", Project, Project.code)],
            "boq": [("project_code", Project, Project.code)],
            "opening_stock": [
                ("item_code", InventoryItem, InventoryItem.item_code),
                ("location_code", StorageLocation, StorageLocation.code),
            ],
        }
        return references.get(template_type, [])

    @classmethod
    def _reference_field_names(cls, template_type: str) -> list[str]:
        return [field for field, _, _ in cls._reference_specs(template_type)]

    async def _validate_references_streaming(
        self,
        template_type: str,
        prepared_spool: IO[bytes],
        distinct_refs: dict[str, set[str]],
        *,
        lock: bool = False,
    ) -> tuple[list[ImportErrorItem], int]:
        errors, total, _ = await self._validate_and_resolve_references_streaming(
            template_type, prepared_spool, distinct_refs, lock=lock
        )
        return errors, total

    async def _validate_and_resolve_references_streaming(
        self,
        template_type: str,
        prepared_spool: IO[bytes],
        distinct_refs: dict[str, set[str]],
        *,
        lock: bool = False,
    ) -> tuple[list[ImportErrorItem], int, dict[str, dict[str, UUID]]]:
        specs = self._reference_specs(template_type)
        resolved: dict[str, dict[str, UUID]] = {}
        bad_values_by_field: dict[str, dict[str, str]] = {}
        for field, model, column in specs:
            values = sorted(distinct_refs.get(field, set()))
            matches: dict[str, list[tuple[UUID, bool]]] = {}
            eligible = (
                model.is_active if model is Supplier or model is StorageLocation else literal(True)
            )
            for start in range(0, len(values), 2_000):
                chunk_vals = values[start : start + 2_000]
                query = select(column, model.id, eligible).where(
                    column == any_(literal(chunk_vals, type_=ARRAY(String))),
                    model.deleted_at.is_(None),
                )
                if lock:
                    query = query.order_by(model.id).with_for_update(read=True)
                for value, identifier, active in await self.session.execute(query):
                    matches.setdefault(value, []).append((identifier, active))
            field_resolved: dict[str, UUID] = {}
            field_bad: dict[str, str] = {}
            for val in values:
                options = matches.get(val, [])
                if len(options) == 1 and options[0][1]:
                    field_resolved[val] = options[0][0]
                else:
                    field_bad[val] = (
                        "Referenced record is ambiguous."
                        if len(options) > 1
                        else "Referenced record is inactive."
                        if options
                        else "Referenced record not found."
                    )
            resolved[field] = field_resolved
            if field_bad:
                bad_values_by_field[field] = field_bad

        errors: list[ImportErrorItem] = []
        total_errors = 0
        if bad_values_by_field:
            for field, _, _ in specs:
                field_failures = bad_values_by_field.get(field)
                if not field_failures:
                    continue
                prepared_spool.seek(0)
                for index, line in enumerate(prepared_spool, start=2):
                    row = self._decode_prepared_row(line)
                    msg = field_failures.get(row[field])
                    if msg is not None:
                        total_errors += 1
                        if len(errors) < MAX_IMPORT_RETAINED_ERRORS:
                            errors.append(ImportErrorItem(row=index, field=field, message=msg))
        prepared_spool.seek(0)
        return errors, total_errors, resolved

    async def _import_prepared_batches(
        self,
        template_type: str,
        prepared_spool: IO[bytes],
        resolved_refs: dict[str, dict[str, UUID]],
        actor: User,
        batch_id: UUID,
    ) -> int:
        specs = self._reference_specs(template_type)
        ref_key_map = [
            (field, "supplier_id" if field == "supplier_name" else f"{field}_id")
            for field, _, _ in specs
        ]
        prepared_spool.seek(0)
        created = 0
        offset = 0
        batch: list[ImportRow] = []
        for line in prepared_spool:
            row = self._decode_prepared_row(line)
            for field, target_key in ref_key_map:
                row[target_key] = resolved_refs[field][row[field]]
            batch.append(row)
            if len(batch) >= IMPORT_BATCH_SIZE:
                created += await self._import_rows(
                    template_type, batch, actor, batch_id, row_offset=offset
                )
                await self.session.flush()
                offset += len(batch)
                batch.clear()
        if batch:
            created += await self._import_rows(
                template_type, batch, actor, batch_id, row_offset=offset
            )
            await self.session.flush()
        return created

    async def _validate_for_import(
        self, template_type: str, rows: list[dict[str, str]], actor: User,
        *, normalized: list[ImportRow] | None = None,
    ) -> list[ImportErrorItem]:
        canonical, errors = self._normalize_rows(template_type, rows)
        if template_type == "users" and not errors:
            errors.extend(
                ImportErrorItem(
                    row=index, field="role", message="Your role cannot assign this role."
                )
                for index, row in enumerate(canonical, start=2)
                if not can_assign_user_role(actor.role, row["role"])
            )
        if not errors:
            errors = await self._validate_references(
                template_type, canonical, lock=normalized is not None
            )
        if normalized is not None and not errors:
            normalized.extend(canonical)
        return errors

    @staticmethod
    def ensure_template_access(actor: User, template_type: str) -> None:
        permission_by_template = {
            "users": PERMISSION_USERS_MANAGE,
            "suppliers": PERMISSION_SUPPLIERS_MANAGE,
            "materials": PERMISSION_INVENTORY_MANAGE,
            "opening_stock": PERMISSION_INVENTORY_MANAGE,
            "documents": PERMISSION_DOCUMENTS_MANAGE,
            "projects": PERMISSION_PROJECTS_MANAGE,
            "boq": PERMISSION_PROJECTS_MANAGE,
        }
        permission = permission_by_template.get(template_type)
        if permission is None:
            raise AppException(
                "Unknown import template.", status_code=404, error_code="IMPORT_UNKNOWN"
            )
        ensure_permission(actor, permission)
        # Inventory managers import inventory files only, whatever else their role can edit.
        if permission != PERMISSION_INVENTORY_MANAGE:
            ensure_permission(actor, PERMISSION_USERS_MANAGE)
        # New project and priced BOQ imports require company resource and financial scope.
        # The source permission matrix does not grant financial reads to project managers.
        if template_type in {"projects", "boq"} and actor.role not in COMPANY_RESOURCE_ROLES:
            raise AppException(
                "Project and priced BOQ imports are restricted to directors.",
                status_code=403,
                error_code="IMPORT_SCOPE_FORBIDDEN",
            )

    async def _lock_and_validate_actor(self, actor: User, *, lock: bool = True) -> User:
        query = select(User).where(User.id == actor.id, User.deleted_at.is_(None))
        if lock:
            query = query.with_for_update()
        current_actor = await self.session.scalar(query.execution_options(populate_existing=True))
        if (
            current_actor is None
            or not current_actor.is_active
            or current_actor.access_revision != actor.access_revision
        ):
            raise AppException(
                "Import access changed. Reload your session before continuing.",
                status_code=403,
                error_code="IMPORT_ACTOR_ACCESS_REVOKED",
            )
        return current_actor

    def _validate_rows(
        self, template_type: str, rows: list[dict[str, str]]
    ) -> list[ImportErrorItem]:
        return self._normalize_rows(template_type, rows)[1]

    def _normalize_rows(
        self, template_type: str, rows: list[dict[str, str]]
    ) -> tuple[list[ImportRow], list[ImportErrorItem]]:
        columns = TEMPLATE_COLUMNS[template_type]
        errors = [
            ImportErrorItem(row=1, field=column, message="Required column missing.")
            for column in columns if not rows or column not in rows[0]
        ]
        normalized = []
        for index, raw in enumerate(rows, start=2):
            row, issues = normalize_import_row(template_type, index, raw, columns)
            normalized.append(row)
            errors.extend(issues)
        return normalized, errors

    async def _validate_references(
        self, template_type: str, rows: list[ImportRow], *, lock: bool = False
    ) -> list[ImportErrorItem]:
        type ReferenceModel = (
            type[Supplier] | type[StorageLocation] | type[InventoryItem] | type[Project]
        )
        references: dict[str, list[tuple[str, ReferenceModel, InstrumentedAttribute]]] = {
            "materials": [("supplier_name", Supplier, Supplier.name)],
            "documents": [("project_code", Project, Project.code)],
            "boq": [("project_code", Project, Project.code)],
            "opening_stock": [
                ("item_code", InventoryItem, InventoryItem.item_code),
                ("location_code", StorageLocation, StorageLocation.code),
            ],
        }
        errors: list[ImportErrorItem] = []
        for field, model, column in references.get(template_type, []):
            values = sorted({row[field] for row in rows})
            eligible = (
                model.is_active if model is Supplier or model is StorageLocation else literal(True)
            )
            query = select(column, model.id, eligible).where(
                column == any_(literal(values, type_=ARRAY(String))), model.deleted_at.is_(None)
            )
            if lock:
                query = query.order_by(model.id).with_for_update(read=True)
            matches: dict[str, list[tuple[UUID, bool]]] = {}
            for value, identifier, active in await self.session.execute(query):
                matches.setdefault(value, []).append((identifier, active))
            for index, row in enumerate(rows, start=2):
                options = matches.get(row[field], [])
                if len(options) == 1 and options[0][1]:
                    key = "supplier_id" if field == "supplier_name" else f"{field}_id"
                    row[key] = options[0][0]
                else:
                    errors.append(ImportErrorItem(
                        row=index, field=field,
                        message="Referenced record is ambiguous." if len(options) > 1
                        else "Referenced record is inactive." if options
                        else "Referenced record not found.",
                    ))
        return errors

    def _ensure_template(self, template_type: str) -> None:
        if template_type not in TEMPLATE_COLUMNS:
            raise AppException(
                "Unknown import template.", status_code=404, error_code="IMPORT_UNKNOWN"
            )
