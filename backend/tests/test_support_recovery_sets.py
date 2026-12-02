from collections.abc import AsyncIterator
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import delete

from app.api.v1.support import CSRF_COOKIE
from app.config import Settings
from app.database import AsyncSessionLocal
from app.models.support_cases import SupportOperatorGrant
from app.models.support_registration import SupportBootstrap
from app.services.support_recovery_sets import (
    RecoveryCatalog,
    RecoveryDestination,
    RecoveryPoint,
)
from app.utils.security import utc_now
from scripts.recovery_operation import claim, finish
from tests.test_auth import skip_if_database_unavailable
from tests.test_support_company_admin import execute_planned_command, grant_capabilities
from tests.test_support_identity import API, client, options, seed_operator, sign
from tests.test_support_identity import enabled as enabled
from tests.test_support_identity import isolated_engine_pool as isolated_engine_pool

PATH = f"{API}/recovery/sets"
PLAN = f"{API}/company/commands/plan"


async def login(browser: httpx.AsyncClient, operator: tuple) -> None:
    proof = sign(await options(browser, operator[0]), *operator)
    assert (await browser.post(f"{API}/auth/verify", json=proof)).status_code == 200
    browser.headers["x-support-csrf"] = browser.cookies[CSRF_COOKIE]


@pytest.fixture
async def owner_and_catalog(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[tuple[tuple, RecoveryCatalog]]:
    await skip_if_database_unavailable()
    owner = await seed_operator()
    settings = Settings(
        app_env="test",
        support_portal_enabled=True,
        support_custody_mode="single_owner",
        support_recovery_operator_id=owner[0],
        support_recovery_portal_dir=str(tmp_path),
    )
    for module in (
        "app.api.v1.support",
        "app.services.support_identity",
        "app.services.support_admin_policy",
        "app.services.support_recovery_sets",
    ):
        monkeypatch.setattr(f"{module}.get_settings", lambda: settings)
    async with AsyncSessionLocal.begin() as session:
        await session.execute(delete(SupportBootstrap))
        session.add(
            SupportBootstrap(
                id=1,
                first_id=owner[0],
                custody_mode="single_owner",
                approval_digest="e" * 64,
                started_at=utc_now(),
                activated_at=utc_now(),
            )
        )
    await grant_capabilities(owner[0], "backups.read")
    (tmp_path / "status").mkdir()
    (tmp_path / "inbox").mkdir()
    catalog = RecoveryCatalog(
        checked_at=utc_now(),
        publication=RecoveryDestination(sha256="a" * 64, label="SharePoint Recovery Backups"),
        isolated_restore=RecoveryDestination(sha256="b" * 64, label="Isolated database and files"),
        points=[
            RecoveryPoint(
                backup_set_id="c" * 32,
                manifest_sha256="d" * 64,
                snapshot_at=utc_now(),
                published_at=utc_now(),
            )
        ],
    )
    (tmp_path / "status/catalog.json").write_text(catalog.model_dump_json())
    yield owner, catalog
    async with AsyncSessionLocal.begin() as session:
        await session.execute(delete(SupportBootstrap))


def backup_request(catalog: RecoveryCatalog) -> dict[str, str]:
    return {
        "command_kind": "recovery_operation",
        "operation": "backup",
        "destination_sha256": catalog.publication.sha256,
        "reason": "Exercise sole-operator signed recovery.",
    }


@pytest.mark.asyncio
@pytest.mark.usefixtures("isolated_engine_pool", "enabled")
async def test_recovery_requires_designated_operator_before_capture(owner_and_catalog, tmp_path):
    _, catalog = owner_and_catalog
    other = await seed_operator()
    await grant_capabilities(other[0], "backups.read")
    async with client() as browser:
        assert (await browser.get(PATH)).status_code == 401
        await login(browser, other)
        context = await browser.get(f"{API}/company/context")
        assert context.status_code == 200
        assert "recovery_operations" not in {item["key"] for item in context.json()["features"]}
        denied = await browser.get(PATH)
        assert denied.status_code == 403
        assert denied.json()["error_code"] == "SUPPORT_RECOVERY_OPERATOR_REQUIRED"
        denied = await browser.post(
            PLAN, json=backup_request(catalog), headers={"Idempotency-Key": str(uuid4())}
        )
        assert denied.status_code == 403
        assert denied.json()["error_code"] == "SUPPORT_RECOVERY_OPERATOR_REQUIRED"
    assert not (tmp_path / "inbox/wake").exists()
    assert await claim(other[0]) is None


@pytest.mark.asyncio
@pytest.mark.usefixtures("isolated_engine_pool", "enabled")
async def test_confirmed_recovery_binds_destination_and_serializes_claims(
    owner_and_catalog, tmp_path
):
    owner, catalog = owner_and_catalog
    point = catalog.points[0]
    wake = tmp_path / "inbox/wake"
    async with client() as browser:
        await login(browser, owner)
        context = await browser.get(f"{API}/company/context")
        assert context.status_code == 200
        assert any(
            item["key"] == "recovery_operations" and item["enabled"]
            for item in context.json()["features"]
        )
        state = await browser.get(PATH)
        assert state.status_code == 200
        assert state.json()["catalog"] == catalog.model_dump(mode="json")
        payload = backup_request(catalog)

        async def preview(body: dict[str, str], key: str | None = None):
            return await browser.post(
                PLAN, json=body, headers={"Idempotency-Key": key or str(uuid4())}
            )

        assert catalog.isolated_restore is not None
        restore = {
            **payload,
            "operation": "restore",
            "destination_sha256": catalog.isolated_restore.sha256,
            "backup_set_id": point.backup_set_id,
            "manifest_sha256": point.manifest_sha256,
        }
        stale = await preview({**restore, "manifest_sha256": "f" * 64})
        assert stale.status_code == 409
        assert stale.json()["error_code"] == "SUPPORT_RECOVERY_POINT_CHANGED"
        assert (
            await preview({**restore, "destination_url": "https://example.test"})
        ).status_code == 422
        canceled = await preview(restore)
        assert canceled.status_code == 201
        assert canceled.json()["after"]["backup_set_id"] == point.backup_set_id
        assert canceled.json()["after"]["destination"] == catalog.isolated_restore.label
        assert not wake.exists()
        assert await claim(owner[0]) is None

        key = str(uuid4())
        planned = await preview(payload, key)
        assert planned.status_code == 201, planned.text
        assert (await preview(payload, key)).json()["command_id"] == planned.json()["command_id"]
        duplicate = await preview(payload)
        duplicate_id = duplicate.json()["command_id"]
        duplicate_proof = await browser.post(f"{API}/company/commands/{duplicate_id}/proof/options")
        assert duplicate_proof.status_code == 200
        executed = await execute_planned_command(browser, owner, planned.json(), counter=2)
        assert executed.status_code == 200, executed.text
        assert executed.json()["status"] == "delivery_pending"
        assert wake.is_file()
        blocked = await browser.post(
            f"{API}/company/commands/{duplicate_id}/execute",
            json={
                **sign(duplicate_proof.json(), *owner, counter=3),
                "expected_plan_sha256": duplicate.json()["plan_sha256"],
            },
        )
        assert blocked.status_code == 409
        assert blocked.json()["error_code"] == "SUPPORT_RECOVERY_BUSY"
        state = (await browser.get(PATH)).json()
        assert state["busy"] and state["progress"]["stage"] == "queued"

        claimed = await claim(owner[0])
        assert claimed is not None
        assert claimed[0] == UUID(planned.json()["command_id"])
        assert claimed[1].operation == "backup"
        assert await claim(owner[0]) is None
        await finish(claimed[0], "published", False, request_id=str(uuid4()))
        state = (await browser.get(PATH)).json()
        assert not state["busy"] and state["progress"]["stage"] == "published"

        approved = await preview(restore)
        executed = await execute_planned_command(browser, owner, approved.json(), counter=4)
        assert executed.status_code == 200, executed.text
        claimed = await claim(owner[0])
        assert claimed is not None
        assert claimed[1].manifest_sha256 == point.manifest_sha256
        assert claimed[1].destination_sha256 == catalog.isolated_restore.sha256
        await finish(claimed[0], "verified", False, request_id=str(uuid4()))
        assert (await browser.get(PATH)).json()["progress"]["stage"] == "verified"

        approved = await preview(payload)
        assert (
            await execute_planned_command(browser, owner, approved.json(), counter=5)
        ).status_code == 200
        async with AsyncSessionLocal.begin() as session:
            await session.execute(
                delete(SupportOperatorGrant).where(
                    SupportOperatorGrant.operator_id == owner[0],
                    SupportOperatorGrant.capability == "backups.read",
                )
            )
        assert await claim(owner[0]) is None
