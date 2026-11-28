"""GARR-75 / 60-finding HR-03: retained closed originals, no Finance activation.

The database fixture represents already retained synthetic history, not approved
company policy or a real payment. Service commits stay inside a rolled-back
outer transaction. Exact-actor capability mocks never change role grants.
"""

import hashlib
import hmac
import io
import json
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import Table, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import check_database, engine
from app.models.hr import (
    HrCompensationTerm,
    HrEmployee,
    HrPayrollClosure,
    HrPayrollCorrection,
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
    PayrollCorrectionCreate,
    PayrollCorrectionDecision,
    PayrollSettlementRequest,
)
from app.services import hr_payroll_correction as correction
from app.services import hr_payroll_export as export
from app.services import hr_payroll_settlement as settlement
from app.services import hr_payroll_snapshot as snapshot
from app.services.hr_crypto import _derive_fernet_key, decrypt_hr_value, encrypt_hr_value
from app.utils import permissions
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from scripts import garrisonctl
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool

PREPARE = permissions.PERMISSION_HR_PAYROLL_PREPARE
APPROVE = permissions.PERMISSION_HR_PAYROLL_APPROVE
SENSITIVE = permissions.PERMISSION_HR_PAYROLL_SENSITIVE


async def original_rows(ctx: SimpleNamespace) -> dict[str, list[tuple]]:
    """Read every stored column, including ciphertext and timestamps, from SQL."""
    predicates = (
        (HrPayrollPeriod, HrPayrollPeriod.id == ctx.period.id),
        (HrPayrollPolicy, HrPayrollPolicy.id == ctx.policy.id),
        (HrCompensationTerm, HrCompensationTerm.id == ctx.term.id),
        (HrPayrollRun, HrPayrollRun.id == ctx.run.id),
        (HrPayrollLine, HrPayrollLine.payroll_run_id == ctx.run.id),
        (HrPayrollExport, HrPayrollExport.run_id == ctx.run.id),
        (HrPayrollClosure, HrPayrollClosure.run_id == ctx.run.id),
        (HrPayrollSettlementEvent, HrPayrollSettlementEvent.run_id == ctx.run.id),
        (HrPayslipPublication, HrPayslipPublication.run_id == ctx.run.id),
    )
    result = {}
    for model, predicate in predicates:
        table = cast(Table, model.__table__)
        rows = await ctx.session.execute(
            select(table).where(predicate).order_by(*table.primary_key.columns)
        )
        result[table.name] = [tuple(row) for row in rows]
    return result


@pytest.fixture
async def closed_original(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> AsyncIterator[SimpleNamespace]:
    if not await check_database():
        pytest.skip("disposable PostgreSQL is unavailable")
    catalogue = deepcopy(permissions.ROLE_PERMISSIONS)
    maker, reviewer, owner = [
        User(
            id=uuid4(),
            email=f"hr03-{uuid4().hex}@example.invalid",
            full_name="Synthetic HR03 actor",
            role="hr_manager" if index < 2 else "quantity_surveyor",
            is_active=True,
        )
        for index in range(3)
    ]
    original_permission = permissions.has_permission
    capabilities = {maker.id: {PREPARE, SENSITIVE}, reviewer.id: {APPROVE, SENSITIVE}}

    def fixture_capability(actor: User, permission: str) -> bool:
        if permission in {PREPARE, APPROVE, SENSITIVE}:
            return permission in capabilities.get(actor.id, set())
        return original_permission(actor, permission)

    monkeypatch.setattr(permissions, "has_permission", fixture_capability)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        run_id = uuid4()
        try:
            async with AsyncSession(
                bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            ) as session:
                employee = HrEmployee(
                    id=uuid4(),
                    user_id=owner.id,
                    employee_code=f"HR03-{uuid4().hex[:12]}",
                    first_name="Synthetic",
                    last_name="Original",
                    full_name="Synthetic Original",
                    employment_status="active",
                    employment_category="permanent",
                )
                period = HrPayrollPeriod(
                    id=uuid4(),
                    period_code=f"HR03-{uuid4().hex[:12]}",
                    period_start=date(2000, 1, 1),
                    period_end=date(2000, 1, 31),
                    pay_date=date(2000, 2, 1),
                    status="locked",
                )
                policy = HrPayrollPolicy(
                    id=uuid4(),
                    code=f"HR03-{uuid4().hex[:12]}",
                    name="Synthetic retained history only",
                    is_approved=True,
                    rules_json={
                        "calculation_basis": "base_salary_only",
                        "currency": "XXX",
                        "rounding": "half_even",
                        "pay_frequency": "monthly",
                        "employee_deduction_rate": "0.1",
                    },
                    approved_by_id=maker.id,
                    second_approved_by_id=reviewer.id,
                    approved_at=utc_now(),
                )
                session.add_all([maker, reviewer, owner])
                await session.flush()
                session.add_all([employee, period, policy])
                await session.flush()
                term = HrCompensationTerm(
                    id=uuid4(),
                    employee_id=employee.id,
                    effective_from=period.period_start,
                    currency="XXX",
                    pay_frequency="monthly",
                    approval_status="approved",
                    base_salary_encrypted=encrypt_hr_value("100.00"),
                    base_salary_masked="***",
                    proposed_by_id=maker.id,
                    approved_by_id=reviewer.id,
                    approved_at=utc_now(),
                )
                session.add(term)
                await session.flush()
                run = HrPayrollRun(
                    id=run_id,
                    payroll_period_id=period.id,
                    policy_id=policy.id,
                    status="approved",
                    prepared_by_id=maker.id,
                    approved_by_id=reviewer.id,
                    approved_at=utc_now(),
                )
                session.add(run)
                await session.flush()
                line = HrPayrollLine(
                    id=uuid4(),
                    payroll_run_id=run.id,
                    employee_id=employee.id,
                    gross_encrypted=encrypt_hr_value("100.00"),
                    deductions_encrypted=encrypt_hr_value("10.00"),
                    net_encrypted=encrypt_hr_value("90.00"),
                )
                run.snapshot_encrypted = encrypt_hr_value(
                    json.dumps(
                        {
                            "run_id": str(run.id),
                            "period_id": str(period.id),
                            "policy_id": str(policy.id),
                            "currency": "XXX",
                            "period_start": period.period_start.isoformat(),
                            "period_end": period.period_end.isoformat(),
                            "pay_date": period.pay_date.isoformat(),
                            "calculation_basis": "base_salary_only",
                            "rounding": "half_even",
                            "rate": "0.1",
                            "terms": {str(employee.id): str(term.id)},
                            "line_hash": snapshot._line_hash([line]),
                        },
                        sort_keys=True,
                    )
                )
                session.add(line)
                await session.flush()
                preview, content = await export._export_material(session, run)
                session.add_all(
                    [
                        HrPayrollExport(
                            run_id=run.id,
                            exported_by_id=reviewer.id,
                            snapshot_digest=run.snapshot_digest,
                            csv_sha256=preview.csv_sha256,
                            format_version=preview.format_version,
                        ),
                        HrPayslipPublication(
                            run_id=run.id,
                            published_by_id=reviewer.id,
                            snapshot_digest=run.snapshot_digest,
                        ),
                    ]
                )
                await session.flush()
                payment_request = PayrollSettlementRequest(
                    event_id=uuid4(),
                    payment_reference=line.id,
                    expected_csv_sha256=preview.csv_sha256,
                    kind="paid",
                    amount="90.00",
                    occurred_on=period.pay_date,
                    evidence_reference="SYNTHETIC-ORIGINAL-ONLY",
                )
                session.add(
                    HrPayrollSettlementEvent(
                        id=payment_request.event_id,
                        run_id=run.id,
                        payment_reference=line.id,
                        kind="paid",
                        amount_encrypted=encrypt_hr_value("90.00"),
                        occurred_on=payment_request.occurred_on,
                        recorded_by_id=reviewer.id,
                        evidence_encrypted=encrypt_hr_value(payment_request.evidence_reference),
                        evidence_digest=hmac.digest(
                            _derive_fernet_key(),
                            b"hr.payroll.settlement:" + payment_request.evidence_reference.encode(),
                            "sha256",
                        ).hex(),
                    )
                )
                await session.flush()
                state = await settlement._settlement_state(session, run)
                assert state.fully_reconciled
                if getattr(request, "param", True):
                    session.add(
                        HrPayrollClosure(
                            run_id=run.id,
                            closed_by_id=reviewer.id,
                            snapshot_digest=run.snapshot_digest,
                            csv_sha256=preview.csv_sha256,
                            settlement_digest=state.settlement_digest,
                        )
                    )
                await session.flush()
                ctx = SimpleNamespace(
                    session=session,
                    run=run,
                    line=line,
                    employee=employee,
                    policy=policy,
                    term=term,
                    period=period,
                    maker=maker,
                    reviewer=reviewer,
                    owner=owner,
                    original_payment_request=payment_request,
                    export_bytes=content,
                )
                ctx.retained = await original_rows(ctx)
                yield ctx
                assert await original_rows(ctx) == ctx.retained
        finally:
            await transaction.rollback()
        remaining = await connection.scalar(
            select(func.count()).select_from(HrPayrollRun).where(HrPayrollRun.id == run_id)
        )
        assert remaining == 0
    assert permissions.ROLE_PERMISSIONS == catalogue
    assert all(
        permissions.roles_with_permission(key) == set() for key in (PREPARE, APPROVE, SENSITIVE)
    )


def proposal(ctx: SimpleNamespace, **updates: object) -> PayrollCorrectionCreate:
    return PayrollCorrectionCreate.model_validate(
        {
            "correction_id": uuid4(),
            "expected_previous_id": None,
            "expected_snapshot_digest": ctx.run.snapshot_digest,
            "gross": "110.00",
            "deductions": "10.00",
            "evidence_reference": "SYNTHETIC-CORRECTION-NO-EXECUTION",
            **updates,
        }
    )


async def submit(ctx: SimpleNamespace, payload: PayrollCorrectionCreate):
    return await correction.propose_payroll_correction(
        ctx.session, ctx.run.id, ctx.line.id, payload, ctx.maker
    )


async def decide(ctx: SimpleNamespace, row, *, decision: str = "approved", actor=None, digest=None):
    return await correction.decide_payroll_correction(
        ctx.session,
        ctx.run.id,
        ctx.line.id,
        row.id,
        PayrollCorrectionDecision.model_validate(
            {
                "decision": decision,
                "expected_digest": digest or row.digest,
            }
        ),
        actor or ctx.reviewer,
    )


@pytest.mark.parametrize(
    ("gross", "deductions", "delta"),
    [
        ("110.00", "10.00", "10.00"),
        ("100.00", "15.00", "-5.00"),
        ("105.00", "15.00", "0.00"),
    ],
    ids=["positive", "negative-no-recovery", "zero-net-changed-components"],
)
async def test_reviewed_delta_preserves_all_original_evidence(
    closed_original, gross, deductions, delta
):
    ctx = closed_original
    before_slip = await snapshot.read_employee_payslip(
        ctx.session, ctx.run.id, ctx.employee.id, ctx.owner
    )
    before_snapshot = await snapshot.read_payroll_snapshot(ctx.session, ctx.run.id, ctx.reviewer)
    before_settlement = await settlement.summarize_payroll_settlements(
        ctx.session, ctx.run.id, ctx.reviewer
    )
    payload = proposal(ctx, gross=gross, deductions=deductions)
    row = await submit(ctx, payload)
    assert row.currency == "XXX" and row.net_delta == Decimal(delta)
    assert row.baseline.net == Decimal("90.00")
    assert await submit(ctx, payload) == row
    stored = await ctx.session.get(HrPayrollCorrection, row.id)
    assert stored is not None
    encrypted = stored.detail_encrypted
    assert hashlib.sha256(encrypted.encode()).hexdigest() == row.digest
    assert json.loads(decrypt_hr_value(encrypted) or "")["proposed"]["gross"] == gross
    assert payload.evidence_reference not in encrypted
    reviewed = await decide(ctx, row)
    assert reviewed.status == "approved" and reviewed.decided_by_id == ctx.reviewer.id
    assert await decide(ctx, row) == reviewed
    await ctx.session.refresh(stored)
    assert (stored.detail_encrypted, stored.snapshot_digest) == (encrypted, ctx.run.snapshot_digest)
    page = await correction.list_payroll_corrections(
        ctx.session, ctx.run.id, ctx.line.id, ctx.reviewer, limit=1, offset=0
    )
    assert page.total == 1 and page.current_correction_id == row.id
    assert page.baseline == reviewed.proposed and page.items == [reviewed]
    assert (
        await correction.read_payroll_correction(
            ctx.session, ctx.run.id, ctx.line.id, row.id, ctx.reviewer
        )
        == reviewed
    )
    assert (
        await snapshot.read_employee_payslip(ctx.session, ctx.run.id, ctx.employee.id, ctx.owner)
        == before_slip
    )
    assert (
        await snapshot.read_payroll_snapshot(ctx.session, ctx.run.id, ctx.reviewer)
        == before_snapshot
    )
    assert await export.download_payroll_export(ctx.session, ctx.run.id, ctx.reviewer) == (
        ctx.export_bytes,
        before_settlement.csv_sha256,
    )
    assert (
        await settlement.summarize_payroll_settlements(ctx.session, ctx.run.id, ctx.reviewer)
        == before_settlement
    )


@pytest.mark.parametrize(
    ("boundary", "status"),
    [
        ("stale-snapshot", 409),
        ("stale-baseline", 409),
        ("unchanged", 422),
        ("deductions-exceed-gross", 422),
        ("pending-proposal", 409),
        ("mismatched-replay", 409),
    ],
)
async def test_correction_rejects_ordinary_conflicts(closed_original, boundary, status):
    ctx = closed_original
    payload = proposal(ctx)
    changes: dict[str, dict[str, object]] = {
        "stale-snapshot": {"expected_snapshot_digest": "0" * 64},
        "stale-baseline": {"expected_previous_id": uuid4()},
        "unchanged": {"gross": "100.00"},
        "deductions-exceed-gross": {"deductions": "111.00"},
    }
    if boundary in {"pending-proposal", "mismatched-replay"}:
        await submit(ctx, payload)
        changes[boundary] = (
            {"correction_id": uuid4()}
            if boundary == "pending-proposal"
            else {"evidence_reference": "SYNTHETIC-DIFFERENT-REFERENCE"}
        )
    changed = PayrollCorrectionCreate.model_validate({**payload.model_dump(), **changes[boundary]})
    with pytest.raises(AppException) as denied:
        await submit(ctx, changed)
    assert denied.value.status_code == status
    count = await ctx.session.scalar(
        select(func.count())
        .select_from(HrPayrollCorrection)
        .where(HrPayrollCorrection.line_id == ctx.line.id)
    )
    assert count == (1 if boundary in {"pending-proposal", "mismatched-replay"} else 0)


@pytest.mark.parametrize("closed_original", [False], indirect=True)
async def test_correction_requires_existing_closure(closed_original):
    ctx = closed_original
    with pytest.raises(AppException) as denied:
        await submit(ctx, proposal(ctx))
    assert denied.value.status_code == 409


@pytest.mark.parametrize(
    ("actor_name", "digest", "status"),
    [
        ("maker", None, 403),
        ("reviewer", "0" * 64, 409),
    ],
)
async def test_correction_review_requires_independent_actor_and_exact_digest(
    closed_original, monkeypatch, actor_name, digest, status
):
    ctx = closed_original
    row = await submit(ctx, proposal(ctx))
    if actor_name == "maker":
        original = permissions.has_permission
        monkeypatch.setattr(
            permissions,
            "has_permission",
            lambda actor, key: (
                True if actor.id == ctx.maker.id and key == APPROVE else original(actor, key)
            ),
        )
    with pytest.raises(AppException) as denied:
        await decide(ctx, row, actor=getattr(ctx, actor_name), digest=digest)
    assert denied.value.status_code == status
    stored = await ctx.session.get(HrPayrollCorrection, row.id)
    assert stored is not None and stored.status == "submitted"
    assert stored.decided_by_id is stored.decided_at is None


async def test_rejected_correction_retains_original_baseline(closed_original):
    ctx = closed_original
    row = await submit(ctx, proposal(ctx))
    rejected = await decide(ctx, row, decision="rejected")
    assert rejected.status == "rejected"
    with pytest.raises(AppException) as final:
        await decide(ctx, row)
    assert final.value.status_code == 409
    page = await correction.list_payroll_corrections(
        ctx.session, ctx.run.id, ctx.line.id, ctx.reviewer, limit=1, offset=0
    )
    assert page.current_correction_id is None and page.baseline.net == Decimal("90.00")
    assert page.items == [rejected]


async def test_approved_successor_retains_previous_reviewed_evidence(closed_original):
    ctx = closed_original
    first = await decide(ctx, await submit(ctx, proposal(ctx)))
    stored = await ctx.session.get(HrPayrollCorrection, first.id)
    assert stored is not None
    original_encrypted = stored.detail_encrypted
    second = await submit(ctx, proposal(ctx, expected_previous_id=first.id, gross="108.00"))
    assert second.previous_id == first.id and second.baseline == first.proposed
    assert second.net_delta == Decimal("-2.00")
    second = await decide(ctx, second)
    page = await correction.list_payroll_corrections(
        ctx.session, ctx.run.id, ctx.line.id, ctx.reviewer, limit=1, offset=1
    )
    assert page.total == 2 and len(page.items) == 1
    assert page.current_correction_id == second.id and page.baseline == second.proposed
    assert (
        await correction.read_payroll_correction(
            ctx.session, ctx.run.id, ctx.line.id, first.id, ctx.reviewer
        )
        == first
    )
    await ctx.session.refresh(stored)
    assert stored.detail_encrypted == original_encrypted


@pytest.mark.parametrize(
    ("kind", "amount"), [("paid", "1.00"), ("failed", "0"), ("reversed", "1.00")]
)
async def test_closed_original_rejects_new_settlement_events(closed_original, kind, amount):
    ctx = closed_original
    original = ctx.original_payment_request
    # Identical original replay is a readback, including after closure.
    replay = await settlement.record_payroll_settlement(
        ctx.session, ctx.run.id, original, ctx.reviewer
    )
    assert replay.id == original.event_id
    changed = PayrollSettlementRequest.model_validate(
        {
            **original.model_dump(),
            "event_id": uuid4(),
            "kind": kind,
            "amount": amount,
            "evidence_reference": "SYNTHETIC-NO-NEW-CLOSED-EVENT",
            "reverses_event_id": original.event_id if kind == "reversed" else None,
        }
    )
    with pytest.raises(AppException) as denied:
        await settlement.record_payroll_settlement(ctx.session, ctx.run.id, changed, ctx.reviewer)
    assert denied.value.status_code == 409
    assert "closed" in denied.value.message.lower()
    events = await settlement.list_payroll_settlement_events(
        ctx.session, ctx.run.id, ctx.reviewer, limit=1, offset=0, payment_reference=ctx.line.id
    )
    assert events.total == 1 and events.items == [replay]
    assert (
        await settlement.read_payroll_settlement_event(
            ctx.session, ctx.run.id, replay.id, ctx.reviewer
        )
        == replay
    )


@pytest.mark.parametrize("role", [*sorted(permissions.VALID_ROLES), "admin", "unknown"])
async def test_current_roles_deny_correction_access_before_database_reads(role):
    actor = User(id=uuid4(), role=role, is_active=True)
    session = AsyncMock(spec=AsyncSession)
    run_id, line_id, correction_id = uuid4(), uuid4(), uuid4()
    payload = PayrollCorrectionCreate(
        correction_id=correction_id,
        expected_previous_id=None,
        expected_snapshot_digest="0" * 64,
        gross="1",
        deductions="0",
        evidence_reference="SYNTHETIC-DENIED",
    )
    calls = (
        lambda: correction.list_payroll_corrections(
            session, run_id, line_id, actor, limit=1, offset=0
        ),
        lambda: correction.read_payroll_correction(session, run_id, line_id, correction_id, actor),
        lambda: correction.propose_payroll_correction(session, run_id, line_id, payload, actor),
        lambda: correction.decide_payroll_correction(
            session,
            run_id,
            line_id,
            correction_id,
            PayrollCorrectionDecision(decision="approved", expected_digest="0" * 64),
            actor,
        ),
    )
    for call in calls:
        with pytest.raises(AppException) as denied:
            await call()
        assert denied.value.status_code == 403
    assert not session.mock_calls
    assert all(
        permissions.roles_with_permission(key) == set() for key in (PREPARE, APPROVE, SENSITIVE)
    )


@pytest.mark.parametrize(
    "command", ["correction-list", "correction-show", "settlement-summary", "settlement-events"]
)
def test_authorized_cli_diagnostics_send_only_gets(command, monkeypatch):
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://synthetic.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-hr03-token")
    run_id, line_id, correction_id = (str(uuid4()) for _ in range(3))
    base = f"/api/v1/hr/payroll/runs/{run_id}"
    corrections = f"{base}/lines/{line_id}/corrections"
    options = ["--run-id", run_id]
    if command.startswith("correction"):
        action = command.split("-")[1]
        args = ["correction", action]
        options += ["--line-id", line_id]
        expected_path = corrections
        if action == "show":
            options += ["--correction-id", correction_id]
            expected_path += f"/{correction_id}"
    else:
        action = command.split("-")[1]
        args = ["settlement", action]
        expected_path = f"{base}/settlements" + ("/events" if action == "events" else "")
    if command in {"correction-list", "settlement-events"}:
        options += ["--limit", "1", "--offset", "0"]
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.method == "GET"
        assert request.headers["authorization"] == "Bearer synthetic-hr03-token"
        assert request.url.path == expected_path
        if command in {"correction-list", "settlement-events"}:
            assert dict(request.url.params) == {"limit": "1", "offset": "0"}
        return httpx.Response(200, json={"synthetic": True})

    out, err = io.StringIO(), io.StringIO()
    code = garrisonctl.run(
        ["hr", "payroll", *args, *options, "--json"],
        transport=httpx.MockTransport(handler),
        stdout=out,
        stderr=err,
    )
    assert code == 0 and not err.getvalue()
    assert json.loads(out.getvalue())["data"] == {"synthetic": True}
    assert len(requests) == 1
