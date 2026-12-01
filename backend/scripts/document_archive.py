"""Run a private Document Library archive pilot from a restricted operator host."""

from __future__ import annotations

import argparse
import asyncio
import fcntl
import json
import os
import pwd
import re
import stat
import sys
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import get_settings
from app.services.document_archive import (
    ARCHIVE_POLICY_REQUIRED,
    ARCHIVE_RECLAIM_NOT_AUTHORIZED,
    ArchiveApproval,
    ArchiveError,
    ArchiveHoldRegister,
    ArchiveInput,
    ArchiveOperator,
    ArchivePlan,
    ArchivePolicy,
    age_cutoff,
    archive_digest,
    archive_failure_code,
    authorize_archive_plan,
    canonical_archive_bytes,
)
from app.services.sharepoint_graph import GraphArchiveClient
from app.services.storage_service import minio_upload_client, run_storage_operation
from app.utils.secret_files import read_private_secret_file
from scripts.backup_set import require_disposable_bucket, require_disposable_database

INPUT_LIMIT = 2 * 1024 * 1024
SOURCE_SHA_PATTERN = r"^[0-9a-f]{40}$"
SAFE_OUTPUT_NAME = r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,119}$"


class ArchiveRuntime(ArchiveInput):
    source_release_sha: str = Field(pattern=SOURCE_SHA_PATTERN)
    policy_file: str
    hold_register_file: str
    approval_public_key_file: str
    receipt_private_key_file: str
    graph_client_id: UUID
    graph_secret_file: str
    graph_allowed_hosts: tuple[str, ...] = Field(min_length=1, max_length=10)
    private_spool_directory: str


def _safe_absolute(path: Path) -> None:
    if not path.is_absolute() or ".." in path.parts or path.resolve() != path:
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)


def read_archive_input[T: BaseModel](path: Path, model: type[T], *, owner_uid: int) -> T:
    _safe_absolute(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as file:
        metadata = os.fstat(file.fileno())
        if (
            not stat.S_ISREG(metadata.st_mode)
            or stat.S_IMODE(metadata.st_mode) != 0o600
            or metadata.st_uid != owner_uid
            or metadata.st_size > INPUT_LIMIT
        ):
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        raw = file.read(INPUT_LIMIT + 1)
    if len(raw) > INPUT_LIMIT:
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
    return model.model_validate_json(raw)


def _check_owner(policy: ArchivePolicy, fixture: bool) -> None:
    if fixture:
        trusted_uid = os.getuid()
    else:
        # Install the launcher's fixed command with sudo, env_reset and NOSETENV.
        # An arbitrary --actor argument cannot assert a named records operator.
        if os.geteuid() != 0:
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        trusted_uid = int(os.environ.get("SUDO_UID", "-1"))
    if trusted_uid != policy.operator_uid or pwd.getpwuid(trusted_uid).pw_name != policy.operator:
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)


def _private_key(path: str, owner_uid: int, setting: str) -> bytes:
    location = Path(path)
    _safe_absolute(location)
    value = bytes.fromhex(
        read_private_secret_file(
            path, setting_name=setting, expected_owner=owner_uid, exact_mode=0o600
        )
    )
    if len(value) != 32:
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
    return value


@contextmanager
def _open_spool(path: Path, owner_uid: int) -> Iterator[int]:
    _safe_absolute(path)
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        metadata = os.fstat(fd)
        if stat.S_IMODE(metadata.st_mode) != 0o700 or metadata.st_uid != owner_uid:
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        # All pilot operations share the same approved spool directory.
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


@contextmanager
def _private_output(spool_fd: int, name: str):
    if name in {".", ".."} or "/" in name or "\\" in name:
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
    temporary = f".output-{uuid4().hex}"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open(temporary, flags, 0o600, dir_fd=spool_fd)
    try:
        with os.fdopen(fd, "wb") as file:
            yield file
            file.flush()
            os.fsync(file.fileno())
        # Atomic create-only publish. A concurrent/existing target stays intact.
        os.link(temporary, name, src_dir_fd=spool_fd, dst_dir_fd=spool_fd)
    finally:
        os.unlink(temporary, dir_fd=spool_fd)


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--disposable", action="store_true", help="Loopback inventory/plan only")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("inventory", "plan"):
        command = commands.add_parser(name)
        command.add_argument("--output", required=name == "plan")
        if name == "plan":
            command.add_argument("--retrieve-version", type=UUID)
    for name in ("copy", "reconcile", "retrieve"):
        command = commands.add_parser(name)
        command.add_argument("--plan", type=Path, required=True)
        command.add_argument("--approval", type=Path, required=True)
        if name == "retrieve":
            command.add_argument("--version", type=UUID, required=True)
    for name in ("reclaim-plan", "reclaim", "rehydrate"):
        commands.add_parser(name)
    return parser.parse_args(argv)


async def _operate(args: argparse.Namespace) -> int:
    if args.command in {"reclaim-plan", "reclaim", "rehydrate"}:
        raise ArchiveError(ARCHIVE_RECLAIM_NOT_AUTHORIZED)
    if args.config is None:
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)

    owner_uid = os.geteuid() if args.disposable else 0
    config = read_archive_input(args.config, ArchiveRuntime, owner_uid=owner_uid)

    def read_current_policy() -> tuple[ArchivePolicy, ArchiveHoldRegister]:
        if read_archive_input(args.config, ArchiveRuntime, owner_uid=owner_uid) != config:
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        return (
            read_archive_input(Path(config.policy_file), ArchivePolicy, owner_uid=owner_uid),
            read_archive_input(
                Path(config.hold_register_file), ArchiveHoldRegister, owner_uid=owner_uid
            ),
        )

    policy, holds = read_current_policy()
    _check_owner(policy, args.disposable)
    settings = get_settings()
    if (
        settings.app_env != policy.source_environment
        or settings.minio_bucket != policy.source_bucket
        or policy.source_release_sha != config.source_release_sha
        or policy.reclaim_enabled
    ):
        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
    if args.disposable:
        if args.command not in {"inventory", "plan"}:
            raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
        require_disposable_database(settings.database_url, None)
        require_disposable_bucket(settings.minio_endpoint, settings.minio_bucket, "portal-files")

    spool = Path(config.private_spool_directory)
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    try:
        with _open_spool(spool, owner_uid) as spool_fd:
            operator = ArchiveOperator(
                async_sessionmaker(engine, expire_on_commit=False),
                minio_upload_client(settings),
                policy,
                holds,
                spool,
                refresh_policy=read_current_policy,
            )
            now = datetime.now(UTC)
            if args.command == "inventory":
                result = await operator.inventory(now)
                summary = {
                    "counts": result.counts,
                    "estimated_bytes": result.bytes_by_reason,
                    "cutoff_utc": age_cutoff(now).isoformat(),
                    "policy_sha256": archive_digest(policy),
                    "actual_reclaimed_bytes": 0,
                }
                if args.output:
                    if not re.fullmatch(SAFE_OUTPUT_NAME, args.output):
                        raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
                    with _private_output(spool_fd, args.output) as file:
                        file.write(
                            json.dumps(
                                summary
                                | {
                                    "project_id": str(policy.project_id),
                                    "metadata_only_estimate": True,
                                },
                                sort_keys=True,
                            ).encode()
                            + b"\n"
                        )
                print(json.dumps(summary, sort_keys=True))
                return 0
            if args.command == "plan":
                if not re.fullmatch(SAFE_OUTPUT_NAME, args.output):
                    raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
                plan = (
                    await operator.plan_retrieval(now, args.retrieve_version)
                    if args.retrieve_version
                    else await operator.plan(now)
                )
                with _private_output(spool_fd, args.output) as file:
                    file.write(canonical_archive_bytes(plan) + b"\n")
                print(
                    json.dumps(
                        {
                            "plan_sha256": archive_digest(plan),
                            "version_count": len(plan.entries),
                            "total_bytes": plan.total_bytes,
                        }
                    )
                )
                return 0
            plan = read_archive_input(args.plan, ArchivePlan, owner_uid=owner_uid)
            approval = read_archive_input(args.approval, ArchiveApproval, owner_uid=owner_uid)
            approval_key = Ed25519PublicKey.from_public_bytes(
                _private_key(
                    config.approval_public_key_file, owner_uid, "ARCHIVE_APPROVAL_PUBLIC_KEY"
                )
            )
            receipt_key = Ed25519PrivateKey.from_private_bytes(
                _private_key(
                    config.receipt_private_key_file, owner_uid, "ARCHIVE_RECEIPT_PRIVATE_KEY"
                )
            )
            if receipt_key.public_key().public_bytes_raw() == approval_key.public_bytes_raw():
                raise ArchiveError(ARCHIVE_POLICY_REQUIRED)
            version_id = args.version if args.command == "retrieve" else None
            authorize_archive_plan(
                policy, holds, plan, approval, approval_key, now=now, version_id=version_id
            )
            with GraphArchiveClient(
                policy.destination,
                client_id=str(config.graph_client_id),
                client_secret_file=config.graph_secret_file,
                allowed_hosts=config.graph_allowed_hosts,
                max_bytes=policy.max_batch_bytes,
            ) as graph:
                await run_storage_operation(graph.check_destination)
                if version_id is not None:
                    item = next(row for row in plan.entries if row.version_id == version_id)
                    with _private_output(spool_fd, item.remote_name) as file:
                        await operator.retrieve_version(
                            graph, plan, item, approval, approval_key, receipt_key, file
                        )
                    print('{"retrieved": 1}')
                    return 0
                outcomes: Counter[str] = Counter()
                for item in plan.entries:
                    try:
                        outcome = await operator.copy_version(
                            graph,
                            plan,
                            item,
                            approval,
                            approval_key,
                            receipt_key,
                            reconcile=args.command == "reconcile",
                        )
                    except Exception as error:
                        outcomes[archive_failure_code(error)] += 1
                        outcomes["failed"] += 1
                    else:
                        outcomes[outcome] += 1
                print(json.dumps(dict(outcomes), sort_keys=True))
                return 1 if outcomes["failed"] else 0
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    try:
        return asyncio.run(_operate(_arguments(argv)))
    except Exception as error:
        print(archive_failure_code(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
