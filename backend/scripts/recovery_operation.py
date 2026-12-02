"""Use the existing recovery runner for sole-operator portal commands and offline recovery."""

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.database import AsyncSessionLocal
from app.models.support_admin_commands import (
    SupportAdminCommand,
    SupportAdminCommandEvent,
    SupportAdminCommandProof,
)
from app.models.support_cases import SupportOperatorGrant
from app.models.support_identity import SupportOperator, SupportSession
from app.models.support_registration import SupportBootstrap
from app.schemas.support_company_admin import RecoveryOperationCommand
from app.services.support_custody import _CUSTODY_LOCK
from app.services.support_identity import support_session_deadline
from app.services.support_recovery_sets import (
    RECOVERY_CLAIMED,
    RECOVERY_COMMAND,
    RecoveryCatalog,
    RecoveryDestination,
    RecoveryPoint,
    latest_operation,
    operation_claimed,
)
from app.utils.security import utc_now
from scripts.backup_set import (
    database_identity,
    fetch,
    key_settings,
    require_disposable_bucket,
    require_disposable_database,
    write_receipt,
)
from scripts.backup_set_contract import (
    BackupSetError,
    RecoveryPolicy,
    SharePointRecoveryDestinationIdentity,
    read_policy,
)
from scripts.backup_set_storage import complete_receipt, open_recovery_store


def sole_policy(path: Path) -> tuple[RecoveryPolicy, str]:
    policy, digest = read_policy(path)
    if policy.custody_mode != "single_operator" or not isinstance(
        policy.destination_identity, SharePointRecoveryDestinationIdentity
    ):
        raise BackupSetError("An approved sole-operator SharePoint recovery policy is required.")
    return policy, digest


def isolated_destination(policy: RecoveryPolicy) -> RecoveryDestination | None:
    app = os.getenv("RESTORE_DATABASE_URL")
    if app is None:
        return None
    grafana = os.getenv("RESTORE_GRAFANA_DATABASE_URL")
    endpoint = os.environ["RESTORE_OBJECT_ENDPOINT"]
    bucket = os.environ["RESTORE_OBJECT_BUCKET"]
    neon = policy.neon_restore
    if bool(grafana) != ("grafana_database" in policy.required_artifact_categories):
        raise BackupSetError("The isolated database targets must match the recovery scope.")
    require_disposable_database(
        app, None, neon=neon, database=neon.application_database if neon else None
    )
    if grafana:
        require_disposable_database(
            grafana, None, neon=neon, database=neon.grafana_database if neon else None
        )
    require_disposable_bucket(endpoint, bucket, "")
    urls = [url for url in (app, grafana) if url]
    if len({database_identity(url) for url in urls}) != len(urls):
        raise BackupSetError("The isolated application and Grafana databases must differ.")
    safe_databases = [make_url(url) for url in urls]
    target_id = os.getenv("RECOVERY_ISOLATED_TARGET_ID", "")
    binding = json.dumps(
        [[str(url) for url in safe_databases], endpoint, bucket, target_id], separators=(",", ":")
    )
    names = ", ".join(f"{url.host}:{url.port or 5432}/{url.database}" for url in safe_databases)
    return RecoveryDestination(
        sha256=hashlib.sha256(binding.encode()).hexdigest(),
        label=f"Isolated databases {names} · objects {endpoint}/{bucket}"
        + (f" · environment {target_id[:12]}" if target_id else ""),
    )


def refresh_catalog(policy_path: Path, output: Path) -> None:
    policy, digest = sole_policy(policy_path)
    destination = policy.destination_identity
    key_file, key_id = key_settings()
    points: list[RecoveryPoint] = []
    with open_recovery_store(policy, digest, timeout=60) as store:
        for key in store.complete_keys():
            try:
                receipt = complete_receipt(
                    store, key, policy, digest, key_file=key_file, key_id=key_id
                )
            except BackupSetError:
                # Ignore unauthenticated or differently scoped completion markers.
                continue
            points.append(
                RecoveryPoint(
                    backup_set_id=receipt.backup_set_id,
                    manifest_sha256=receipt.manifest_sha256,
                    snapshot_at=receipt.snapshot_at_utc,
                    published_at=receipt.remote_verified_at_utc,
                )
            )
            points = sorted(points, key=lambda point: point.snapshot_at, reverse=True)[:50]
    read = RecoveryCatalog(
        checked_at=utc_now(),
        publication=RecoveryDestination(
            sha256=digest, label=f"SharePoint Recovery Backups / {destination.prefix}"
        ),
        isolated_restore=isolated_destination(policy),
        points=points,
    )
    write_receipt(output, read.model_dump_json().encode())
    output.chmod(0o644)


async def claim(operator_id: UUID) -> tuple[UUID, RecoveryOperationCommand] | None:
    """Check the committed approval and live operator again at the host boundary."""
    async with AsyncSessionLocal.begin() as session:
        await session.execute(select(func.pg_advisory_xact_lock(_CUSTODY_LOCK)))
        pending = await latest_operation(session, operator_id)
        if pending is None:
            return None
        command = await session.get(
            SupportAdminCommand, pending.id, with_for_update=True, populate_existing=True
        )
        if (
            command is None
            or command.status != "delivery_pending"
            or await operation_claimed(session, command.id)
        ):
            return None
        now = utc_now()
        owner = await session.get(SupportBootstrap, 1)
        operator = await session.get(SupportOperator, operator_id)
        active = await session.get(SupportSession, command.session_id)
        grant = await session.get(SupportOperatorGrant, (operator_id, "backups.read"))
        proof = await session.scalar(
            select(SupportAdminCommandProof.id)
            .where(
                SupportAdminCommandProof.command_id == command.id,
                SupportAdminCommandProof.session_id == command.session_id,
                SupportAdminCommandProof.consumed_at.is_not(None),
            )
            .limit(1)
        )
        if (
            owner is None
            or owner.custody_mode != "single_owner"
            or owner.activated_at is None
            or owner.first_id != operator_id
            or operator is None
            or operator.status != "active"
            or operator.grant_epoch != command.operator_epoch
            or active is None
            or active.operator_id != operator_id
            or active.revoked_at is not None
            or active.grant_epoch != command.operator_epoch
            or support_session_deadline(active) <= now
            or command.authorization_mode != "single_owner"
            or command.expires_at <= now
            or grant is None
            or proof is None
        ):
            command.status = "delivery_failed"
            command.result_json = {"stage": "preflight", "failed": True}
            command.completed_at = now
            session.add(
                SupportAdminCommandEvent(
                    id=uuid4(),
                    command_id=command.id,
                    actor_id=command.operator_id,
                    event="delivery_updated",
                    request_id=str(command.id),
                    occurred_at=now,
                )
            )
            return None
        request = RecoveryOperationCommand.model_validate(
            {**command.payload_json["request"], "reason": command.reason}
        )
        session.add(
            SupportAdminCommandEvent(
                id=uuid4(),
                command_id=command.id,
                actor_id=command.operator_id,
                event=RECOVERY_CLAIMED,
                request_id=str(command.id),
                occurred_at=now,
            )
        )
        return command.id, request


async def finish(command_id: UUID, stage: str, failed: bool, *, request_id: str) -> None:
    async with AsyncSessionLocal.begin() as session:
        command = await session.get(SupportAdminCommand, command_id, with_for_update=True)
        if (
            command is None
            or command.command_kind != RECOVERY_COMMAND
            or command.status != "delivery_pending"
            or not await operation_claimed(session, command.id)
        ):
            raise BackupSetError("The claimed recovery command is unavailable.")
        command.status = "delivery_failed" if failed else "succeeded"
        command.result_json = {"stage": stage, "failed": failed}
        command.completed_at = utc_now()
        session.add(
            SupportAdminCommandEvent(
                id=uuid4(),
                command_id=command.id,
                actor_id=command.operator_id,
                event="delivery_updated",
                request_id=request_id,
                occurred_at=command.completed_at,
            )
        )


def restore_set(
    policy_path: Path,
    output: Path,
    set_id: str,
    manifest: str,
    expected_target: str | None,
) -> None:
    policy, digest = sole_policy(policy_path)
    target = isolated_destination(policy)
    if target is None or (expected_target is not None and target.sha256 != expected_target):
        raise BackupSetError("The exact approved isolated destination is unavailable or changed.")
    if expected_target is None:
        phrase = f"{set_id} -> {target.label}"
        print(f"Manifest {manifest}. Confirm by typing {phrase}")
        if input().strip() != phrase:
            raise BackupSetError("Restore confirmation did not match. Target is untouched.")
    output.mkdir(mode=0o700)
    with TemporaryDirectory(dir=output, prefix="verified-") as directory:
        source = Path(directory) / "set"
        fetch(set_id, (policy, digest), source, expected_manifest_sha256=manifest)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "scripts.backup_set",
                "restore",
                str(source),
                "--policy",
                str(policy_path),
                "--require-authenticated",
                "--configuration-destination",
                str(output / "configuration"),
                "--signed-receipt",
                str(output / "restore-drill.json"),
            ],
            check=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("policy", "catalog", "restore"):
        sub = commands.add_parser(command)
        sub.add_argument("--policy", required=True, type=Path)
        if command in {"catalog", "restore"}:
            sub.add_argument("--output", required=True, type=Path)
        if command == "restore":
            sub.add_argument("--set-id", required=True)
            sub.add_argument("--manifest-sha256", required=True)
            sub.add_argument("--target-sha256")
    commands.add_parser("claim").add_argument("operator", type=UUID)
    receipt = commands.add_parser("finish")
    receipt.add_argument("command_id", type=UUID)
    receipt.add_argument(
        "stage",
        choices=("preflight", "capture", "resume", "upload", "published", "restore", "verified"),
    )
    receipt.add_argument("--failed", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.command == "policy":
            print(sole_policy(args.policy)[1])
        elif args.command == "catalog":
            refresh_catalog(args.policy, args.output)
        elif args.command == "claim":
            result = asyncio.run(claim(args.operator))
            if result:
                command_id, request = result
                print(
                    command_id,
                    request.operation,
                    request.destination_sha256,
                    request.backup_set_id or "-",
                    request.manifest_sha256 or "-",
                )
        elif args.command == "finish":
            asyncio.run(
                finish(args.command_id, args.stage, args.failed, request_id=str(args.command_id))
            )
        else:
            restore_set(
                args.policy, args.output, args.set_id, args.manifest_sha256, args.target_sha256
            )
    except BackupSetError as exc:
        raise SystemExit(str(exc)) from None
    except Exception as exc:
        raise SystemExit(f"Recovery operation failed ({type(exc).__name__}).") from None


if __name__ == "__main__":
    main()
