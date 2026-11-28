"""CFG-09: synthetic scheduling evidence, never an actual policy activation."""

import asyncio
import json
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.hr import HrEmployee, HrLeaveAccrual, HrLeaveLedger, HrLeavePolicy, HrLeaveType
from app.models.user import User
from app.services import hr_leave_accrual, hr_service, hr_workforce_service
from app.tasks import maintenance
from app.utils.security import create_access_token, utc_now

pytestmark = pytest.mark.asyncio
BASE = "/api/v1/hr"


@dataclass
class ScheduleContext:
    client: httpx.AsyncClient
    maker: User
    reviewer: User
    worker: User
    technical: User
    today: date = date(2096, 6, 15)
    selected: list[UUID] = field(default_factory=list)

    def headers(self, actor: User | None = None) -> dict[str, str]:
        actor = actor or self.maker
        token, _ = create_access_token(actor.id, actor.role)
        return {"Authorization": f"Bearer {token}"}

    async def create(self, path: str, body: dict) -> dict:
        response = await self.client.post(
            f"{BASE}/{path}", headers=self.headers(), json=body,
        )
        assert response.status_code == 201, response.text
        return response.json()

    async def employee(self, joined: date, category: str = "permanent") -> UUID:
        row = await self.create("employees", {
            "employee_code": f"CFG09-{uuid4().hex[:12]}",
            "first_name": "Synthetic", "last_name": "CFG09",
            "employment_status": "active", "employment_category": category,
            "join_date": joined.isoformat(),
        })
        employee_id = UUID(row["id"])
        return employee_id

    async def policy(
        self, *, profile: str = "garrisons_annual_v1", leave_type_id: UUID | None = None,
        category: str | None = "permanent", approved: bool = True,
        effective_from: date | None = None, effective_to: date | None = None,
    ) -> tuple[UUID, UUID]:
        if leave_type_id is None:
            leave_type = await self.create("leave/types", {
                "code": f"CFG09-{uuid4().hex[:12]}", "name": "Synthetic CFG09 leave",
            })
            assert leave_type["is_active"] is False
            leave_type_id = UUID(leave_type["id"])
        rules: dict = {
            "profile": profile,
            "source_reference": "SYNTHETIC-CFG09/rev-1; not company policy or approval",
            "calendar_year_basis": "calendar_join_year",
            "service_start_rule": "current_continuous_employment_only",
            "rehire_rule": "current_period_only",
            "completed_month_rule": "clamp_from_original_start",
        }
        annual = profile == "garrisons_annual_v1"
        if annual:
            rules.update({
                # An arbitrary complete test table, never an approved HR input.
                "second_year_brackets": [{
                    "from_month": 1, "from_day": 1, "through_month": 12,
                    "through_day": 31, "days": "8.50",
                }],
                "seven_day_block_basis": "calendar_days",
            })
        row = await self.create("leave/policies", {
            "code": f"CFG09-{uuid4().hex[:12]}", "name": "Synthetic CFG09 proposal",
            "leave_type_id": str(leave_type_id), "employment_category": category,
            "annual_entitlement_days": "14.00" if annual else "7.00",
            "accrual_frequency": "annual" if annual else "monthly",
            "max_carry_forward_days": "0.00", "expire_excess_on_rollover": True,
            "effective_from": (effective_from or date(self.today.year, 1, 1)).isoformat(),
            "effective_to": (effective_to or date(self.today.year, 12, 31)).isoformat(),
            "entitlement_rules": rules,
        })
        assert row["status"] == "draft" and row["is_active"] is False
        policy_id = UUID(row["id"])
        if approved:
            response = await self.decide(policy_id, self.reviewer)
            assert response.status_code == 200, response.text
            assert response.json()["approved_by_id"] == str(self.reviewer.id)
        return leave_type_id, policy_id

    async def decide(self, policy_id: UUID, actor: User, decision: str = "approved"):
        return await self.client.post(
            f"{BASE}/leave/policies/{policy_id}/decision", headers=self.headers(actor),
            json={"decision": decision, "reason": "Synthetic independent decision"},
        )

    async def preview(self, employee_id: UUID, type_id: UUID, month: int | None = None):
        return await self.client.post(
            f"{BASE}/leave/accrual/preview", headers=self.headers(), json={
                "employee_id": str(employee_id), "leave_type_id": str(type_id),
                "year": self.today.year, "month": month,
            },
        )

    async def receipts(self, employee_id: UUID, type_id: UUID) -> list[dict]:
        async with AsyncSessionLocal() as session:
            rows = await session.execute(
                select(HrLeaveAccrual, HrLeaveLedger)
                .join(HrLeaveLedger, HrLeaveLedger.id == HrLeaveAccrual.ledger_id)
                .where(HrLeaveAccrual.employee_id == employee_id,
                       HrLeaveAccrual.leave_type_id == type_id)
                .order_by(HrLeaveAccrual.period_start)
            )
            return [{
                "receipt": receipt.id, "ledger": ledger.id, "policy": receipt.policy_id,
                "start": receipt.period_start, "end": receipt.period_end,
                "due": receipt.due_date, "days": ledger.days_delta,
                "actor": ledger.actor_user_id,
            } for receipt, ledger in rows]

    async def opening(self, employee_id: UUID, type_id: UUID) -> None:
        async with AsyncSessionLocal() as session:
            session.add(HrLeaveLedger(
                employee_id=employee_id, leave_type_id=type_id, leave_year=self.today.year,
                entry_type="opening_balance", days_delta=Decimal("5.00"),
                reason="Synthetic legacy opening credit; not real employee data",
                actor_user_id=self.maker.id, created_at=utc_now() - timedelta(days=3),
            ))
            await session.commit()

    async def baseline(self, employee_id: UUID, type_id: UUID, recognized: list[date]) -> dict:
        payload = {
            "employee_id": str(employee_id), "leave_type_id": str(type_id),
            "year": self.today.year, "as_of_date": self.today.isoformat(),
            "verified_balance": "5.00",
            "recognized_due_dates": [day.isoformat() for day in recognized],
            "supporting_reference": "SYNTHETIC-CFG09/opening-review/rev-1",
        }
        preview = await self.client.post(
            f"{BASE}/leave/entitlement-baseline/preview", headers=self.headers(), json=payload,
        )
        assert preview.status_code == 200, preview.text
        applied = await self.client.post(
            f"{BASE}/leave/entitlement-baseline/apply", headers=self.headers(),
            json={**payload, "expected_digest": preview.json()["digest"]},
        )
        assert applied.status_code == 200, applied.text
        assert applied.json()["receipt_id"] and applied.json()["adjustment_days"] == "0.00"
        return applied.json()


@pytest.fixture
async def schedule(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[ScheduleContext]:
    settings = get_settings()
    url = make_url(settings.database_url)
    assert settings.app_env == "test" and settings.log_purge_enabled is False
    assert settings.hr_scheduled_leave_policy_ids == []
    assert not settings.hr_line_manager_review_enabled
    assert not settings.hr_self_time_submission_enabled
    assert url.host in {"127.0.0.1", "localhost"} and url.database and "test" in url.database
    await engine.dispose()
    assert await check_database(), "CFG-09 requires a disposable local PostgreSQL test database."

    def no_email(*_args, **_kwargs):
        pytest.fail("CFG-09 must not enqueue an email or contact a broker.")

    monkeypatch.setattr("app.services.notification_service.send_email_notification.delay", no_email)
    async with AsyncSessionLocal() as session:
        actors = [User(
            id=uuid4(), email=f"cfg09-{uuid4().hex}@example.test", full_name="Synthetic CFG09",
            role=role, is_active=True, must_change_password=False,
        ) for role in ("hr_manager", "hr_manager", "quantity_surveyor", "super_admin")]
        session.add_all(actors)
        await session.commit()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()), base_url="http://testserver",
        ) as client:
            ctx = ScheduleContext(client, actors[0], actors[1], actors[2], actors[3])
            for module in (maintenance, hr_leave_accrual, hr_service, hr_workforce_service):
                monkeypatch.setattr(module, "business_today", lambda: ctx.today)
            monkeypatch.setattr(maintenance, "get_settings", lambda: SimpleNamespace(
                hr_scheduled_leave_policy_ids=ctx.selected,
            ))
            yield ctx
    finally:
        await engine.dispose()


async def test_empty_schedule_does_not_even_open_a_database_session(monkeypatch):
    monkeypatch.setattr(maintenance, "get_settings", lambda: SimpleNamespace(
        hr_scheduled_leave_policy_ids=[],
    ))

    def unexpected_session():
        pytest.fail("An empty policy selection must not access employees.")

    monkeypatch.setattr(maintenance, "AsyncSessionLocal", unexpected_session)
    assert await maintenance._post_hr_leave_accruals() == {
        "posted": 0, "already_posted": 0, "outside_schedule": 0, "not_due": 0, "blocked": 0,
    }


@pytest.mark.parametrize("selected", [[], [str(uuid4())]])
async def test_beat_registration_is_opt_in_at_0515_utc(selected):
    result = subprocess.run([
        sys.executable, "-c",
        "import json; from app.tasks.celery_app import celery_app; "
        "entry = celery_app.conf.beat_schedule.get('post-hr-leave-accruals-daily'); "
        "print(json.dumps({'timezone': celery_app.conf.timezone, 'entry': "
        "{'task': entry['task'], 'hour': sorted(entry['schedule'].hour), "
        "'minute': sorted(entry['schedule'].minute)} if entry else None}))",
    ], env={**os.environ, "HR_SCHEDULED_LEAVE_POLICY_IDS": json.dumps(selected)},
        capture_output=True, text=True, check=True)
    observed = json.loads(result.stdout.splitlines()[-1])
    assert observed == {
        "timezone": "UTC",
        "entry": {"task": "post_hr_leave_accruals", "hour": [5], "minute": [15]}
        if selected else None,
    }


async def test_managed_policy_needs_independent_approval_and_exact_selection(schedule):
    employee = await schedule.employee(date(2094, 6, 30))
    type_id, policy_id = await schedule.policy(approved=False)
    schedule.selected.append(policy_id)
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == []
    for actor, expected in (
        (schedule.maker, 403), (schedule.worker, 403), (schedule.technical, 401),
    ):
        denied = await schedule.decide(policy_id, actor)
        assert denied.status_code == expected, denied.text
    async with AsyncSessionLocal() as session:
        policy = await session.get(HrLeavePolicy, policy_id)
        assert policy.status == "draft" and policy.approved_by_id is None
    approved = await schedule.decide(policy_id, schedule.reviewer)
    assert approved.status_code == 200, approved.text
    schedule.selected[:] = [uuid4()]
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == []
    schedule.selected[:] = [policy_id, policy_id]
    preview = await schedule.preview(employee, type_id)
    assert preview.status_code == 200 and preview.json()["days"] == "14.00"
    await maintenance._post_hr_leave_accruals()
    rows = await schedule.receipts(employee, type_id)
    assert len(rows) == 1 and rows[0]["policy"] == policy_id
    assert rows[0]["actor"] is None and rows[0]["days"] == Decimal("14.00")
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == rows


async def test_category_override_requires_its_own_selected_policy_id(schedule):
    permanent = await schedule.employee(date(2094, 1, 1))
    contract = await schedule.employee(date(2094, 1, 1), "contract")
    type_id, generic = await schedule.policy(category=None)
    _, specific = await schedule.policy(leave_type_id=type_id, category="contract")
    schedule.selected[:] = [generic]
    result = await maintenance._post_hr_leave_accruals()
    assert result["outside_schedule"] >= 1
    assert len(await schedule.receipts(permanent, type_id)) == 1
    assert await schedule.receipts(contract, type_id) == []
    schedule.selected.append(specific)
    await maintenance._post_hr_leave_accruals()
    rows = await schedule.receipts(contract, type_id)
    assert len(rows) == 1 and rows[0]["policy"] == specific


@pytest.mark.parametrize("invalid", [
    "rejected", "inactive_policy", "inactive_type", "unpaid_type", "missing_approved_at",
    "wrong_category", "starts_inside_year", "ends_inside_year",
])
async def test_selected_id_cannot_bypass_policy_type_category_or_period_gates(schedule, invalid):
    employee = await schedule.employee(date(2094, 1, 1))
    type_id, policy_id = await schedule.policy(
        approved=invalid != "rejected",
        category="contract" if invalid == "wrong_category" else "permanent",
        effective_from=date(2096, 2, 1) if invalid == "starts_inside_year" else None,
        effective_to=date(2096, 11, 30) if invalid == "ends_inside_year" else None,
    )
    if invalid == "rejected":
        response = await schedule.decide(policy_id, schedule.reviewer, "rejected")
        assert response.status_code == 200, response.text
    async with AsyncSessionLocal() as session:
        policy = await session.get(HrLeavePolicy, policy_id)
        leave_type = await session.get(HrLeaveType, type_id)
        if invalid == "inactive_policy":
            policy.is_active = False
        elif invalid == "inactive_type":
            leave_type.is_active = False
        elif invalid == "unpaid_type":
            leave_type.is_paid = False
        elif invalid == "missing_approved_at":
            policy.approved_at = None
        await session.commit()
    schedule.selected[:] = [policy_id]
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == []


async def test_january_credit_is_due_at_year_start_with_first_year_annual_zero(schedule):
    schedule.today = date(2096, 1, 1)
    first = await schedule.employee(date(2096, 1, 1))
    second = await schedule.employee(date(2095, 6, 30))
    third = await schedule.employee(date(2094, 2, 1))
    annual_type, annual = await schedule.policy()
    casual_type, casual = await schedule.policy(profile="garrisons_casual_v1")
    schedule.selected[:] = [annual, casual]
    schedule.today = date(2095, 12, 31)
    future = await schedule.client.post(
        f"{BASE}/leave/accrual/preview", headers=schedule.headers(), json={
            "employee_id": str(third), "leave_type_id": str(annual_type), "year": 2096,
        },
    )
    assert future.status_code == 422
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(third, annual_type) == []
    assert await schedule.receipts(third, casual_type) == []
    schedule.today = date(2096, 1, 1)
    for employee, amount in ((first, "0.00"), (second, "8.50"), (third, "14.00")):
        preview = await schedule.preview(employee, annual_type)
        assert preview.status_code == 200, preview.text
        assert preview.json()["days"] == amount
        assert preview.json()["due_date"] == "2096-01-01"
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(first, annual_type) == []
    assert await schedule.receipts(first, casual_type) == []
    for employee, amount in ((second, "8.50"), (third, "14.00")):
        annual_rows = await schedule.receipts(employee, annual_type)
        casual_rows = await schedule.receipts(employee, casual_type)
        assert len(annual_rows) == len(casual_rows) == 1
        assert annual_rows[0]["days"] == Decimal(amount)
        assert casual_rows[0]["days"] == Decimal("7.00")
        assert annual_rows[0]["due"] == casual_rows[0]["due"] == date(2096, 1, 1)
        schedule.today = date(2096, 1, 2)
        await maintenance._post_hr_leave_accruals()
        assert await schedule.receipts(employee, annual_type) == annual_rows
        assert await schedule.receipts(employee, casual_type) == casual_rows


@pytest.mark.parametrize(("joined", "due"), [
    (date(2096, 1, 31), date(2096, 2, 29)),
    (date(2097, 1, 31), date(2097, 2, 28)),
    (date(2096, 2, 29), date(2096, 3, 29)),
    (date(2096, 4, 30), date(2096, 5, 30)),
])
async def test_first_year_casual_waits_for_the_completed_service_month(schedule, joined, due):
    schedule.today = due - timedelta(days=1)
    employee = await schedule.employee(joined)
    type_id, policy_id = await schedule.policy(profile="garrisons_casual_v1")
    schedule.selected[:] = [policy_id]
    early = await schedule.preview(employee, type_id, due.month)
    assert early.status_code == 200, early.text
    assert early.json()["outcome"] == "not_due" and early.json()["days"] == "0.00"
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == []
    schedule.today = due
    preview = await schedule.preview(employee, type_id, due.month)
    assert preview.status_code == 200 and preview.json()["days"] == "0.50"
    assert preview.json()["due_date"] == due.isoformat()
    await maintenance._post_hr_leave_accruals()
    rows = await schedule.receipts(employee, type_id)
    assert len(rows) == 1 and rows[0]["due"] == due and rows[0]["days"] == Decimal("0.50")
    schedule.today += timedelta(days=1)
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == rows


async def test_missed_due_dates_catch_up_concurrently_without_replacing_manual_receipts(schedule):
    schedule.today = date(2096, 4, 29)
    employee = await schedule.employee(date(2096, 1, 31))
    type_id, policy_id = await schedule.policy(profile="garrisons_casual_v1")
    payload = {"employee_id": str(employee), "leave_type_id": str(type_id),
               "year": 2096, "month": 2}
    preview = await schedule.preview(employee, type_id, 2)
    applied = await schedule.client.post(
        f"{BASE}/leave/accrual/apply", headers=schedule.headers(),
        json={**payload, "expected_digest": preview.json()["digest"]},
    )
    assert applied.status_code == 200, applied.text
    manual_id = UUID(applied.json()["ledger_entry_id"])
    catch_up = {"employee_id": str(employee), "leave_type_id": str(type_id),
                "year": 2096, "start_month": 1, "end_month": 4}
    reviewed = await schedule.client.post(
        f"{BASE}/leave/accrual/catch-up/preview", headers=schedule.headers(), json=catch_up,
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["pending_days"] == "0.50"
    assert [row["outcome"] for row in reviewed.json()["periods"]] == [
        "not_due", "already_posted", "preview", "not_due",
    ]
    schedule.selected[:] = [policy_id]
    await asyncio.gather(*(maintenance._post_hr_leave_accruals() for _ in range(2)))
    rows = await schedule.receipts(employee, type_id)
    assert [row["due"] for row in rows] == [date(2096, 2, 29), date(2096, 3, 31)]
    assert rows[0]["ledger"] == manual_id and rows[0]["actor"] == schedule.maker.id
    assert rows[1]["actor"] is None
    stale = await schedule.client.post(
        f"{BASE}/leave/accrual/catch-up/apply", headers=schedule.headers(),
        json={**catch_up, "expected_digest": reviewed.json()["digest"]},
    )
    assert stale.status_code == 409
    assert await schedule.receipts(employee, type_id) == rows
    schedule.today = date(2096, 4, 30)
    await asyncio.gather(*(maintenance._post_hr_leave_accruals() for _ in range(2)))
    final = await schedule.receipts(employee, type_id)
    assert [row["due"] for row in final] == [
        date(2096, 2, 29), date(2096, 3, 31), date(2096, 4, 30),
    ]
    assert all(row["days"] == Decimal("0.50") for row in final)
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == final
    async with AsyncSessionLocal() as session:
        audits = list(await session.scalars(select(ActivityLog).where(
            ActivityLog.action == "hr.leave_accrual.posted",
            ActivityLog.entity_id.in_([row["ledger"] for row in final]),
        )))
    assert len(audits) == 3
    assert sum(row.user_id is None and row.new_values["source"] == "scheduled"
               for row in audits) == 2


@pytest.mark.parametrize("profile", ["garrisons_annual_v1", "garrisons_casual_v1"])
async def test_baseline_coverage_blocks_legacy_credits_and_suppresses_only_recognized_due_dates(
    schedule, profile,
):
    schedule.today = date(2096, 4, 30)
    annual = profile == "garrisons_annual_v1"
    joined = date(2094, 1, 1) if annual else date(2096, 1, 31)
    covered = await schedule.employee(joined)
    missing = await schedule.employee(joined)
    type_id, policy_id = await schedule.policy(profile=profile)
    for employee in (covered, missing):
        await schedule.opening(employee, type_id)
        blocked = await schedule.preview(employee, type_id, None if annual else 3)
        assert blocked.status_code == 409, blocked.text
        assert blocked.json()["error_code"] == "LEAVE_ENTITLEMENT_BASELINE_REQUIRED"
    recognized = [date(2096, 1, 1) if annual else date(2096, 2, 29)]
    baseline = await schedule.baseline(covered, type_id, recognized)
    schedule.selected[:] = [policy_id]
    await maintenance._post_hr_leave_accruals()
    rows = await schedule.receipts(covered, type_id)
    assert [row["due"] for row in rows] == (
        [] if annual else [date(2096, 3, 31), date(2096, 4, 30)]
    )
    assert await schedule.receipts(missing, type_id) == []
    suppressed = await schedule.preview(covered, type_id, None if annual else 2)
    assert suppressed.status_code == 200, suppressed.text
    assert suppressed.json()["outcome"] == "baseline_recognized"
    assert suppressed.json()["days"] == "0.00"
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(covered, type_id) == rows
    async with AsyncSessionLocal() as session:
        opening = await session.scalar(select(HrLeaveLedger.days_delta).where(
            HrLeaveLedger.employee_id == covered, HrLeaveLedger.leave_type_id == type_id,
            HrLeaveLedger.entry_type == "opening_balance",
        ))
        assert opening == Decimal("5.00")
        employee = await session.get(HrEmployee, covered)
        employee.record_revision += 1
        await session.commit()
    stale = await schedule.preview(covered, type_id, None if annual else 2)
    assert stale.status_code == 409 and baseline["policy_id"] == str(policy_id)
    assert stale.json()["error_code"] == "LEAVE_ENTITLEMENT_BASELINE_REQUIRED"
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(covered, type_id) == rows


async def test_failed_scheduled_transaction_leaves_no_credit_receipt_or_audit_then_retries(
    schedule, monkeypatch,
):
    employee = await schedule.employee(date(2094, 1, 1))
    type_id, policy_id = await schedule.policy()
    schedule.selected[:] = [policy_id]
    original_record = hr_leave_accrual._record_accrual
    attempted_ledgers: list[UUID] = []

    async def fail_after_flush(session, quote, digest, actor):
        saved = await original_record(session, quote, digest, actor)
        if quote.employee_id == employee:
            attempted_ledgers.append(saved.ledger_entry_id)
            raise RuntimeError("Synthetic failure before scheduled commit")
        return saved

    monkeypatch.setattr(hr_leave_accrual, "_record_accrual", fail_after_flush)
    with pytest.raises(RuntimeError, match="Synthetic failure"):
        await maintenance._post_hr_leave_accruals()
    assert attempted_ledgers and await schedule.receipts(employee, type_id) == []
    async with AsyncSessionLocal() as session:
        assert list(await session.scalars(select(HrLeaveLedger.id).where(
            HrLeaveLedger.id.in_(attempted_ledgers),
        ))) == []
        assert list(await session.scalars(select(ActivityLog.id).where(
            ActivityLog.entity_id.in_(attempted_ledgers),
        ))) == []
    monkeypatch.setattr(hr_leave_accrual, "_record_accrual", original_record)
    await maintenance._post_hr_leave_accruals()
    rows = await schedule.receipts(employee, type_id)
    assert len(rows) == 1 and rows[0]["days"] == Decimal("14.00")
    await maintenance._post_hr_leave_accruals()
    assert await schedule.receipts(employee, type_id) == rows
