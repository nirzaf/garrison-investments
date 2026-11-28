"""SO-06 read-only material diagnostics; all records and amounts are synthetic."""

import asyncio
import json
import sys
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.approval import Approval
from app.models.inventory import (
    InventoryItem,
    InventoryLocationStock,
    InventoryMovement,
    MaterialRequest,
    MaterialRequestLine,
    MaterialRequestSubmission,
    StorageLocation,
)
from app.models.notification import Notification
from app.models.project import Project
from app.models.task_outbox import TaskOutbox
from app.models.user import User
from app.utils.security import utc_now
from scripts import report_legacy_site_workflows as diagnostic
from tests.test_inventory import skip_if_database_unavailable

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    await skip_if_database_unavailable()
    yield
    await engine.dispose()


async def seed_material(
    *,
    status="requested",
    reserved="0",
    issued="0",
    requirements=None,
    current_revision=1,
    stored_revision=1,
    unit_cost=None,
    deleted=False,
):
    """Retain isolated fixtures for actual CLI readback; never repair their stock."""
    async with AsyncSessionLocal.begin() as session:
        project = Project(
            id=uuid4(),
            name="SO-06 synthetic project",
            code=uuid4().hex[:16],
            scope_of_work="Disposable diagnostic fixtures",
            target_end_date=utc_now().date(),
        )
        location = StorageLocation(
            id=uuid4(),
            name="SO-06 synthetic source",
            code=uuid4().hex[:16],
            location_type="warehouse",
        )
        item = InventoryItem(
            id=uuid4(),
            name="SO-06 synthetic item",
            category="Civil",
            item_type="consumable",
            unit="Nos",
            unit_cost=unit_cost,
        )
        actors = [
            User(
                id=uuid4(),
                email=f"so06-{uuid4().hex}@example.com",
                full_name="SO-06 synthetic actor",
                role=role,
            )
            for role in ("site_supervisor", "mep_project_manager", "group_project_manager")
        ]
        session.add_all([project, location, item, *actors])
        await session.flush()
        material = MaterialRequest(
            id=uuid4(),
            request_number=f"SO06-{uuid4().hex[:12]}",
            project_id=project.id,
            from_location_id=location.id,
            requester_id=actors[0].id,
            status=status,
            submission_revision=current_revision,
            # A known subtotal never resolves the unknown line below.
            total_estimated_cost=Decimal("12.34"),
            deleted_at=utc_now() if deleted else None,
        )
        session.add(material)
        await session.flush()
        session.add_all(
            [
                MaterialRequestLine(
                    request_id=material.id,
                    item_id=item.id,
                    quantity=Decimal("10"),
                    reserved_quantity=Decimal(reserved),
                    issued_quantity=Decimal(issued),
                    unit_cost=unit_cost,
                ),
                InventoryLocationStock(
                    item_id=item.id,
                    location_id=location.id,
                    on_hand_qty=Decimal("20"),
                    reserved_qty=Decimal(reserved),
                ),
            ]
        )
        if stored_revision is not None:
            session.add(
                MaterialRequestSubmission(
                    request_id=material.id,
                    submission_revision=stored_revision,
                    submitted_by=actors[0].id,
                    engineer_id=actors[1].id,
                    manager_id=actors[2].id,
                    requirements=requirements
                    if requirements is not None
                    else {
                        "valuation_complete": False,
                        "valuation_status": "incomplete",
                        "approval_stages": [1, 2],
                    },
                )
            )
    return material.id


@pytest.mark.parametrize(
    "status,reserved,issued,expected",
    [
        ("requested", "0", "0", "eligible_for_resubmission"),
        ("approved", "0", "0", "eligible_for_resubmission"),
        ("returned", "0", "0", "eligible_for_resubmission"),
        ("rejected", "0", "0", "eligible_for_resubmission"),
        ("reserved", "4", "0", "requires_reservation_release"),
        ("partially_issued", "2", "3", "requires_unissued_remainder_replacement"),
        ("partially_issued", "0", "3", "requires_unissued_remainder_replacement"),
        ("issued", "0", "10", "historical_only"),
        ("cancelled", "0", "3", "historical_only"),
        ("cancelled", "2", "3", "requires_reservation_release"),
        ("pending_engineer", "0", "0", "manual_reconciliation"),
        ("issued", "0", "3", "manual_reconciliation"),
        ("issued", "1", "10", "manual_reconciliation"),
        ("approved", "0", "11", "manual_reconciliation"),
    ],
)
@pytest.mark.parametrize("category", ["legacy_material_request", "incomplete_material_valuation"])
async def test_material_disposition(capsys, status, reserved, issued, expected, category):
    legacy = category == "legacy_material_request" or status == "requested"
    material_id = await seed_material(
        status=status,
        reserved=reserved,
        issued=issued,
        current_revision=None if legacy else 1,
        stored_revision=None if legacy else 1,
    )
    await diagnostic.report(categories=[category])
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    finding = next(row for row in rows if row["id"] == str(material_id))
    assert finding["disposition"] == expected
    if category == "incomplete_material_valuation":
        assert finding["approval_stages"] == ([] if legacy else [1, 2])
    assert Decimal(finding["reserved_quantity"]) == Decimal(reserved)
    assert Decimal(finding["issued_quantity"]) == Decimal(issued)


@pytest.mark.parametrize("stages", [None, [], [1], [1, 2, 4, 3], "invalid", [1.0, 2]])
async def test_known_cost_with_missing_or_invalid_frozen_stages_is_reported(capsys, stages):
    requirements = {"valuation_complete": True, "valuation_status": "complete"}
    if stages is not None:
        requirements["approval_stages"] = stages
    material_id = await seed_material(
        status="approved",
        unit_cost=Decimal("1.23"),
        requirements=requirements,
    )
    await diagnostic.report(categories=["incomplete_material_valuation"])
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert any(row["id"] == str(material_id) for row in rows)


async def test_missing_current_submission_cannot_use_an_older_frozen_snapshot(capsys):
    material_id = await seed_material(
        status="approved",
        unit_cost=Decimal("1.23"),
        current_revision=2,
        requirements={"valuation_complete": True, "approval_stages": [1, 2]},
    )
    await diagnostic.report(categories=["incomplete_material_valuation"])
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    finding = next(row for row in rows if row["id"] == str(material_id))
    assert finding["submission_revision"] == 2
    assert finding["approval_stages"] == []


@pytest.mark.parametrize("stages", [[1, 2], [1, 2, 3], [1, 2, 4], [1, 2, 3, 4]])
async def test_complete_frozen_submissions_are_not_reclassified_by_current_thresholds(
    capsys, stages
):
    material_id = await seed_material(
        status="approved",
        unit_cost=Decimal("1.23"),
        requirements={
            "valuation_complete": True,
            "valuation_status": "complete",
            "approval_stages": stages,
        },
    )
    await diagnostic.report(categories=["incomplete_material_valuation"])
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert all(row["id"] != str(material_id) for row in rows)


@pytest.mark.parametrize("state", ["draft", "deleted"])
async def test_material_diagnostics_exclude_drafts_and_deleted_requests(capsys, state):
    material_id = await seed_material(
        status="draft" if state == "draft" else "partially_issued",
        deleted=state == "deleted",
        reserved="2",
        issued="3",
    )
    await diagnostic.report(categories=["legacy_material_request", "incomplete_material_valuation"])
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert all(row["id"] != str(material_id) for row in rows)


@pytest.mark.parametrize(
    "status,reserved,issued,disposition",
    [
        ("reserved", "4", "0", "current_fulfillment"),
        ("partially_issued", "0", "3", "current_fulfillment"),
        ("cancelled", "2", "3", "requires_reservation_release"),
    ],
)
async def test_existing_stock_activity_category_is_retained(
    capsys, status, reserved, issued, disposition
):
    material_id = await seed_material(status=status, reserved=reserved, issued=issued)
    await diagnostic.report(categories=["current_material_stock_activity"])
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    finding = next(row for row in rows if row["id"] == str(material_id))
    assert finding["disposition"] == disposition
    assert Decimal(finding["reserved_quantity"]) == Decimal(reserved)
    assert Decimal(finding["issued_quantity"]) == Decimal(issued)


async def material_snapshot():
    state = {}
    async with AsyncSessionLocal() as session:
        for model in (
            MaterialRequest,
            MaterialRequestLine,
            MaterialRequestSubmission,
            InventoryLocationStock,
            InventoryMovement,
            Approval,
            ActivityLog,
            Notification,
            TaskOutbox,
        ):
            state[model.__tablename__] = sorted(
                json.dumps(dict(row._mapping), sort_keys=True, default=str)
                for row in await session.execute(select(*model.__table__.columns))
            )
    return state


async def test_supported_material_cli_is_scoped_sanitized_and_read_only():
    material_id = await seed_material(status="partially_issued", reserved="2", issued="3")
    before = await material_snapshot()
    backend = Path(__file__).resolve().parents[1]
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(backend / "scripts/report_legacy_site_workflows.py"),
        "--category",
        "incomplete_material_valuation",
        "--category",
        "current_material_stock_activity",
        cwd=backend,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    assert process.returncode == 0, stderr.decode()
    rows = [json.loads(line) for line in stdout.splitlines()]
    assert rows
    assert {row["finding"] for row in rows} == {
        "incomplete_material_valuation",
        "current_material_stock_activity",
    }
    assert any(row["id"] == str(material_id) for row in rows)
    assert all(
        set(row)
        == {
            "finding",
            "id",
            "project_id",
            "status",
            "revision",
            "submission_revision",
            "reserved_quantity",
            "issued_quantity",
            "disposition",
            *(["approval_stages"] if row["finding"] == "incomplete_material_valuation" else []),
        }
        for row in rows
    )
    for category in {row["finding"] for row in rows}:
        ids = [row["id"] for row in rows if row["finding"] == category]
        assert ids == sorted(ids)
    assert await material_snapshot() == before
