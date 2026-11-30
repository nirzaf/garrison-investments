"""CFG-06 uses synthetic balances and stored review fixtures, never an HR roster."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrEmployee,
    HrEmploymentHistory,
    HrLeaveAccrual,
    HrLeaveEntitlementBaseline,
    HrLeaveLedger,
    HrLeavePolicy,
    HrLeaveRequest,
    HrLeaveType,
)
from app.models.user import User
from app.schemas.hr import LeaveEntitlementBaselineApplyRequest, LeaveEntitlementBaselineRequest
from app.services import hr_leave_accrual, hr_workforce_service
from app.services.hr_workforce_service import HrWorkforceService
from app.utils.exceptions import AppException
from app.utils.security import create_access_token, utc_now

DAY = date(2099, 6, 15)
BASE = "/api/v1/hr/leave/entitlement-baseline"
pytestmark = pytest.mark.asyncio


@dataclass
class BaselineContext:
    client: httpx.AsyncClient
    maker: User
    reviewer: User
    worker: User
    technical: User
    employee: HrEmployee
    namesake: HrEmployee
    leave_type: HrLeaveType
    policy: HrLeavePolicy
    taken: HrLeaveRequest

    def headers(self, actor: User | None = None) -> dict[str, str]:
        actor = actor or self.maker
        token, _ = create_access_token(actor.id, actor.role)
        return {"Authorization": f"Bearer {token}"}

    def payload(self, **overrides: object) -> dict:
        return {
            "employee_id": str(self.employee.id),
            "leave_type_id": str(self.leave_type.id),
            "year": DAY.year,
            "as_of_date": DAY.isoformat(),
            "verified_balance": "2.00",
            "recognized_due_dates": [f"{DAY.year}-01-01"],
            "supporting_reference": "SYNTHETIC-CFG06/roster-review/rev-1",
            **overrides,
        }

    async def preview(self, **overrides: object) -> dict:
        response = await self.client.post(
            f"{BASE}/preview", headers=self.headers(), json=self.payload(**overrides)
        )
        assert response.status_code == 200, response.text
        return response.json()

    async def apply(self, digest: str, *, actor: User | None = None, **overrides: object):
        return await self.client.post(
            f"{BASE}/apply", headers=self.headers(actor),
            json={**self.payload(**overrides), "expected_digest": digest},
        )


@pytest.fixture
async def baseline(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest,
) -> AsyncIterator[BaselineContext]:
    first_year_casual = getattr(request, "param", None) == "casual_first_year"
    settings = get_settings()
    url = make_url(settings.database_url)
    assert settings.app_env == "test" and settings.log_purge_enabled is False
    assert settings.hr_scheduled_leave_policy_ids == []
    assert url.host in {"127.0.0.1", "localhost"} and url.database and "test" in url.database
    await engine.dispose()
    assert await check_database(), "CFG-06 requires a disposable local PostgreSQL test database."
    monkeypatch.setattr(hr_workforce_service, "business_today", lambda: DAY)
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: DAY)

    def no_email(*_args, **_kwargs):
        pytest.fail("Baseline reconciliation must not dispatch email.")

    monkeypatch.setattr("app.services.notification_service.send_email_notification.delay", no_email)
    async with AsyncSessionLocal() as session:
        actors = [
            User(
                id=uuid4(), email=f"cfg06-{uuid4().hex}@example.test",
                full_name="Synthetic CFG06 actor", role=role, is_active=True,
                must_change_password=False,
            )
            for role in ["hr_manager", "hr_manager", "quantity_surveyor", "super_admin"]
        ]
        session.add_all(actors)
        await session.flush()
        maker, reviewer, worker, technical = actors
        employees = [
            HrEmployee(
                id=uuid4(), employee_code=f"CFG06-{uuid4().hex[:12]}",
                user_id=worker.id if index == 0 else None,
                first_name="Synthetic", last_name="Namesake", full_name="Synthetic Namesake",
                employment_status="active", employment_category="permanent",
                join_date=date(2099, 1, 31) if first_year_casual else date(2097, 1, 1),
            )
            for index in range(2)
        ]
        leave_type = HrLeaveType(
            id=uuid4(), code=f"CFG06-{uuid4().hex[:12]}", name="Synthetic CFG06 annual",
            is_paid=True, is_active=True, policy_required=True,
        )
        session.add_all([*employees, leave_type])
        await session.flush()
        employee, namesake = employees
        session.add_all([
            HrEmploymentHistory(
                employee_id=row.id, change_type="created", effective_date=row.join_date,
                new_snapshot={"employment_status": "active", "employment_category": "permanent"},
                reason="Synthetic CFG06 employment history", actor_user_id=maker.id,
            )
            for row in employees
        ])
        policy = HrLeavePolicy(
            id=uuid4(), code=f"CFG06-{uuid4().hex[:12]}", name="Synthetic stored review fixture",
            leave_type_id=leave_type.id, annual_entitlement_days=Decimal("14.00"),
            accrual_frequency="annual", max_carry_forward_days=Decimal("0.00"),
            expire_excess_on_rollover=True, allow_negative_balance=False, is_active=True,
            status="approved", created_by_id=maker.id, approved_by_id=reviewer.id,
            approved_at=utc_now() - timedelta(days=3), effective_from=date(2097, 1, 1),
            effective_to=date(2100, 12, 31), entitlement_rules={
                "profile": "garrisons_annual_v1",
                "source_reference": "SYNTHETIC-CFG06/policy/rev-1; not company approval",
                "calendar_year_basis": "calendar_join_year",
                "service_start_rule": "current_continuous_employment_only",
                "rehire_rule": "current_period_only",
                "completed_month_rule": "clamp_from_original_start",
                "second_year_brackets": [{
                    "from_month": 1, "from_day": 1, "through_month": 12,
                    "through_day": 31, "days": "8.00",
                }],
                "seven_day_block_basis": "calendar_days",
            },
        )
        if first_year_casual:
            policy.entitlement_rules = {
                key: value for key, value in (policy.entitlement_rules or {}).items()
                if key not in {"second_year_brackets", "seven_day_block_basis"}
            }
            policy.entitlement_rules["profile"] = "garrisons_casual_v1"
            policy.annual_entitlement_days = Decimal("7.00")
            policy.accrual_frequency = "monthly"
        taken = HrLeaveRequest(
            id=uuid4(), employee_id=employee.id, leave_type_id=leave_type.id,
            start_date=DAY - timedelta(days=2), end_date=DAY - timedelta(days=1),
            days_requested=Decimal("2.00"), reason="Synthetic existing approved absence",
            status="approved", requested_by_id=worker.id, decided_by_id=reviewer.id,
            decided_at=utc_now() - timedelta(days=2),
        )
        session.add_all([policy, taken])
        await session.flush()
        session.add_all([
            HrLeaveLedger(
                employee_id=row.id, leave_type_id=leave_type.id, leave_year=DAY.year,
                entry_type="opening_balance", days_delta=Decimal("5.00"),
                reason="Synthetic pre-existing credit; not inferred from policy",
                actor_user_id=maker.id, created_at=utc_now() - timedelta(days=3),
            )
            for row in employees
        ])
        session.add(HrLeaveLedger(
            employee_id=employee.id, leave_type_id=leave_type.id, leave_year=DAY.year,
            entry_type="taken", days_delta=Decimal("-2.00"), reference_request_id=taken.id,
            reason="Synthetic existing approved debit", actor_user_id=reviewer.id,
            created_at=utc_now() - timedelta(days=2),
        ))
        await session.commit()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()), base_url="http://testserver"
        ) as client:
            yield BaselineContext(
                client, maker, reviewer, worker, technical, employee, namesake,
                leave_type, policy, taken,
            )
    finally:
        await engine.dispose()


async def counts(baseline: BaselineContext) -> tuple[int, int, int]:
    models: tuple[
        type[HrLeaveLedger] | type[HrLeaveEntitlementBaseline] | type[HrLeaveAccrual], ...
    ] = (HrLeaveLedger, HrLeaveEntitlementBaseline, HrLeaveAccrual)
    async with AsyncSessionLocal() as session:
        values = [
            int(await session.scalar(select(func.count(model.id)).where(
                model.employee_id == baseline.employee.id,
                model.leave_type_id == baseline.leave_type.id,
            )) or 0)
            for model in models
        ]
        return values[0], values[1], values[2]


async def test_saved_baseline_replay_requires_its_reviewing_actor(baseline: BaselineContext):
    preview = await baseline.preview()
    applied = await baseline.apply(preview["digest"])
    assert applied.status_code == 200, applied.text
    before = await counts(baseline)
    replay = await baseline.apply(preview["digest"], actor=baseline.reviewer)
    assert replay.status_code == 409, replay.text
    assert replay.json()["error_code"] == "LEAVE_ENTITLEMENT_BASELINE_EXISTS"
    assert await counts(baseline) == before


async def test_unapplied_baseline_digest_is_bound_to_the_previewing_actor(
    baseline: BaselineContext,
):
    preview = await baseline.preview()
    response = await baseline.apply(preview["digest"], actor=baseline.reviewer)
    assert response.status_code == 409, response.text
    assert response.json()["error_code"] == "LEAVE_BASELINE_PREVIEW_CHANGED"
    assert await counts(baseline) == (2, 0, 0)


@pytest.mark.parametrize("operation", ["preview", "apply"])
@pytest.mark.parametrize("actor_state", ["worker", "technical", "disabled", "deleted"])
async def test_baseline_service_enforces_actor_authority(
    baseline: BaselineContext, operation: str, actor_state: str,
):
    preview = await baseline.preview()
    actor = baseline.worker if actor_state == "worker" else baseline.technical
    if actor_state in {"disabled", "deleted"}:
        actor = User(
            id=baseline.maker.id, role="hr_manager", is_active=actor_state != "disabled",
            deleted_at=utc_now() if actor_state == "deleted" else None,
        )
    before = await counts(baseline)
    async with AsyncSessionLocal() as session:
        service = HrWorkforceService(session)
        with pytest.raises(AppException) as denied:
            if operation == "preview":
                await service.preview_leave_entitlement_baseline(
                    LeaveEntitlementBaselineRequest(**baseline.payload()), actor
                )
            else:
                await service.apply_leave_entitlement_baseline(
                    LeaveEntitlementBaselineApplyRequest(
                        **baseline.payload(), expected_digest=preview["digest"]
                    ), actor,
                )
        assert denied.value.status_code == 403
    assert await counts(baseline) == before


async def test_baseline_preview_apply_receipt_and_readback_are_exact_and_idempotent(
    baseline: BaselineContext,
):
    before = await counts(baseline)
    preview = await baseline.preview()
    assert preview["current_balance"] == "3.00"
    assert preview["adjustment_days"] == "-1.00"
    assert await counts(baseline) == before
    attempts = await asyncio.gather(*(baseline.apply(preview["digest"]) for _ in range(2)))
    assert [response.status_code for response in attempts] == [200, 200]
    receipt_ids = {response.json()["receipt_id"] for response in attempts}
    assert len(receipt_ids) == 1
    assert await counts(baseline) == (3, 1, 0)
    readback = await baseline.client.get(
        f"/api/v1/hr/leave/balances/{baseline.employee.id}", headers=baseline.headers(),
        params={"leave_year": DAY.year},
    )
    assert readback.status_code == 200, readback.text
    assert readback.json()["employee_id"] == str(baseline.employee.id)
    balance = next(row for row in readback.json()["items"] if
                   row["leave_type_id"] == str(baseline.leave_type.id))
    assert balance["leave_year"] == DAY.year and balance["balance_days"] == "2.00"
    assert balance["entitlement_status"] == "configured"
    accrual_payload = {
        "employee_id": str(baseline.employee.id),
        "leave_type_id": str(baseline.leave_type.id), "year": DAY.year,
    }
    for operation in ["preview", "apply", "apply"]:
        response = await baseline.client.post(
            f"/api/v1/hr/leave/accrual/{operation}", headers=baseline.headers(),
            json={**accrual_payload, **({"expected_digest": preview["digest"]}
                                      if operation == "apply" else {})},
        )
        if operation == "preview":
            assert response.status_code == 200, response.text
            assert response.json()["outcome"] == "baseline_recognized"
            assert response.json()["days"] == "0.00"
        else:
            assert response.status_code == 409, response.text
            assert response.json()["detail"] == (
                "This managed entitlement does not need another credit."
            )
    assert await counts(baseline) == (3, 1, 0)
    async with AsyncSessionLocal() as session:
        receipt = await session.get(HrLeaveEntitlementBaseline, UUID(next(iter(receipt_ids))))
        assert receipt is not None and receipt.reviewed_by_id == baseline.maker.id
        assert receipt.plan_digest == preview["digest"]
        assert receipt.ledger_digest != receipt.plan_digest
        request = await session.get(HrLeaveRequest, baseline.taken.id)
        assert request is not None and request.status == "approved"
        assert request.record_revision == baseline.taken.record_revision
        assert await session.scalar(select(func.count(ActivityLog.id)).where(
            ActivityLog.entity_id == receipt.id,
            ActivityLog.action == "hr.leave_entitlement_baseline.reconciled",
        )) == 1


async def test_preview_cannot_be_applied_to_a_namesake_employee(baseline: BaselineContext):
    preview = await baseline.preview()
    denied = await baseline.apply(preview["digest"], employee_id=str(baseline.namesake.id))
    assert denied.status_code == 409, denied.text
    assert denied.json()["error_code"] == "LEAVE_BASELINE_PREVIEW_CHANGED"
    async with AsyncSessionLocal() as session:
        assert await session.scalar(select(HrLeaveEntitlementBaseline.id).where(
            HrLeaveEntitlementBaseline.employee_id.in_([baseline.employee.id, baseline.namesake.id])
        )) is None
    assert await counts(baseline) == (2, 0, 0)


@pytest.mark.parametrize("overrides", [
    {"recognized_due_dates": []},
    {"supporting_reference": "SYNTHETIC-CFG06/roster-review/rev-2"},
    {"verified_balance": "1.00"},
])
async def test_conflicting_roster_row_cannot_replace_a_saved_baseline(
    baseline: BaselineContext, overrides: dict,
):
    preview = await baseline.preview()
    applied = await baseline.apply(preview["digest"])
    assert applied.status_code == 200, applied.text
    response = await baseline.apply(preview["digest"], **overrides)
    assert response.status_code == 409, response.text
    assert response.json()["error_code"] == "LEAVE_ENTITLEMENT_BASELINE_EXISTS"
    assert await counts(baseline) == (3, 1, 0)


@pytest.mark.parametrize("baseline", ["casual_first_year"], indirect=True)
async def test_casual_baseline_suppresses_only_recognized_service_months(
    baseline: BaselineContext,
):
    recognized = ["2099-02-28", "2099-03-31"]
    preview = await baseline.preview(recognized_due_dates=recognized)
    applied = await baseline.apply(preview["digest"], recognized_due_dates=recognized)
    assert applied.status_code == 200, applied.text
    for month in [2, 3, 4]:
        payload = {
            "employee_id": str(baseline.employee.id),
            "leave_type_id": str(baseline.leave_type.id), "year": DAY.year, "month": month,
        }
        response = await baseline.client.post(
            "/api/v1/hr/leave/accrual/preview", headers=baseline.headers(), json=payload,
        )
        assert response.status_code == 200, response.text
        if month in {2, 3}:
            assert response.json()["outcome"] == "baseline_recognized"
            assert response.json()["days"] == "0.00"
        else:
            assert response.json()["outcome"] == "preview"
            assert response.json()["days"] == "0.50"
            for _ in range(2):
                applied = await baseline.client.post(
                    "/api/v1/hr/leave/accrual/apply", headers=baseline.headers(),
                    json={**payload, "expected_digest": response.json()["digest"]},
                )
                assert applied.status_code == 200, applied.text
    assert await counts(baseline) == (4, 1, 1)


@pytest.mark.parametrize("policy_state", ["draft", "inactive", "incomplete"])
async def test_baseline_remains_blocked_without_an_approved_complete_policy(
    baseline: BaselineContext, policy_state: str,
):
    async with AsyncSessionLocal() as session:
        policy = await session.get(HrLeavePolicy, baseline.policy.id)
        assert policy is not None
        original_rules = policy.entitlement_rules
        if policy_state == "draft":
            policy.status = "draft"
            policy.approved_at = None
            policy.approved_by_id = None
        elif policy_state == "inactive":
            policy.is_active = False
        else:
            policy.entitlement_rules = {"profile": "garrisons_annual_v1"}
        await session.commit()
    try:
        response = await baseline.client.post(
            f"{BASE}/preview", headers=baseline.headers(), json=baseline.payload(),
        )
        assert response.status_code == 409, response.text
        assert await counts(baseline) == (2, 0, 0)
    finally:
        if policy_state == "incomplete":
            # Leave the shared disposable database with a serializable policy.
            async with AsyncSessionLocal.begin() as session:
                policy = await session.get_one(HrLeavePolicy, baseline.policy.id)
                policy.entitlement_rules = original_rules


@pytest.mark.parametrize("change", ["ledger", "employee_revision", "policy_revision"])
async def test_baseline_rechecks_preview_inputs_at_apply(baseline: BaselineContext, change: str):
    preview = await baseline.preview()
    async with AsyncSessionLocal() as session:
        if change == "ledger":
            session.add(HrLeaveLedger(
                employee_id=baseline.employee.id, leave_type_id=baseline.leave_type.id,
                leave_year=DAY.year, entry_type="adjustment", days_delta=Decimal("-0.50"),
                reason="Synthetic concurrent pre-review correction",
                actor_user_id=baseline.maker.id,
            ))
        elif change == "employee_revision":
            employee = await session.get(HrEmployee, baseline.employee.id)
            assert employee is not None
            employee.record_revision += 1
        else:
            policy = await session.get(HrLeavePolicy, baseline.policy.id)
            assert policy is not None
            policy.entitlement_rules = {**(policy.entitlement_rules or {}),
                                        "source_reference": "SYNTHETIC-CFG06/policy/rev-2"}
        await session.commit()
    before = await counts(baseline)
    denied = await baseline.apply(preview["digest"])
    assert denied.status_code == 409, denied.text
    assert denied.json()["error_code"] == "LEAVE_BASELINE_PREVIEW_CHANGED"
    assert await counts(baseline) == before


@pytest.mark.parametrize("change", ["employee_revision", "policy_revision"])
async def test_baseline_apply_refreshes_cached_rows_after_locks(
    baseline: BaselineContext, change: str,
):
    async with AsyncSessionLocal() as session:
        cached_employee = await session.get(HrEmployee, baseline.employee.id)
        cached_policy = await session.get(HrLeavePolicy, baseline.policy.id)
        assert cached_employee is not None and cached_policy is not None
        service = HrWorkforceService(session)
        preview = await service.preview_leave_entitlement_baseline(
            LeaveEntitlementBaselineRequest(**baseline.payload()), baseline.maker,
        )
        assert preview.digest
        async with AsyncSessionLocal() as concurrent:
            if change == "employee_revision":
                employee = await concurrent.get(HrEmployee, baseline.employee.id)
                assert employee is not None
                employee.record_revision += 1
            else:
                policy = await concurrent.get(HrLeavePolicy, baseline.policy.id)
                assert policy is not None
                policy.entitlement_rules = {**(policy.entitlement_rules or {}),
                                            "source_reference": "SYNTHETIC-CFG06/policy/rev-2"}
            await concurrent.commit()
        with pytest.raises(AppException) as changed:
            await service.apply_leave_entitlement_baseline(
                LeaveEntitlementBaselineApplyRequest(
                    **baseline.payload(), expected_digest=preview.digest,
                ), baseline.maker,
            )
        assert changed.value.error_code == "LEAVE_BASELINE_PREVIEW_CHANGED"
    assert await counts(baseline) == (2, 0, 0)


@pytest.mark.parametrize("overrides, status", [
    ({"employee_id": "Synthetic Namesake"}, 422),
    ({"employee_id": "worker@example.test"}, 422),
    ({"employee_id": str(uuid4())}, 404),
    ({"recognized_due_dates": ["2099-01-01", "2099-01-01"]}, 422),
    ({"recognized_due_dates": ["2099-02-01"]}, 422),
    ({"recognized_due_dates": ["2100-01-01"]}, 422),
    ({"verified_balance": "-1.00"}, 422),
    ({"verified_balance": "4.00"}, 409),
    ({"supporting_reference": "   "}, 422),
    ({"as_of_date": (DAY - timedelta(days=1)).isoformat()}, 409),
    ({"as_of_date": (DAY + timedelta(days=1)).isoformat()}, 422),
    ({"year": DAY.year - 1}, 422),
])
async def test_baseline_rejects_unverified_or_conflicting_rows(
    baseline: BaselineContext, overrides: dict, status: int,
):
    before = await counts(baseline)
    response = await baseline.client.post(
        f"{BASE}/preview", headers=baseline.headers(), json=baseline.payload(**overrides)
    )
    assert response.status_code == status, response.text
    assert await counts(baseline) == before


@pytest.mark.parametrize("actor_name", ["worker", "technical"])
async def test_baseline_api_and_balance_readback_remain_hr_scoped(
    baseline: BaselineContext, actor_name: str,
):
    headers = baseline.headers(getattr(baseline, actor_name))
    expected_status = 401 if actor_name == "technical" else 403
    for operation in ["preview", "apply"]:
        response = await baseline.client.post(
            f"{BASE}/{operation}", headers=headers,
            json={**baseline.payload(), **({"expected_digest": "a" * 64}
                                          if operation == "apply" else {})},
        )
        assert response.status_code == expected_status, response.text
    response = await baseline.client.get(
        f"/api/v1/hr/leave/balances/{baseline.employee.id}", headers=headers,
        params={"leave_year": DAY.year},
    )
    assert response.status_code == expected_status, response.text
    assert await counts(baseline) == (2, 0, 0)
