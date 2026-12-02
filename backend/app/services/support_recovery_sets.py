"""Portal boundary for the host recovery runner. No backup credentials enter this service."""

from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.support_admin_commands import SupportAdminCommand, SupportAdminCommandEvent
from app.schemas.support_company_admin import RecoveryOperationCommand
from app.services.support_admin_policy import SupportActorContext, can_run_recovery
from app.utils.exceptions import AppException
from app.utils.security import utc_now

RECOVERY_COMMAND = "recovery_operation"
RECOVERY_CLAIMED = "recovery_claimed"
SHA256 = r"^[0-9a-f]{64}$"
RecoveryStage = Literal[
    "queued", "preflight", "capture", "resume", "upload", "published", "restore", "verified"
]


class RecoveryPoint(BaseModel):
    backup_set_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    manifest_sha256: str = Field(pattern=SHA256)
    snapshot_at: AwareDatetime
    published_at: AwareDatetime


class RecoveryDestination(BaseModel):
    sha256: str = Field(pattern=SHA256)
    label: str = Field(min_length=1, max_length=500)


class RecoveryCatalog(BaseModel):
    model_config = ConfigDict(extra="forbid")

    checked_at: AwareDatetime
    publication: RecoveryDestination
    isolated_restore: RecoveryDestination | None = None
    points: list[RecoveryPoint] = Field(max_length=50)


class RecoveryProgress(BaseModel):
    command_id: UUID
    stage: RecoveryStage
    failed: bool = False
    updated_at: AwareDatetime


class RecoveryPortalRead(BaseModel):
    catalog: RecoveryCatalog | None
    progress: RecoveryProgress | None
    busy: bool


def recovery_operator(ctx: SupportActorContext) -> None:
    if not can_run_recovery(ctx):
        raise AppException(
            "Recovery operations require the designated sole operator.",
            status_code=403,
            error_code="SUPPORT_RECOVERY_OPERATOR_REQUIRED",
        )


def portal_directory() -> Path | None:
    configured = get_settings().support_recovery_portal_dir
    if configured and Path(configured).is_absolute():
        return Path(configured)
    return None


def _read_state(name: str) -> bytes:
    root = portal_directory()
    if root is None:
        return b""
    try:
        with (root / "status" / name).open("rb") as stream:
            return stream.read(65_537)
    except OSError:
        return b""


def recovery_catalog() -> RecoveryCatalog | None:
    try:
        raw = _read_state("catalog.json")
        return RecoveryCatalog.model_validate_json(raw) if len(raw) <= 65_536 else None
    except ValidationError:
        return None


def recovery_selection(
    ctx: SupportActorContext, payload: RecoveryOperationCommand
) -> tuple[RecoveryDestination, RecoveryPoint | None]:
    recovery_operator(ctx)
    catalog = recovery_catalog()
    target = None
    if catalog:
        target = catalog.isolated_restore if payload.operation == "restore" else catalog.publication
    if target is None or target.sha256 != payload.destination_sha256:
        raise AppException(
            "The approved recovery destination is unavailable or has changed.",
            status_code=409,
            error_code="SUPPORT_RECOVERY_DESTINATION_CHANGED",
        )
    point = None
    if payload.operation == "restore" and catalog:
        point = next(
            (
                row
                for row in catalog.points
                if row.backup_set_id == payload.backup_set_id
                and row.manifest_sha256 == payload.manifest_sha256
            ),
            None,
        )
        if point is None:
            raise AppException(
                "The verified restore point is unavailable or has changed.",
                status_code=409,
                error_code="SUPPORT_RECOVERY_POINT_CHANGED",
            )
    return target, point


async def latest_operation(
    session: AsyncSession,
    operator_id: UUID,
) -> SupportAdminCommand | None:
    active = and_(
        SupportAdminCommand.status == "delivery_pending",
        or_(
            select(SupportAdminCommandEvent.id)
            .where(
                SupportAdminCommandEvent.command_id == SupportAdminCommand.id,
                SupportAdminCommandEvent.event == RECOVERY_CLAIMED,
            )
            .exists(),
            SupportAdminCommand.expires_at > utc_now(),
        ),
    )
    return await session.scalar(
        select(SupportAdminCommand)
        .where(
            SupportAdminCommand.command_kind == RECOVERY_COMMAND,
            SupportAdminCommand.operator_id == operator_id,
            SupportAdminCommand.status.in_(("delivery_pending", "succeeded", "delivery_failed")),
        )
        .order_by(
            active.desc().nulls_last(),
            func.coalesce(SupportAdminCommand.completed_at, SupportAdminCommand.created_at).desc(),
            SupportAdminCommand.id.desc(),
        )
        .limit(1)
    )


async def operation_claimed(session: AsyncSession, command_id: UUID) -> bool:
    return bool(
        await session.scalar(
            select(SupportAdminCommandEvent.id)
            .where(
                SupportAdminCommandEvent.command_id == command_id,
                SupportAdminCommandEvent.event == RECOVERY_CLAIMED,
            )
            .limit(1)
        )
    )


async def operation_busy(session: AsyncSession, command: SupportAdminCommand) -> bool:
    return command.status == "delivery_pending" and (
        command.expires_at > utc_now() or await operation_claimed(session, command.id)
    )


async def read_recovery_portal(
    session: AsyncSession,
    ctx: SupportActorContext,
) -> RecoveryPortalRead:
    recovery_operator(ctx)
    command = await latest_operation(session, ctx.operator_id)
    progress = None
    busy = bool(command and await operation_busy(session, command))
    if command:
        try:
            progress = RecoveryProgress.model_validate_json(_read_state("progress.json"))
            if progress.command_id != command.id:
                progress = None
        except ValidationError:
            pass
        if progress is None or command.status != "delivery_pending" or not busy:
            progress = RecoveryProgress(
                command_id=command.id,
                stage=(command.result_json or {}).get("stage", "queued"),
                failed=not busy and command.status != "succeeded",
                updated_at=command.completed_at or command.created_at,
            )
    return RecoveryPortalRead(catalog=recovery_catalog(), progress=progress, busy=busy)


def wake_recovery_runner() -> bool:
    """Signal the installed runner after the passkey-confirmed command commits."""
    root = portal_directory()
    if root is None:
        return False
    try:
        with (root / "inbox" / "wake").open("xb"):
            pass
    except FileExistsError:
        return True
    except OSError:
        return False
    return True
