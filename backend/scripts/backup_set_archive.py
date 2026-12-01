"""Verified cold-document inputs for self-contained authenticated backup sets."""

from __future__ import annotations

import hmac
import os
import shutil
import stat
from contextlib import ExitStack
from pathlib import Path
from time import monotonic
from typing import Literal
from uuid import UUID

from minio import Minio
from minio.error import S3Error
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.models.document import DocumentVersion
from app.models.document_archive import DocumentArchive
from app.utils.secret_files import read_private_secret_file
from scripts.backup_set_contract import HEX_SHA256, BackupSetError, RecoveryPolicy
from scripts.restore_dry_run import sha256_file

MAX_ARCHIVE_ROWS = 25_000
MAX_INVENTORY_BYTES = 64 * 1024 * 1024


class ColdVersion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_version_id: UUID
    source_bucket: str
    source_key: str
    source_size: int = Field(gt=0, strict=True)
    source_mime: Literal["application/pdf"]
    source_sha256: str = Field(pattern=HEX_SHA256)
    source_fingerprint: str = Field(pattern=HEX_SHA256)
    tenant_id: str
    site_id: str
    list_id: str
    drive_id: str
    parent_folder_id: str
    remote_name: str
    remote_item_id: str
    remote_etag: str
    policy_digest: str = Field(pattern=HEX_SHA256)
    receipt_digest: str = Field(pattern=HEX_SHA256)
    verified_at: AwareDatetime
    state: Literal["archived_only"]


INVENTORY = TypeAdapter(list[ColdVersion])
STAGE_MARKER = "staged-inventory.json"


class StagedInventory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_sha256: str = Field(pattern=HEX_SHA256)
    versions: list[ColdVersion] = Field(max_length=MAX_ARCHIVE_ROWS)


def write_stage_marker(directory: Path, inventory: list[ColdVersion], digest: str) -> None:
    payload = StagedInventory(policy_sha256=digest, versions=inventory).model_dump_json().encode()
    if len(payload) > MAX_INVENTORY_BYTES:
        raise BackupSetError("Cold document staging metadata exceeds its byte limit.")
    with (directory / STAGE_MARKER).open("xb") as marker:
        marker.write(payload)


def checked_stage(directory: Path, inventory: list[ColdVersion], digest: str) -> dict[str, Path]:
    def private_entry(path: Path, file_type: int) -> None:
        info = path.lstat()
        if (
            stat.S_IFMT(info.st_mode) != file_type
            or info.st_uid != os.geteuid()
            or info.st_mode & 0o077
        ):
            raise BackupSetError("Cold stage entries must be private and owner-controlled.")

    try:
        if not directory.is_absolute() or directory.resolve() != directory:
            raise BackupSetError("The cold document staging directory must be an exact path.")
        private_entry(directory, stat.S_IFDIR)
        marker = directory / STAGE_MARKER
        private_entry(marker, stat.S_IFREG)
        with marker.open("rb") as data:
            raw = data.read(MAX_INVENTORY_BYTES + 1)
        if len(raw) > MAX_INVENTORY_BYTES:
            raise BackupSetError("Cold document staging metadata exceeds its byte limit.")
        prepared = StagedInventory.model_validate_json(raw)
        if (
            not hmac.compare_digest(prepared.policy_sha256, digest)
            or prepared.versions != inventory
        ):
            raise BackupSetError("The cold document stage no longer matches the approved snapshot.")
        files = {}
        for item in inventory:
            path = directory / (item.document_version_id.hex + ".pdf")
            private_entry(path, stat.S_IFREG)
            files[item.source_key] = path
        return files
    except (OSError, ValueError):
        raise BackupSetError("A complete private cold document stage is required.") from None


async def cold_versions(connection: AsyncConnection) -> list[ColdVersion]:
    if not await connection.scalar(text("SELECT to_regclass('document_archive') IS NOT NULL")):
        return []
    fields = [getattr(DocumentArchive, field) for field in ColdVersion.model_fields]
    rows = (
        (
            await connection.execute(
                select(
                    *fields,
                    DocumentVersion.storage_path,
                    DocumentVersion.size_bytes,
                    DocumentVersion.mime_type,
                    DocumentVersion.deleted_at,
                    DocumentArchive.remote_size,
                    DocumentArchive.remote_sha256,
                )
                .join(DocumentVersion, DocumentVersion.id == DocumentArchive.document_version_id)
                .where(
                    DocumentArchive.state.in_(("archived_only", "reclaim_pending", "rehydrating"))
                )
                .order_by(DocumentArchive.document_version_id)
                .limit(MAX_ARCHIVE_ROWS + 1)
            )
        )
        .mappings()
        .all()
    )
    if len(rows) > MAX_ARCHIVE_ROWS:
        raise BackupSetError("The cold document inventory exceeds the capture limit.")
    inventory: list[ColdVersion] = []
    for row in rows:
        if (
            row.state != "archived_only"
            or row.deleted_at is not None
            or row.source_key != row.storage_path
            or row.source_size != row.size_bytes
            or row.source_size != row.remote_size
            or row.source_mime != row.mime_type
            or row.source_sha256 != row.remote_sha256
        ):
            raise BackupSetError("Cold document state is unresolved or differs from its receipt.")
        try:
            inventory.append(
                ColdVersion.model_validate(
                    {field: row[field] for field in ColdVersion.model_fields}
                )
            )
        except ValidationError:
            raise BackupSetError("Cold document receipt is incomplete or invalid.") from None
    if len({item.source_key for item in inventory}) != len(inventory):
        raise BackupSetError("Cold document source keys must be unique.")
    return inventory


class ArchiveReadConnection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    recovery_policy_sha256: str = Field(pattern=HEX_SHA256)
    client_id: str
    client_secret_file: str
    allowed_hosts: list[str] = Field(min_length=1, max_length=16)
    archive_policy_digests: list[str] = Field(min_length=1, max_length=25)
    tenant_id: str
    site_id: str
    list_id: str
    drive_id: str
    root_item_id: str
    maximum_stage_bytes: int = Field(gt=0)
    maximum_stage_seconds: int = Field(gt=0, le=3600)


def verify_staged(path: Path, item: ColdVersion) -> None:
    if path.stat().st_size != item.source_size or not hmac.compare_digest(
        sha256_file(path), item.source_sha256
    ):
        raise BackupSetError("Cold document SHA-256 or size differs from its verified receipt.")


def stage_cold_versions(
    inventory: list[ColdVersion],
    *,
    source: Minio,
    source_bucket: str,
    spool: Path,
    policy: RecoveryPolicy,
    policy_sha256: str,
) -> dict[str, Path]:
    from app.services.sharepoint_graph import GraphArchiveClient, SharePointDestination

    if not inventory:
        return {}
    try:
        raw = read_private_secret_file(
            os.environ.get("SHAREPOINT_ARCHIVE_READ_CONFIG_FILE", ""),
            setting_name="SHAREPOINT_ARCHIVE_READ_CONFIG",
            expected_owner=os.geteuid(),
            exact_mode=0o600,
        )
        config = ArchiveReadConnection.model_validate_json(raw)
        if not hmac.compare_digest(config.recovery_policy_sha256, policy_sha256):
            raise ValueError("Policy mismatch.")
    except (OSError, ValueError):
        raise BackupSetError(
            "Cold capture requires the approved archive read configuration."
        ) from None
    destination = SharePointDestination(
        tenant_id=config.tenant_id,
        site_id=config.site_id,
        list_id=config.list_id,
        drive_id=config.drive_id,
        root_item_id=config.root_item_id,
        purpose="archive",
    )
    target = policy.destination_identity
    if (
        getattr(target, "drive_id", None) == destination.drive_id
        or getattr(target, "list_id", None) == destination.list_id
    ):
        raise BackupSetError("Archive and recovery must use separate libraries.")
    approved = (
        destination.tenant_id,
        destination.site_id,
        destination.list_id,
        destination.drive_id,
        destination.root_item_id,
    )
    if any(
        item.source_bucket != source_bucket
        or (item.tenant_id, item.site_id, item.list_id, item.drive_id, item.parent_folder_id)
        != approved
        or item.policy_digest not in config.archive_policy_digests
        for item in inventory
    ):
        raise BackupSetError("Cold document identity is outside the approved archive scope.")
    total = sum(item.source_size for item in inventory)
    if (
        total > config.maximum_stage_bytes
        or shutil.disk_usage(spool).free < total + policy.minimum_spool_free_bytes
    ):
        raise BackupSetError("Cold document inventory exceeds its private staging byte budget.")

    deadline = monotonic() + config.maximum_stage_seconds
    with ExitStack() as resources:
        graph = None
        staged = {}
        for item in inventory:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise BackupSetError("Cold document staging exceeded its time budget.")
            path = spool / (item.document_version_id.hex + ".pdf")
            try:
                _stage_local_copy(source, source_bucket, item, path, deadline)
            except S3Error as error:
                if error.code not in {"NoSuchKey", "NoSuchObject"}:
                    raise
                if graph is None:
                    graph = resources.enter_context(
                        GraphArchiveClient(
                            destination,
                            client_id=config.client_id,
                            client_secret_file=config.client_secret_file,
                            allowed_hosts=config.allowed_hosts,
                            max_bytes=max(entry.source_size for entry in inventory),
                            deadline_seconds=min(remaining, 900),
                            expires_at=deadline,
                        )
                    )
                    graph.check_destination()
                remote = graph.lookup_by_name(item.remote_name)
                if (
                    remote is None
                    or remote.item_id != item.remote_item_id
                    or remote.etag != item.remote_etag
                ):
                    raise BackupSetError(
                        "Cold document remote identity differs from the receipt."
                    ) from None
                with path.open("xb") as output:
                    graph.read_verified(
                        remote,
                        output,
                        size=item.source_size,
                        sha256=item.source_sha256,
                        mime_type=item.source_mime,
                    )
            if monotonic() > deadline:
                raise BackupSetError("Cold document staging exceeded its time budget.")
            verify_staged(path, item)
            staged[item.source_key] = path
    return staged


def _stage_local_copy(
    source: Minio, bucket: str, item: ColdVersion, path: Path, deadline: float
) -> None:
    info = source.stat_object(bucket, item.source_key)
    if info.size != item.source_size or info.content_type != item.source_mime:
        raise BackupSetError("The retained cold document source has changed.")
    response = source.get_object(bucket, item.source_key, version_id=info.version_id)
    try:
        remaining = item.source_size
        with path.open("xb") as output:
            while block := response.read(min(1024 * 1024, remaining + 1)):
                remaining -= len(block)
                if remaining < 0 or monotonic() > deadline:
                    raise BackupSetError("Cold document read exceeded its capture budget.")
                output.write(block)
    finally:
        response.close()
        response.release_conn()
    if source.stat_object(bucket, item.source_key).etag != info.etag:
        raise BackupSetError("The retained cold document source changed during staging.")
