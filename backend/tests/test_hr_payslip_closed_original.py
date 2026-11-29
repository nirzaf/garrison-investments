"""GARR-76 / 60-finding HR-04: lawful original reads after real service closure.

All history is synthetic. Exact-actor capability mocks leave the role catalogue
unchanged; authentication, employee ownership and domain validation run normally.
No historical status, publication, snapshot or closure evidence is patched.
"""

from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace
from typing import cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Table, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import database
from app.middleware import audit
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrCompensationTerm,
    HrEmployee,
    HrEmploymentHistory,
    HrPayrollClosure,
    HrPayrollExport,
    HrPayrollLine,
    HrPayrollPeriod,
    HrPayrollPolicy,
    HrPayrollRun,
    HrPayrollSettlementEvent,
    HrPayslipPublication,
)
from app.models.user import User
from app.schemas.hr import (
    PayrollClosureRequest,
    PayrollExportConfirmRequest,
    PayrollSettlementRequest,
)
from app.services import hr_payroll_export as export
from app.services import hr_payroll_settlement as settlement
from app.services import hr_payroll_snapshot as snapshot
from app.services.hr_crypto import encrypt_hr_value
from app.services.hr_service import HrService
from app.utils import permissions
from app.utils.security import utc_now
from tests.password_fixtures import hash_fixture_password
from tests.test_hr import _auth, _client, _login
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool


@pytest.fixture
async def original_payroll(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[SimpleNamespace]:
    if not await database.check_database():
        pytest.skip("disposable PostgreSQL is unavailable")
    catalogue = deepcopy(permissions.ROLE_PERMISSIONS)
    maker, reviewer, owner = [
        User(
            id=uuid4(),
            email=f"hr04-{uuid4().hex}@example.com",
            full_name="Synthetic HR04 actor",
            role="hr_manager" if index < 2 else "quantity_surveyor",
            is_active=True,
            must_change_password=False,
            password_hash=hash_fixture_password("synthetic-hr04-only"),
        )
        for index in range(3)
    ]
    prepare = permissions.PERMISSION_HR_PAYROLL_PREPARE
    approve = permissions.PERMISSION_HR_PAYROLL_APPROVE
    sensitive = permissions.PERMISSION_HR_PAYROLL_SENSITIVE
    capabilities = {maker.id: {prepare, sensitive}, reviewer.id: {approve, sensitive}}
    original_permission = permissions.has_permission

    def fixture_capability(actor: User, permission: str) -> bool:
        if permission in {prepare, approve, sensitive}:
            return permission in capabilities.get(actor.id, set())
        return original_permission(actor, permission)

    monkeypatch.setattr(permissions, "has_permission", fixture_capability)
    async with database.engine.connect() as connection:
        transaction = await connection.begin()
        # HTTP authentication and request audits use the same disposable outer
        # transaction; only session construction changes, not auth dependencies.
        factory = async_sessionmaker(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        monkeypatch.setattr(database, "AsyncSessionLocal", factory)
        monkeypatch.setattr(audit, "AsyncSessionLocal", factory)
        try:
            async with factory() as session:
                session.add_all([maker, reviewer, owner])
                await session.flush()
                employee = HrEmployee(
                    id=uuid4(),
                    user_id=owner.id,
                    employee_code=f"HR04-{uuid4().hex[:12]}",
                    first_name="Synthetic",
                    last_name="Original",
                    full_name="Synthetic Original",
                    employment_status="active",
                    employment_category="permanent",
                    join_date=date(2000, 1, 1),
                )
                period = HrPayrollPeriod(
                    id=uuid4(),
                    period_code=f"HR04-{uuid4().hex[:12]}",
                    period_start=date(2000, 1, 1),
                    period_end=date(2000, 1, 31),
                    pay_date=date(2000, 2, 1),
                    status="open",
                )
                policy = HrPayrollPolicy(
                    id=uuid4(),
                    code=f"HR04-{uuid4().hex[:12]}",
                    name="Synthetic original only; no company policy approval",
                    is_approved=True,
                    rules_json={
                        "calculation_basis": "base_salary_only",
                        "currency": "XXX",
                        "rounding": "half_up",
                        "pay_frequency": "monthly",
                        "employee_deduction_rate": "0.10",
                    },
                    approved_by_id=maker.id,
                    second_approved_by_id=reviewer.id,
                    approved_at=utc_now(),
                )
                session.add_all([employee, period, policy])
                await session.flush()
                session.add(
                    HrEmploymentHistory(
                        employee_id=employee.id,
                        change_type="created",
                        effective_date=employee.join_date,
                        new_snapshot={
                            "employment_status": "active",
                            "employment_category": "permanent",
                        },
                        actor_user_id=maker.id,
                    )
                )
                run = HrPayrollRun(
                    id=uuid4(),
                    payroll_period_id=period.id,
                    policy_id=policy.id,
                    status="draft",
                    prepared_by_id=maker.id,
                )
                session.add(run)
                await session.commit()
                yield SimpleNamespace(
                    session=session,
                    maker=maker,
                    reviewer=reviewer,
                    owner=owner,
                    employee=employee,
                    period=period,
                    policy=policy,
                    run=run,
                )
        finally:
            await transaction.rollback()
            assert permissions.ROLE_PERMISSIONS == catalogue


async def original_evidence(session: AsyncSession, run_id: UUID) -> dict[str, list[tuple]]:
    """Compare stored columns directly, including original encrypted bytes."""
    predicates = (
        (HrPayrollRun, HrPayrollRun.id == run_id),
        (HrPayrollLine, HrPayrollLine.payroll_run_id == run_id),
        (HrPayslipPublication, HrPayslipPublication.run_id == run_id),
        (HrPayrollExport, HrPayrollExport.run_id == run_id),
        (HrPayrollSettlementEvent, HrPayrollSettlementEvent.run_id == run_id),
        (HrPayrollClosure, HrPayrollClosure.run_id == run_id),
    )
    result = {}
    for model, predicate in predicates:
        table = cast(Table, model.__table__)
        rows = await session.execute(
            select(table).where(predicate).order_by(*table.primary_key.columns)
        )
        result[table.name] = [tuple(row) for row in rows]
    return result


@pytest.mark.parametrize("base", ("100.05", "0.00"), ids=("reconciled-export", "zero-net"))
@pytest.mark.asyncio
async def test_original_owner_read_after_legitimate_publication_and_closure(original_payroll, base):
    ctx = original_payroll
    session, run = ctx.session, ctx.run
    gross = Decimal(base)
    deductions = (gross * Decimal("0.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    net = gross - deductions
    session.add(
        HrCompensationTerm(
            employee_id=ctx.employee.id,
            effective_from=ctx.period.period_start,
            currency="XXX",
            pay_frequency="monthly",
            approval_status="approved",
            base_salary_encrypted=encrypt_hr_value(base),
            base_salary_masked="***",
            proposed_by_id=ctx.maker.id,
            approved_by_id=ctx.reviewer.id,
            approved_at=utc_now(),
        )
    )
    await session.commit()
    await snapshot.calculate_payroll_snapshot(session, run.id, [ctx.employee.id], ctx.maker)
    await snapshot.approve_payroll_snapshot(session, run.id, run.snapshot_digest, ctx.reviewer)
    assert run.status == "approved" and run.approved_at is not None
    assert ctx.period.status == "locked"
    assert (await snapshot.list_employee_payslips(session, ctx.employee.id, 20, 0)).total == 0

    publication = await snapshot.publish_payslips(
        session, run.id, run.snapshot_digest, ctx.reviewer
    )
    assert (
        await snapshot.publish_payslips(session, run.id, run.snapshot_digest, ctx.reviewer)
        is publication
    )
    employee = await HrService(session).require_self_employee(ctx.owner)
    assert employee.id == ctx.employee.id and employee.user_id == ctx.owner.id
    before = await snapshot.read_employee_payslip(session, run.id, employee.id, ctx.owner)
    assert (before.currency, before.gross, before.deductions, before.net) == (
        "XXX",
        gross,
        deductions,
        net,
    )

    preview = await export.preview_payroll_export(session, run.id, ctx.reviewer)
    assert preview.net == net
    original_csv = None
    if net:
        receipt = await export.register_payroll_export(
            session,
            run.id,
            PayrollExportConfirmRequest(
                expected_snapshot_digest=run.snapshot_digest,
                expected_csv_sha256=preview.csv_sha256,
            ),
            ctx.reviewer,
        )
        original_csv = await export.download_payroll_export(session, run.id, ctx.reviewer)
        line_id = await session.scalar(
            select(HrPayrollLine.id).where(HrPayrollLine.payroll_run_id == run.id)
        )
        await settlement.record_payroll_settlement(
            session,
            run.id,
            PayrollSettlementRequest(
                event_id=uuid4(),
                payment_reference=line_id,
                expected_csv_sha256=receipt.csv_sha256,
                kind="paid",
                amount=str(net),
                occurred_on=ctx.period.pay_date,
                evidence_reference=f"SYNTH-HR04-ORIGINAL-{uuid4().hex}",
            ),
            ctx.reviewer,
        )
    state = await settlement.summarize_payroll_settlements(session, run.id, ctx.reviewer)
    assert state.fully_reconciled and state.outstanding == 0 and state.closure is None
    confirmation = PayrollClosureRequest(
        expected_snapshot_digest=run.snapshot_digest,
        expected_csv_sha256=preview.csv_sha256,
        expected_settlement_digest=state.settlement_digest,
    )
    published_original = await original_evidence(session, run.id)
    closure = await settlement.close_payroll_period(session, run.id, confirmation, ctx.reviewer)
    assert closure == await settlement.close_payroll_period(
        session, run.id, confirmation, ctx.reviewer
    )
    assert closure.snapshot_digest == publication.snapshot_digest == run.snapshot_digest
    assert closure.csv_sha256 == preview.csv_sha256
    assert closure.settlement_digest == state.settlement_digest
    assert closure.closed_by_id == ctx.reviewer.id != run.prepared_by_id
    assert publication.published_by_id == run.approved_by_id == ctx.reviewer.id
    assert run.approved_at <= publication.published_at <= closure.closed_at
    # Actual closure is a receipt, not a period-status rewrite. Do not invent a
    # status="closed" history to manufacture the finding's claimed mismatch.
    await session.refresh(ctx.period)
    assert ctx.period.status == "locked"
    retained = await original_evidence(session, run.id)
    assert {table: rows for table, rows in retained.items() if table != "hr_payroll_closures"} == {
        table: rows for table, rows in published_original.items() if table != "hr_payroll_closures"
    }
    assert await snapshot.read_employee_payslip(session, run.id, employee.id, ctx.owner) == before

    async with _client() as client:
        owner = _auth(await _login(client, ctx.owner.email, "synthetic-hr04-only"))
        listed = await client.get("/api/v1/hr/me/payslips", headers=owner, params={"limit": 1})
        detail = await client.get(f"/api/v1/hr/me/payslips/{run.id}", headers=owner)
        next_page = await client.get(
            "/api/v1/hr/me/payslips", headers=owner, params={"limit": 1, "offset": 1}
        )
        assert listed.status_code == detail.status_code == next_page.status_code == 200
        for response in (listed, detail, next_page):
            assert "no-store" in response.headers["cache-control"]
        assert listed.json() == {
            "items": [
                before.model_dump(mode="json", exclude={"currency", "gross", "deductions", "net"})
            ],
            "total": 1,
        }
        assert next_page.json() == {"items": [], "total": 1}
        assert detail.json() == before.model_dump(mode="json")

    if original_csv is not None:
        assert await export.download_payroll_export(session, run.id, ctx.reviewer) == original_csv
    assert await original_evidence(session, run.id) == retained
    for model in (HrPayslipPublication, HrPayrollClosure):
        assert (
            await session.scalar(
                select(func.count()).select_from(model).where(model.run_id == run.id)
            )
            == 1
        )
    views = list(
        await session.scalars(
            select(ActivityLog).where(
                ActivityLog.action == "hr.payslip.viewed", ActivityLog.entity_id == run.id
            )
        )
    )
    assert len(views) == 3 and all(row.user_id == ctx.owner.id for row in views)
    assert all(row.new_values is None for row in views)
