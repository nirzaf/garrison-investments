"""GARR-77 / 60-finding HR-05: dormant financial safeguards, no activation.

Fictional exact-actor capability doubles exercise existing domain transitions.
Role grants and authentication stay unchanged. All DB commits are savepoints
inside an outer rollback; external receipt metadata is synthetic, never payment
execution or proof of real evidence custody / approved company policy.
"""

import io
import json
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import database
from app.middleware import audit
from app.models.activity_log import ActivityLog
from app.models.finance import Invoice, Payment
from app.models.hr import (
    HrAdvanceRecovery,
    HrCompensationTerm,
    HrDocument,
    HrDocumentVersion,
    HrEmployee,
    HrLetterTemplate,
    HrPayrollLine,
    HrPayrollSettlementEvent,
)
from app.models.user import User
from app.schemas.hr import (
    BenefitTypeCreateRequest,
    CompensationTermCreateRequest,
    CompensationTermDecisionRequest,
    EmployeeAdvanceDecision,
    EmployeeAdvanceDisbursement,
    EmployeeAdvancePayment,
    EmployeeAdvanceRequest,
    EmployeeBenefitCreateRequest,
    PayrollExportConfirmRequest,
    PayrollSettlementRequest,
    ReimbursementCreateRequest,
    ReimbursementDecisionRequest,
)
from app.services import hr_payroll_export as export
from app.services import hr_payroll_settlement as settlement
from app.services import hr_payroll_snapshot as snapshot
from app.services import hr_workforce_service as workforce
from app.services.hr_service import HrService
from app.utils import permissions
from app.utils.exceptions import AppException
from app.utils.time import business_today
from scripts import garrisonctl
from scripts.garrisonctl_common import AUTH
from tests.password_fixtures import hash_fixture_password
from tests.test_hr import _auth, _client, _login
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool
from tests.test_hr_payslip_closed_original import original_payroll as original_payroll

SENSITIVE = permissions.PERMISSION_HR_PAYROLL_SENSITIVE
APPROVE = permissions.PERMISSION_HR_PAYROLL_APPROVE
PREPARE = permissions.PERMISSION_HR_PAYROLL_PREPARE
ROOT = "/api/v1/hr"
PASSWORD = "synthetic-hr05-only"


@pytest.fixture(autouse=True)
def unchanged_catalogue():
    original = deepcopy(permissions.ROLE_PERMISSIONS)
    yield
    assert permissions.ROLE_PERMISSIONS == original
    assert all(
        permissions.roles_with_permission(key) == set() for key in (SENSITIVE, APPROVE, PREPARE)
    )


@pytest.fixture
async def financial_context(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[SimpleNamespace]:
    if not await database.check_database():
        pytest.skip("disposable PostgreSQL is unavailable")
    capabilities: dict = {}
    original_permission = permissions.has_permission

    def fixture_capability(actor: User, permission: str) -> bool:
        if permission in {SENSITIVE, APPROVE, PREPARE}:
            return permission in capabilities.get(actor.id, set())
        return original_permission(actor, permission)

    monkeypatch.setattr(permissions, "has_permission", fixture_capability)
    monkeypatch.setattr(workforce, "has_permission", fixture_capability)
    async with database.engine.connect() as connection:
        transaction = await connection.begin()
        factory = async_sessionmaker(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        monkeypatch.setattr(database, "AsyncSessionLocal", factory)
        monkeypatch.setattr(audit, "AsyncSessionLocal", factory)
        try:
            async with factory() as session:
                actors = [
                    User(
                        id=uuid4(),
                        email=f"hr05-{uuid4().hex}@example.com",
                        full_name="Synthetic HR05 actor",
                        role=role,
                        password_hash=hash_fixture_password(PASSWORD),
                        must_change_password=False,
                        is_active=True,
                    )
                    for role in ("hr_manager", "hr_manager", "hr_manager", "quantity_surveyor")
                ]
                session.add_all(actors)
                await session.flush()
                employee = HrEmployee(
                    id=uuid4(),
                    user_id=actors[3].id,
                    employee_code=f"HR05-{uuid4().hex[:12]}",
                    first_name="Synthetic",
                    last_name="HR05",
                    full_name="Synthetic HR05",
                    employment_status="active",
                )
                session.add(employee)
                await session.commit()
                yield SimpleNamespace(
                    session=session,
                    service=HrService(session),
                    maker=actors[0],
                    reviewer=actors[1],
                    recorder=actors[2],
                    owner=actors[3],
                    employee=employee,
                    capabilities=capabilities,
                )
        finally:
            await transaction.rollback()


def restricted_requests(employee_id):
    record = str(uuid4())
    today = business_today().isoformat()
    amount = {"amount": "10.01", "currency": "XXX"}
    advance = {
        "employee_id": str(employee_id),
        "benefit_assignment_id": record,
        "requested_on": today,
        **amount,
    }
    claim = {
        "employee_id": str(employee_id),
        "benefit_assignment_id": record,
        "claim_type": "SYNTHETIC",
        "claim_date": today,
        **amount,
        "description": "Synthetic only",
        "receipt_document_id": record,
        "receipt_version_number": 1,
    }
    return (
        ("GET", f"/compensation/{employee_id}", None),
        (
            "POST",
            "/compensation",
            {
                "employee_id": str(employee_id),
                "effective_from": today,
                "base_salary": "100.05",
                "currency": "XXX",
            },
        ),
        ("POST", f"/compensation/{record}/decision", {"decision": "approve"}),
        ("GET", "/benefits/types", None),
        ("POST", "/benefits/types", {"code": "SYNTHETIC", "name": "Synthetic", "category": "Test"}),
        ("POST", f"/benefits/types/{record}/approve", None),
        ("GET", "/benefits/assignments", None),
        (
            "POST",
            "/benefits/assignments",
            {
                "employee_id": str(employee_id),
                "benefit_type_id": record,
                "effective_from": today,
            },
        ),
        ("GET", f"/advances?employee_id={employee_id}", None),
        ("POST", "/advances", advance),
        ("GET", f"/advances/{record}", None),
        ("POST", f"/advances/{record}/decision", {"decision": "approved"}),
        (
            "POST",
            f"/advances/{record}/disburse",
            {
                "reference": "synthetic-only",
                "occurred_on": today,
                "expected_payable_sha256": "0" * 64,
                **amount,
            },
        ),
        (
            "POST",
            f"/advances/{record}/repayments",
            {
                "reference": "synthetic-only",
                "occurred_on": today,
                **amount,
            },
        ),
        ("GET", "/reimbursements", None),
        ("POST", "/reimbursements", claim),
        ("GET", f"/reimbursements/{record}", None),
        ("POST", f"/reimbursements/{record}/decision", {"decision": "approved"}),
        ("GET", f"/reimbursements/{record}/payable", None),
        ("GET", "/me/reimbursements", None),
        ("POST", "/me/reimbursements", claim),
        ("GET", f"/payroll/runs/{record}/payment-export/preview", None),
        ("GET", f"/payroll/runs/{record}/payment-export", None),
        (
            "POST",
            f"/payroll/runs/{record}/payment-export",
            {
                "expected_snapshot_digest": "0" * 64,
                "expected_csv_sha256": "0" * 64,
            },
        ),
        ("GET", f"/payroll/runs/{record}/settlements", None),
        ("GET", f"/payroll/runs/{record}/settlements/events", None),
        ("GET", f"/payroll/runs/{record}/settlements/events/{record}", None),
        (
            "POST",
            f"/payroll/runs/{record}/settlements/events",
            {
                "event_id": record,
                "payment_reference": record,
                "expected_csv_sha256": "0" * 64,
                "kind": "paid",
                "amount": "10.01",
                "occurred_on": today,
                "evidence_reference": "synthetic-only",
            },
        ),
    )


@pytest.mark.parametrize("role", sorted(permissions.BUSINESS_ROLES))
async def test_hr05_ordinary_authenticated_api_matrix_stays_disabled(financial_context, role):
    ctx = financial_context
    actor = User(
        id=uuid4(),
        email=f"hr05-{uuid4().hex}@example.com",
        full_name="Synthetic HR05",
        role=role,
        password_hash=hash_fixture_password(PASSWORD),
        must_change_password=False,
    )
    ctx.session.add(actor)
    template = HrLetterTemplate(
        id=uuid4(),
        code=f"HR05-{uuid4().hex[:10]}",
        name="Synthetic salary gate",
        letter_type="salary_confirmation",
        subject_template="For {full_name}",
        body_template="{salary_currency} {base_salary} {pay_frequency}",
    )
    ctx.session.add(template)
    await ctx.session.commit()
    async with _client() as client:
        headers = _auth(await _login(client, actor.email, PASSWORD))
        identity = await client.get("/api/v1/auth/me", headers=headers)
        assert identity.status_code == 200
        assert {SENSITIVE, APPROVE, PREPARE}.isdisjoint(identity.json()["permissions"])
        for method, path, body in restricted_requests(ctx.employee.id):
            result = await client.request(method, ROOT + path, headers=headers, json=body)
            assert result.status_code == 403, (method, path, result.text)
            assert result.json()["error_code"] == "PERMISSION_DENIED"
        result = await client.post(
            ROOT + "/letters/render",
            headers=headers,
            json={
                "employee_id": str(ctx.employee.id),
                "template_id": str(template.id),
            },
        )
        assert result.status_code == 403


@pytest.mark.parametrize("role", sorted(permissions.VALID_ROLES))
@pytest.mark.parametrize(
    "command",
    (
        ("compensation", "list", "--employee-id"),
        ("benefits", "types", "list"),
        ("benefits", "assignments", "list", "--employee-id"),
        ("advance", "list", "--employee-id"),
        ("reimbursement", "list", "--employee-id"),
        ("reimbursement", "payable", "--claim-id"),
    ),
)
def test_hr05_cli_denies_before_read_or_write(role, command, monkeypatch):
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://hr05.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-hr05-token")
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path))
        assert calls == [("GET", "/api/v1/auth/me")]
        return httpx.Response(
            200,
            json={
                "id": str(uuid4()),
                "role": role,
                "permissions": permissions.permissions_for_role(role),
            },
        )

    args = list(command)
    if args[-1] in {"--employee-id", "--claim-id"}:
        args.append(str(uuid4()))
    stdout, stderr = io.StringIO(), io.StringIO()
    status = garrisonctl.run(
        ["hr", *args, "--json"],
        transport=httpx.MockTransport(handler),
        stdout=stdout,
        stderr=stderr,
    )
    assert status == AUTH, stdout.getvalue() + stderr.getvalue()
    assert json.loads(stdout.getvalue())["changed"] is False
    assert calls == [("GET", "/api/v1/auth/me")]


async def test_hr05_compensation_dates_and_salary_letter_gate(financial_context):
    ctx = financial_context
    for actor in (ctx.maker, ctx.reviewer):
        ctx.capabilities[actor.id] = {SENSITIVE, APPROVE}
    decision = CompensationTermDecisionRequest(decision="approve")

    async def proposal(start, salary="100.05"):
        return await ctx.service.create_compensation_term(
            CompensationTermCreateRequest(
                employee_id=ctx.employee.id,
                effective_from=start,
                base_salary=salary,
                currency="XXX",
            ),
            ctx.maker,
        )

    first = await proposal(date(2000, 1, 1))
    with pytest.raises(AppException) as own:
        await ctx.service.decide_compensation_term(first.id, decision, ctx.maker)
    assert own.value.status_code == 403
    await ctx.service.decide_compensation_term(first.id, decision, ctx.reviewer)
    future = await proposal(business_today() + timedelta(days=1), "999.99")
    await ctx.service.decide_compensation_term(future.id, decision, ctx.reviewer)
    rows, total = await ctx.service.list_compensation_terms(
        employee_id=ctx.employee.id,
        actor=ctx.reviewer,
        reveal_sensitive=True,
    )
    assert total == 2
    current = [row for row in rows if row.is_current]
    assert len(current) == 1 and current[0].id == first.id
    assert current[0].base_salary_plain == "100.05"

    template = HrLetterTemplate(
        id=uuid4(),
        code=f"HR05-{uuid4().hex[:10]}",
        name="Synthetic salary gate",
        letter_type="salary_confirmation",
        subject_template="For {full_name}",
        body_template="{salary_currency} {base_salary} {pay_frequency}",
    )
    ctx.session.add(template)
    await ctx.session.commit()
    async with _client() as client:
        headers = _auth(await _login(client, ctx.maker.email, PASSWORD))
        rendered = await client.post(
            ROOT + "/letters/render",
            headers=headers,
            json={
                "employee_id": str(ctx.employee.id),
                "template_id": str(template.id),
            },
        )
        assert rendered.status_code == 200
        assert rendered.json()["body"] == "XXX 100.05 monthly"
        assert rendered.headers["cache-control"] == "no-store"
        ctx.capabilities.clear()
        for path, body in (
            (
                "/letters/render",
                {"employee_id": str(ctx.employee.id), "template_id": str(template.id)},
            ),
            (
                "/letters/drafts",
                {
                    "employee_id": str(ctx.employee.id),
                    "template_id": str(template.id),
                    "draft_id": str(uuid4()),
                    "expected_digest": rendered.json()["digest"],
                },
            ),
        ):
            result = await client.post(ROOT + path, headers=headers, json=body)
            assert result.status_code == 403 and "100.05" not in result.text


async def test_hr05_benefits_advances_claim_receipts_and_repayment(financial_context):
    ctx = financial_context
    for actor in (ctx.maker, ctx.reviewer, ctx.recorder):
        ctx.capabilities[actor.id] = {SENSITIVE, APPROVE}
    service, session = ctx.service, ctx.session
    financial_counts = {
        model: await session.scalar(select(func.count()).select_from(model))
        for model in (Invoice, Payment)
    }
    today = business_today()
    benefit = await service.create_benefit_type(
        BenefitTypeCreateRequest(
            code=f"HR05-{uuid4().hex[:10]}",
            name="Synthetic coverage only",
            category="Test",
            reimbursement_ceiling=Decimal("100.05"),
            reimbursement_currency="XXX",
            allows_advances=True,
        ),
        ctx.maker,
    )
    with pytest.raises(AppException) as own:
        await service.approve_benefit_policy(benefit.id, ctx.maker)
    assert own.value.status_code == 403
    await service.approve_benefit_policy(benefit.id, ctx.reviewer)
    coverage = await service.create_employee_benefit(
        EmployeeBenefitCreateRequest(
            employee_id=ctx.employee.id,
            benefit_type_id=benefit.id,
            effective_from=today,
            effective_to=today,
        ),
        ctx.maker,
    )
    request = EmployeeAdvanceRequest(
        employee_id=ctx.employee.id,
        benefit_assignment_id=coverage.id,
        requested_on=today,
        amount=Decimal("60.03"),
        currency="XXX",
    )
    for outside_change in (
        {"requested_on": today - timedelta(days=1)},
        {"requested_on": today + timedelta(days=1)},
        {"currency": "ZZZ"},
    ):
        with pytest.raises(AppException) as outside_coverage:
            await service.submit_advance(
                request.model_copy(update=outside_change),
                ctx.maker,
                idempotency_key=f"hr05-outside-{uuid4()}",
            )
        assert outside_coverage.value.status_code == 409
    advance = await service.submit_advance(request, ctx.maker, idempotency_key="hr05-advance")
    replay = await service.submit_advance(request, ctx.maker, idempotency_key="hr05-advance")
    assert replay.id == advance.id
    with pytest.raises(AppException) as ceiling:
        await service.submit_advance(
            request.model_copy(update={"amount": Decimal("40.03")}),
            ctx.maker,
            idempotency_key="hr05-over-ceiling",
        )
    assert ceiling.value.status_code == 409
    assert ceiling.value.error_code == "BENEFIT_CEILING_EXCEEDED"
    with pytest.raises(AppException) as maker_approval:
        await service.decide_advance(
            advance.id,
            EmployeeAdvanceDecision(decision="approved"),
            ctx.maker,
        )
    assert maker_approval.value.status_code == 403
    approved = await service.decide_advance(
        advance.id,
        EmployeeAdvanceDecision(decision="approved"),
        ctx.reviewer,
    )
    external = EmployeeAdvanceDisbursement(
        reference="synthetic-external-funding-only",
        occurred_on=today,
        amount=Decimal("60.03"),
        currency="XXX",
        expected_payable_sha256=approved.payable_sha256,
    )
    for funding_change in (
        {"expected_payable_sha256": "0" * 64},
        {"amount": Decimal("60.02")},
        {"currency": "ZZZ"},
    ):
        with pytest.raises(AppException) as mismatch:
            await service.disburse_advance(
                advance.id,
                external.model_copy(update=funding_change),
                ctx.recorder,
            )
        assert mismatch.value.status_code == 409
    with pytest.raises(AppException) as same_reviewer:
        await service.disburse_advance(advance.id, external, ctx.reviewer)
    assert same_reviewer.value.status_code == 403
    funded = await service.disburse_advance(advance.id, external, ctx.recorder)
    assert funded.outstanding == Decimal("60.03")
    assert (await service.disburse_advance(advance.id, external, ctx.recorder)).id == funded.id
    repayment = EmployeeAdvancePayment(
        reference="synthetic-external-repayment-only",
        occurred_on=today,
        amount=Decimal("60.03"),
        currency="XXX",
    )
    recovered = await service.recover_advance(advance.id, repayment, ctx.recorder)
    assert recovered.status == "settled" and recovered.outstanding == Decimal("0.00")
    replay = await service.recover_advance(advance.id, repayment, ctx.recorder)
    assert replay.recovered == Decimal("60.03") and len(replay.recoveries) == 1
    assert await session.scalar(
        select(func.count()).select_from(HrAdvanceRecovery).where(
            HrAdvanceRecovery.advance_id == advance.id
        )
    ) == 1

    # Retained, explicitly synthetic receipt metadata; no storage upload or bytes proof.
    document = HrDocument(
        id=uuid4(),
        employee_id=ctx.employee.id,
        title="Synthetic receipt",
        document_type="reimbursement_receipt",
        category="compensation",
        current_version=1,
    )
    session.add(document)
    await session.flush()
    receipt = HrDocumentVersion(
        id=uuid4(),
        document_id=document.id,
        version_number=1,
        status="active",
        object_key="synthetic/hr05/never-fetched",
        file_name="synthetic.pdf",
        mime_type="application/pdf",
        file_size=1,
        sha256_checksum="1" * 64,
    )
    session.add(receipt)
    await session.commit()
    claim_request = ReimbursementCreateRequest(
        employee_id=ctx.employee.id,
        benefit_assignment_id=coverage.id,
        claim_type=benefit.code,
        claim_date=today,
        amount=Decimal("40.02"),
        currency="XXX",
        description="Synthetic fixture only",
        receipt_document_id=document.id,
        receipt_version_number=1,
    )
    claim = await service.create_reimbursement(
        claim_request, ctx.maker, idempotency_key="hr05-claim"
    )
    assert (
        await service.create_reimbursement(
            claim_request,
            ctx.maker,
            idempotency_key="hr05-claim",
        )
    ).id == claim.id
    approved_claim = ReimbursementDecisionRequest(decision="approved")
    with pytest.raises(AppException) as own_claim:
        await service.decide_reimbursement(claim.id, approved_claim, ctx.maker)
    assert own_claim.value.status_code == 403
    await service.decide_reimbursement(claim.id, approved_claim, ctx.reviewer)
    payable = await service.read_reimbursement_payable(claim.id, ctx.recorder)
    confirmation = ReimbursementDecisionRequest(
        decision="paid",
        settlement_reference="synthetic-external-claim-only",
        expected_payable_sha256=payable.reference_sha256,
        settled_amount=Decimal("40.02"),
        settled_currency="XXX",
    )
    for claim_change in (
        {"expected_payable_sha256": "0" * 64},
        {"settled_amount": Decimal("40.01")},
        {"settled_currency": "ZZZ"},
    ):
        with pytest.raises(AppException) as mismatch:
            await service.decide_reimbursement(
                claim.id,
                confirmation.model_copy(update=claim_change),
                ctx.recorder,
            )
        assert mismatch.value.status_code == 409
    with pytest.raises(AppException) as same_approver:
        await service.decide_reimbursement(claim.id, confirmation, ctx.reviewer)
    assert same_approver.value.status_code == 403
    settled = await service.decide_reimbursement(claim.id, confirmation, ctx.recorder)
    assert settled.status == "paid" and settled.receipt_version_id == receipt.id
    assert (await service.decide_reimbursement(claim.id, confirmation, ctx.recorder)).id == claim.id
    assert (await service.read_reimbursement_payable(claim.id, ctx.recorder)).reference_sha256 == (
        payable.reference_sha256
    )
    ctx.capabilities.clear()
    for read in (
        service.read_advance(advance.id, ctx.recorder),
        service.read_reimbursement_payable(claim.id, ctx.recorder),
    ):
        with pytest.raises(AppException) as revoked:
            await read
        assert revoked.value.status_code == 403
    for model, expected_count in financial_counts.items():
        assert await session.scalar(select(func.count()).select_from(model)) == expected_count
    events = list(
        await session.scalars(
            select(ActivityLog).where(
                ActivityLog.entity_id.in_((advance.id, claim.id)),
                ActivityLog.action.like("hr.advance.%")
                | ActivityLog.action.like("hr.reimbursement.%"),
            )
        )
    )
    actions = [event.action for event in events]
    assert actions.count("hr.advance.submitted") == 1
    assert actions.count("hr.advance.disbursement_recorded") == 1
    assert actions.count("hr.advance.repayment_recorded") == 1
    assert actions.count("hr.reimbursement.paid") == 1
    assert all(event.old_values is None and event.new_values is None for event in events)


async def test_hr05_registered_payroll_receipt_and_reversal_are_synthetic_only(original_payroll):
    """Use HR-04's unchanged disposable fixture; no provider or payment execution."""
    ctx = original_payroll
    session, run = ctx.session, ctx.run
    financial_counts = {
        model: await session.scalar(select(func.count()).select_from(model))
        for model in (Invoice, Payment)
    }
    service = HrService(session)
    term = await service.create_compensation_term(
        CompensationTermCreateRequest(
            employee_id=ctx.employee.id,
            effective_from=ctx.period.period_start,
            base_salary="100.05",
            currency="XXX",
        ),
        ctx.maker,
    )
    await service.decide_compensation_term(
        term.id,
        CompensationTermDecisionRequest(decision="approve"),
        ctx.reviewer,
    )
    await snapshot.calculate_payroll_snapshot(session, run.id, [ctx.employee.id], ctx.maker)
    await snapshot.approve_payroll_snapshot(session, run.id, run.snapshot_digest, ctx.reviewer)
    preview = await export.preview_payroll_export(session, run.id, ctx.reviewer)
    await export.register_payroll_export(
        session,
        run.id,
        PayrollExportConfirmRequest(
            expected_snapshot_digest=run.snapshot_digest,
            expected_csv_sha256=preview.csv_sha256,
        ),
        ctx.reviewer,
    )
    csv_before = await export.download_payroll_export(session, run.id, ctx.reviewer)
    line_id = await session.scalar(
        select(HrPayrollLine.id).where(HrPayrollLine.payroll_run_id == run.id)
    )
    line = await session.get(HrPayrollLine, line_id)
    original_amounts = (line.gross_encrypted, line.deductions_encrypted, line.net_encrypted)
    retro = await service.create_compensation_term(
        CompensationTermCreateRequest(
            employee_id=ctx.employee.id,
            effective_from=date(2000, 1, 2),
            base_salary="101.05",
            currency="XXX",
        ),
        ctx.maker,
    )
    with pytest.raises(AppException) as locked:
        await service.decide_compensation_term(
            retro.id,
            CompensationTermDecisionRequest(decision="approve"),
            ctx.reviewer,
        )
    assert locked.value.status_code == 409
    assert (await session.get(HrCompensationTerm, retro.id)).approval_status == "proposed"
    await session.refresh(line)
    assert original_amounts == (line.gross_encrypted, line.deductions_encrypted, line.net_encrypted)
    paid = PayrollSettlementRequest(
        event_id=uuid4(),
        payment_reference=line_id,
        expected_csv_sha256=preview.csv_sha256,
        kind="paid",
        amount="90.04",
        occurred_on=ctx.period.pay_date,
        evidence_reference="synthetic-external-confirmation-only",
    )
    path = f"{ROOT}/payroll/runs/{run.id}/settlements"
    async with _client() as client:
        headers = _auth(await _login(client, ctx.reviewer.email, "synthetic-hr04-only"))
        result = await client.post(
            path + "/events", headers=headers, json=paid.model_dump(mode="json")
        )
        assert result.status_code == 200 and result.headers["cache-control"] == "no-store"
        reversal = paid.model_copy(
            update={
                "event_id": uuid4(),
                "kind": "reversed",
                "reverses_event_id": paid.event_id,
                "evidence_reference": "synthetic-external-reversal-only",
            }
        )
        for _ in range(2):
            result = await client.post(
                path + "/events", headers=headers, json=reversal.model_dump(mode="json")
            )
            assert result.status_code == 200
        summary = await client.get(path, headers=headers)
        assert summary.status_code == 200
        assert summary.json()["net_paid"] == "0.00"
        assert summary.json()["outstanding"] == "90.04"
        assert summary.json()["payments"][0]["status"] == "reversed"
    assert await session.scalar(
        select(func.count()).select_from(HrPayrollSettlementEvent).where(
            HrPayrollSettlementEvent.run_id == run.id
        )
    ) == 2
    assert await export.download_payroll_export(session, run.id, ctx.reviewer) == csv_before
    assert run.status == "approved" and ctx.period.status == "locked"
    stored = await session.get(HrPayrollSettlementEvent, reversal.event_id)
    assert stored.reverses_event_id == paid.event_id
    assert "90.04" not in stored.amount_encrypted
    assert "synthetic-external-reversal-only" not in stored.evidence_encrypted
    assert (
        await settlement.summarize_payroll_settlements(session, run.id, ctx.reviewer)
    ).net_paid == (Decimal("0.00"))
    for model, expected_count in financial_counts.items():
        assert await session.scalar(select(func.count()).select_from(model)) == expected_count
