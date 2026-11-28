"""GARR-74 / 60-finding HR-02: synthetic version isolation, never CFG-10 approval.

Service commits use savepoints inside a transaction that always rolls back.
Exact-actor capability and time/leave mocks neither grant roles nor supply
company policy, jurisdiction, source evidence or correction authority.
"""

import hashlib
import json
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import check_database, engine
from app.models.hr import HrCompensationTerm, HrEmployee, HrEmploymentHistory, HrPayrollPolicy
from app.models.user import User
from app.schemas.hr import (
    PayrollControlledPolicyRecord,
    PayrollPeriodCreateRequest,
    PayrollPolicyCreateRequest,
    PayrollPolicyDraftUpdateRequest,
    PayrollRunCreateRequest,
    PayrollSourceEvidenceRequest,
)
from app.services import hr_payroll_snapshot as snapshot
from app.services.hr_crypto import decrypt_hr_value, encrypt_hr_value
from app.services.hr_workforce_service import HrWorkforceService
from app.utils import permissions
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool
from tests.test_hr_payroll_policy_validation import _example, _rules


@pytest.fixture
async def version_context(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[SimpleNamespace]:
    if not await check_database():
        pytest.skip("disposable PostgreSQL is unavailable")
    catalogue = deepcopy(permissions.ROLE_PERMISSIONS)
    actors = [
        User(
            id=uuid4(),
            email=f"hr02-{uuid4().hex}@example.invalid",
            full_name="Synthetic HR02 actor",
            role="hr_manager",
            is_active=True,
        )
        for _ in range(2)
    ]
    original = permissions.has_permission
    gated = {
        permissions.PERMISSION_HR_PAYROLL_PREPARE,
        permissions.PERMISSION_HR_PAYROLL_APPROVE,
        permissions.PERMISSION_HR_PAYROLL_SENSITIVE,
    }

    def fixture_capability(actor: User, permission: str) -> bool:
        if permission in gated:
            return actor.id in {user.id for user in actors}
        return original(actor, permission)

    monkeypatch.setattr(permissions, "has_permission", fixture_capability)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        policy_ids: list[UUID] = []
        try:
            async with AsyncSession(
                bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            ) as session:
                employee = HrEmployee(
                    id=uuid4(),
                    employee_code=f"HR02-{uuid4().hex[:12]}",
                    first_name="Synthetic",
                    last_name="Version",
                    full_name="Synthetic Version",
                    employment_status="active",
                    employment_category="permanent",
                    join_date=date(2000, 1, 1),
                )
                session.add_all([*actors, employee])
                await session.flush()
                term = HrCompensationTerm(
                    id=uuid4(),
                    employee_id=employee.id,
                    effective_from=date(2000, 1, 1),
                    currency="XXX",
                    pay_frequency="monthly",
                    approval_status="approved",
                    base_salary_encrypted=encrypt_hr_value("100.05"),
                    base_salary_masked="***",
                    proposed_by_id=actors[0].id,
                    approved_by_id=actors[1].id,
                    approved_at=utc_now(),
                )
                session.add_all(
                    [
                        term,
                        HrEmploymentHistory(
                            employee_id=employee.id,
                            change_type="created",
                            effective_date=employee.join_date,
                            new_snapshot={
                                "employment_status": "active",
                                "employment_category": "permanent",
                            },
                            actor_user_id=actors[0].id,
                        ),
                    ]
                )
                await session.flush()
                yield SimpleNamespace(
                    session=session,
                    maker=actors[0],
                    reviewer=actors[1],
                    employee=employee,
                    term=term,
                    policy_ids=policy_ids,
                )
        finally:
            await transaction.rollback()
        remaining = await connection.execute(
            select(func.count())
            .select_from(HrPayrollPolicy)
            .where(HrPayrollPolicy.id.in_(policy_ids))
        )
        assert remaining.scalar_one() == 0
    assert permissions.ROLE_PERMISSIONS == catalogue
    assert all(permissions.roles_with_permission(key) == set() for key in gated)


async def test_separate_policy_version_preserves_frozen_snapshot_and_reviewed_sources(
    version_context: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ctx = version_context
    service = HrWorkforceService(ctx.session)
    record = {
        "document_reference": "SYNTHETIC-HR02-NOT-APPROVED",
        "version": "fixture-v1",
        "effective_from": "2000-01-01",
        "approval_reference": "SYNTHETIC-NO-AUTHORITY",
        "worked_examples": [_example()],
    }
    wrong = {**record, "worked_examples": [_example(expected_net="90.04")]}
    policy = await service.create_payroll_policy(
        PayrollPolicyCreateRequest(
            code=f"HR02-{uuid4().hex[:12]}",
            name="Synthetic version only",
            rules_json=_rules(),
            controlled_record=PayrollControlledPolicyRecord.model_validate(wrong),
        ),
        ctx.maker,
    )
    ctx.policy_ids.append(policy.id)
    assert policy.is_approved is False
    first_revision = policy.updated_at
    with pytest.raises(AppException) as mismatch:
        await service.approve_payroll_policy(
            policy.id, ctx.reviewer, expected_updated_at=first_revision
        )
    assert (mismatch.value.status_code, mismatch.value.error_code) == (
        422,
        "PAYROLL_EXAMPLE_MISMATCH",
    )
    await ctx.session.refresh(policy)
    assert policy.is_approved is False
    assert policy.second_approved_by_id is policy.approved_at is None
    update = PayrollPolicyDraftUpdateRequest(
        name=policy.name,
        rules_json=_rules(),
        controlled_record=PayrollControlledPolicyRecord.model_validate(record),
        expected_updated_at=first_revision,
    )
    with pytest.raises(AppException) as foreign_edit:
        await service.update_payroll_policy_draft(policy.id, update, ctx.reviewer)
    assert foreign_edit.value.status_code == 403
    await service.update_payroll_policy_draft(policy.id, update, ctx.maker)
    revision = policy.updated_at
    assert revision != first_revision
    with pytest.raises(AppException) as stale:
        await service.approve_payroll_policy(
            policy.id, ctx.reviewer, expected_updated_at=first_revision
        )
    assert (stale.value.status_code, stale.value.error_code) == (409, "PAYROLL_POLICY_REVIEW_STALE")
    with pytest.raises(AppException) as self_review:
        await service.approve_payroll_policy(policy.id, ctx.maker, expected_updated_at=revision)
    assert (self_review.value.status_code, self_review.value.error_code) == (
        409,
        "DUAL_APPROVAL_REQUIRED",
    )
    await service.approve_payroll_policy(policy.id, ctx.reviewer, expected_updated_at=revision)
    assert policy.is_approved and policy.second_approved_by_id == ctx.reviewer.id

    period = await service.create_payroll_period(
        PayrollPeriodCreateRequest(
            period_code=f"HR02-{uuid4().hex[:12]}",
            period_start=date(2000, 1, 1),
            period_end=date(2000, 1, 31),
            pay_date=date(2000, 2, 1),
        ),
        ctx.maker,
    )
    run = await service.create_payroll_run(
        PayrollRunCreateRequest(
            payroll_period_id=period.id,
            policy_id=policy.id,
        ),
        ctx.maker,
    )
    time_csv, leave_csv = b"synthetic-time-evidence\n", b"synthetic-leave-evidence\n"
    sources = PayrollSourceEvidenceRequest(
        time_sha256=hashlib.sha256(time_csv).hexdigest(),
        leave_sha256=hashlib.sha256(leave_csv).hexdigest(),
    )
    time = AsyncMock(
        return_value=(
            SimpleNamespace(
                csv_sha256=sources.time_sha256,
                regular_hours=Decimal("1.00"),
                overtime_hours=Decimal("0.00"),
            ),
            time_csv,
        )
    )
    leave = AsyncMock(
        return_value=(
            SimpleNamespace(
                csv_sha256=sources.leave_sha256,
                paid_days=Decimal("0.00"),
                unpaid_days=Decimal("0.00"),
            ),
            leave_csv,
        )
    )
    monkeypatch.setattr(snapshot, "reconcile_payroll_time_inputs", time)
    monkeypatch.setattr(snapshot, "reconcile_payroll_leave_inputs", leave)
    roster = [ctx.employee.id]
    await snapshot.calculate_payroll_snapshot(
        ctx.session, run.id, roster, ctx.maker, source_evidence=sources
    )
    encrypted, digest = run.snapshot_encrypted, run.snapshot_digest
    assert encrypted and digest
    frozen = json.loads(decrypt_hr_value(encrypted) or "")
    assert frozen["controlled_policy_record"] == record
    assert frozen["terms"] == {str(ctx.employee.id): str(ctx.term.id)}
    assert frozen["source_csvs"] == {"time": time_csv.decode(), "leave": leave_csv.decode()}
    viewed = await snapshot.read_payroll_snapshot(ctx.session, run.id, ctx.reviewer)
    assert (viewed.currency, viewed.gross, viewed.deductions, viewed.net) == (
        "XXX",
        Decimal("100.05"),
        Decimal("10.00"),
        Decimal("90.05"),
    )

    second = await service.create_payroll_policy(
        PayrollPolicyCreateRequest(
            code=f"HR02-{uuid4().hex[:12]}",
            name="Synthetic separate version",
            rules_json=_rules(),
            controlled_record=PayrollControlledPolicyRecord.model_validate(
                {**record, "version": "fixture-v2"}
            ),
        ),
        ctx.maker,
    )
    ctx.policy_ids.append(second.id)
    await service.approve_payroll_policy(
        second.id, ctx.reviewer, expected_updated_at=second.updated_at
    )
    with pytest.raises(AppException) as locked_policy:
        await service.update_payroll_policy_draft(
            policy.id,
            update.model_copy(update={"expected_updated_at": policy.updated_at}),
            ctx.maker,
        )
    assert locked_policy.value.status_code == 409
    await snapshot.calculate_payroll_snapshot(
        ctx.session, run.id, roster, ctx.maker, source_evidence=sources
    )
    assert (await snapshot.read_payroll_snapshot(ctx.session, run.id, ctx.reviewer)) == viewed
    with pytest.raises(AppException) as changed_roster:
        await snapshot.calculate_payroll_snapshot(
            ctx.session, run.id, [uuid4()], ctx.maker, source_evidence=sources
        )
    assert changed_roster.value.status_code == 409
    with pytest.raises(AppException) as maker_approval:
        await snapshot.approve_payroll_snapshot(ctx.session, run.id, digest, ctx.maker)
    assert maker_approval.value.status_code == 403
    with pytest.raises(AppException) as wrong_digest:
        await snapshot.approve_payroll_snapshot(ctx.session, run.id, "0" * 64, ctx.reviewer)
    assert wrong_digest.value.status_code == 409
    await snapshot.approve_payroll_snapshot(ctx.session, run.id, digest, ctx.reviewer)
    assert run.status == "approved" and period.status == "locked"
    assert (run.snapshot_encrypted, run.snapshot_digest) == (encrypted, digest)
    assert json.loads(decrypt_hr_value(run.snapshot_encrypted) or "") == frozen
    assert time.await_count == leave.await_count == 2
    for source in (time, leave):
        source.assert_awaited_with(ctx.session, period, set(roster))
