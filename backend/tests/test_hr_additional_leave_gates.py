"""CFG-05 synthetic gate evidence; no company policy or approval is supplied.

Approved-state fixtures only simulate stored rows inside rolled-back transactions.
No successful approval/activation endpoint is called, and no email is dispatched.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine, get_db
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
    HrLeaveRollover,
    HrLeaveType,
    HrWorkCalendar,
)
from app.models.notification import Notification
from app.models.task_outbox import TaskOutbox
from app.models.user import User
from app.schemas.hr import LeaveRequestDecisionRequest
from app.services import hr_leave_accrual, hr_workforce_service
from app.services.hr_workforce_service import HrWorkforceService
from app.utils.exceptions import AppException
from app.utils.security import create_access_token, utc_now

DAY = date(2026, 7, 2)
pytestmark = pytest.mark.asyncio


@dataclass
class GateContext:
    session: AsyncSession
    client: httpx.AsyncClient
    employee: HrEmployee
    maker: User
    reviewer: User
    worker: User

    def headers(self, actor: User) -> dict[str, str]:
        token, _ = create_access_token(actor.id, actor.role)
        return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def gates(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[GateContext]:
    settings = get_settings()
    assert settings.app_env == "test" and settings.log_purge_enabled is False
    assert settings.hr_scheduled_leave_policy_ids == []
    url = make_url(settings.database_url)
    assert url.host in {"127.0.0.1", "localhost"} and url.database and "test" in url.database, (
        "CFG-05 requires a dedicated local synthetic test database."
    )
    await engine.dispose()
    assert await check_database(), "The synthetic PostgreSQL database must be available."
    monkeypatch.setattr(hr_workforce_service, "business_today", lambda: DAY)
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: DAY)

    def no_email(*_args, **_kwargs):
        pytest.fail("CFG-05 negative gate checks must not dispatch email.")

    monkeypatch.setattr("app.services.notification_service.send_email_notification.delay", no_email)
    # Request auditing uses a separate session. Only synthetic actors persist;
    # the workforce, calendar and policy fixtures below always roll back.
    async with AsyncSessionLocal() as seed:
        actors = [
            User(
                id=uuid4(), email=f"cfg05-{uuid4().hex}@example.test",
                full_name=f"Synthetic CFG05 {label}", role=role, is_active=True,
                must_change_password=False,
            )
            for role, label in [
                ("hr_manager", "preparer"), ("hr_manager", "reviewer"),
                ("quantity_surveyor", "worker"),
            ]
        ]
        seed.add_all(actors)
        await seed.commit()
        actor_ids = [row.id for row in actors]
    employee_id = uuid4()
    try:
        async with engine.connect() as connection:
            outer = await connection.begin()
            async with AsyncSession(
                bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            ) as session:
                loaded: list[User] = []
                for actor_id in actor_ids:
                    actor = await session.get(User, actor_id)
                    assert actor is not None
                    loaded.append(actor)
                maker, reviewer, worker = loaded
                employee = HrEmployee(
                    id=employee_id, user_id=worker.id, employee_code=f"CFG05-{uuid4().hex[:12]}",
                    first_name="Synthetic", last_name="Gate", full_name="Synthetic CFG05 Gate",
                    employment_status="active", employment_category="permanent",
                    join_date=date(2022, 1, 1),
                )
                session.add(employee)
                await session.flush()
                calendar = HrWorkCalendar(
                    id=uuid4(), code=f"CFG05-{uuid4().hex[:12]}",
                    name="Synthetic CFG05 calendar",
                    work_days_json=["MON", "TUE", "WED", "THU", "FRI"],
                    status="published", effective_from=date(2026, 1, 1),
                    effective_to=date(2026, 12, 31), timezone="Asia/Qatar",
                )
                session.add_all([
                    HrEmploymentHistory(
                        employee_id=employee.id, change_type="created",
                        effective_date=date(2022, 1, 1),
                        new_snapshot={
                            "employment_status": "active", "employment_category": "permanent",
                        },
                        reason="Synthetic CFG05 history", actor_user_id=maker.id,
                    ),
                    calendar,
                ])
                await session.flush()
                employee.work_calendar_id = calendar.id
                await session.flush()

                async def test_session() -> AsyncIterator[AsyncSession]:
                    yield session

                app = create_app()
                app.dependency_overrides[get_db] = test_session
                async with httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=app), base_url="http://testserver"
                ) as client:
                    yield GateContext(session, client, employee, maker, reviewer, worker)
                await session.rollback()
            # Service commits release savepoints; never commit the outer fixture.
            await outer.rollback()
        async with AsyncSessionLocal() as verification:
            assert await verification.get(HrEmployee, employee_id) is None
    finally:
        await engine.dispose()


async def leave_type(gates: GateContext, *, policy_required: bool = True) -> HrLeaveType:
    row = HrLeaveType(
        id=uuid4(), code=f"CFG05-{uuid4().hex[:12]}", name="Synthetic CFG05 type",
        is_paid=True, requires_attachment=False, allow_half_day=True,
        is_active=True, policy_required=policy_required,
    )
    gates.session.add(row)
    await gates.session.flush()
    return row


def managed_rules() -> dict:
    return {
        "profile": "garrisons_casual_v1",
        "source_reference": "SYNTHETIC-CFG05/rev-1; not approved company policy",
        "calendar_year_basis": "calendar_join_year",
        "service_start_rule": "current_continuous_employment_only",
        "rehire_rule": "current_period_only",
        "completed_month_rule": "clamp_from_original_start",
    }


async def policy(
    gates: GateContext, row: HrLeaveType, *, rules: dict | None = None,
    category: str | None = "permanent", status: str = "approved", active: bool = True,
    approval_time: bool = True, start: date = date(2026, 1, 1),
    end: date = date(2026, 12, 31), negative: bool = False,
) -> HrLeavePolicy:
    result = HrLeavePolicy(
        id=uuid4(), code=f"CFG05-{uuid4().hex[:12]}", name="Synthetic CFG05 stored policy",
        leave_type_id=row.id, employment_category=category,
        annual_entitlement_days=Decimal("7.00"), accrual_frequency="monthly",
        max_carry_forward_days=Decimal("0.00"), expire_excess_on_rollover=True,
        prorate_by_calendar_day=False, allow_negative_balance=negative,
        status=status, is_active=active, created_by_id=gates.maker.id,
        approved_by_id=gates.reviewer.id if approval_time else None,
        approved_at=utc_now() if approval_time else None,
        effective_from=start, effective_to=end, entitlement_rules=rules,
    )
    gates.session.add(result)
    await gates.session.flush()
    return result


async def effects(gates: GateContext) -> tuple:
    counts = [
        await gates.session.scalar(select(func.count()).select_from(model))
        for model in (
            HrLeaveRequest, HrLeaveLedger, HrLeaveAccrual, HrLeaveEntitlementBaseline,
            HrLeaveRollover, Notification, TaskOutbox,
        )
    ]
    counts.append(await gates.session.scalar(
        select(func.count()).select_from(ActivityLog).where(
            ActivityLog.action.in_(["hr.leave_policy.approved", "hr.leave_request.approved"])
        )
    ))
    return tuple(counts)


@pytest.mark.parametrize("category", ["sick", "maternity", "unpaid"])
async def test_unknown_additional_policy_keeps_proposals_inactive(gates, category: str) -> None:
    client = gates.client
    maker, worker = gates.headers(gates.maker), gates.headers(gates.worker)
    created = await client.post(
        "/api/v1/hr/leave/types", headers=maker,
        json={"code": f"CFG05-{uuid4().hex[:10]}", "name": f"Synthetic {category}"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["is_active"] is False
    type_id = created.json()["id"]
    proposal = {
        "code": f"CFG05-{uuid4().hex[:10]}", "name": "Synthetic draft only",
        "leave_type_id": type_id, "annual_entitlement_days": "3.25",
        "effective_from": "2026-01-01", "effective_to": "2026-12-31",
    }
    before = await effects(gates)
    draft = await client.post("/api/v1/hr/leave/policies", headers=maker, json=proposal)
    assert draft.status_code == 201, draft.text
    assert draft.json()["status"] == "draft" and draft.json()["is_active"] is False
    assert draft.json()["approved_at"] is None
    malformed = await client.post(
        "/api/v1/hr/leave/policies", headers=maker,
        json={**proposal, "entitlement_rules": {"profile": f"unknown_{category}"}},
    )
    assert malformed.status_code == 422
    assert (await client.post(
        "/api/v1/hr/leave/policies", headers=worker, json=proposal
    )).status_code == 403
    for params in ({}, {"start_date": DAY.isoformat(), "end_date": DAY.isoformat()}):
        response = await client.get("/api/v1/hr/me/leave-types", headers=worker, params=params)
        assert response.status_code == 200, response.text
        assert "no-store" in response.headers["cache-control"]
        assert type_id not in {item["id"] for item in response.json()["items"]}
    fields = {"leave_type_id": type_id, "start_date": DAY.isoformat(), "end_date": DAY.isoformat()}
    assert (await client.get(
        "/api/v1/hr/me/leave-units", headers=worker, params=fields
    )).status_code == 404
    assert (await client.post(
        "/api/v1/hr/me/leave-requests", headers=worker,
        json={**fields, "submit_immediately": True},
    )).status_code == 404
    catalog = await client.get("/api/v1/hr/leave/types", headers=maker)
    assert catalog.status_code == 200
    stored = next(item for item in catalog.json()["items"] if item["id"] == type_id)
    assert stored["is_active"] is False
    assert await effects(gates) == before


@pytest.mark.parametrize("state", [
    "absent", "draft", "rejected", "inactive", "unreviewed", "future", "expired",
    "foreign_category", "date_gap",
])
async def test_active_type_needs_current_complete_reviewed_coverage(gates, state: str) -> None:
    row = await leave_type(gates)
    options: dict[str, dict] = {
        "draft": {"status": "draft", "approval_time": False},
        "rejected": {"status": "rejected", "approval_time": False},
        "inactive": {"active": False}, "unreviewed": {"approval_time": False},
        "future": {"start": date(2026, 7, 3)}, "expired": {"end": date(2026, 7, 1)},
        "foreign_category": {"category": "contract"}, "date_gap": {"end": DAY},
    }
    if state != "absent":
        await policy(gates, row, **options[state])
    end = date(2026, 7, 3) if state == "date_gap" else DAY
    before = await effects(gates)
    rows, total = await HrWorkforceService(gates.session).list_requestable_leave_types(
        gates.employee, DAY, end
    )
    assert row.id not in {item.id for item in rows}
    assert total == len(rows)
    response = await gates.client.get(
        "/api/v1/hr/me/leave-units", headers=gates.headers(gates.worker),
        params={
            "leave_type_id": str(row.id), "start_date": DAY.isoformat(),
            "end_date": end.isoformat(),
        },
    )
    assert response.status_code == 409, response.text
    assert response.json()["error_code"] == "LEAVE_ACCRUAL_POLICY_PERIOD"
    assert await effects(gates) == before


@pytest.mark.parametrize("policy_required", [True, False])
@pytest.mark.parametrize("rules", [{}, {"profile": "unknown"}, {"profile": "garrisons_casual_v1"}])
async def test_invalid_managed_profile_is_hidden_even_with_generic_coverage(
    gates, rules, policy_required,
) -> None:
    row = await leave_type(gates, policy_required=policy_required)
    await policy(gates, row, rules=rules)
    await policy(gates, row, category=None, negative=True)
    generic = await leave_type(gates, policy_required=False)
    before = await effects(gates)
    headers = gates.headers(gates.worker)
    for params in ({}, {"start_date": DAY.isoformat(), "end_date": DAY.isoformat()}):
        response = await gates.client.get(
            "/api/v1/hr/me/leave-types", headers=headers, params=params
        )
        assert response.status_code == 200, response.text
        ids = {item["id"] for item in response.json()["items"]}
        assert str(row.id) not in ids
        assert str(generic.id) in ids
    assert await effects(gates) == before


@pytest.mark.parametrize("policy_required", [True, False])
@pytest.mark.parametrize("operation", ["quote", "submit"])
async def test_invalid_managed_profile_cannot_use_generic_fallback(
    gates, operation: str, policy_required,
) -> None:
    row = await leave_type(gates, policy_required=policy_required)
    await policy(gates, row, rules={"profile": "garrisons_casual_v1"})
    await policy(gates, row, category=None, negative=True)
    before = await effects(gates)
    fields = {
        "leave_type_id": str(row.id), "start_date": DAY.isoformat(), "end_date": DAY.isoformat(),
    }
    if operation == "quote":
        response = await gates.client.get(
            "/api/v1/hr/me/leave-units", headers=gates.headers(gates.worker), params=fields
        )
    else:
        response = await gates.client.post(
            "/api/v1/hr/me/leave-requests", headers=gates.headers(gates.worker),
            json={**fields, "submit_immediately": True},
        )
    assert response.status_code == 409, response.text
    assert response.json()["error_code"] == "LEAVE_POLICY_CONFIGURATION_INCOMPLETE"
    assert await effects(gates) == before


@pytest.mark.parametrize("policy_required", [True, False])
async def test_generic_negative_balance_cannot_skip_managed_credit_gate(
    gates, policy_required,
) -> None:
    row = await leave_type(gates, policy_required=policy_required)
    await policy(gates, row, rules=managed_rules())
    await policy(gates, row, category=None, negative=True)
    request = HrLeaveRequest(
        id=uuid4(), employee_id=gates.employee.id, leave_type_id=row.id,
        start_date=DAY, end_date=DAY, days_requested=Decimal("1.00"),
        scheduled_work_dates=[DAY], status="submitted", record_revision=1,
        requested_by_id=gates.worker.id, approval_route="hr_fallback",
        fallback_reason_code="manager_missing",
        fallback_reason="No valid direct supervisor is assigned.",
        fallback_recorded_at=utc_now(),
    )
    gates.session.add_all([
        request,
        HrLeaveLedger(
            employee_id=gates.employee.id, leave_type_id=row.id, leave_year=2026,
            entry_type="opening_balance", days_delta=Decimal("2.00"),
            reason="Synthetic unreconciled legacy credit", actor_user_id=gates.maker.id,
        ),
    ])
    await gates.session.flush()
    before = await effects(gates)
    with pytest.raises(AppException) as caught:
        await HrWorkforceService(gates.session).decide_leave_request(
            request.id, LeaveRequestDecisionRequest(decision="approved", expected_revision=1),
            gates.reviewer,
        )
    assert caught.value.status_code == 409
    assert caught.value.error_code == "LEAVE_ENTITLEMENT_BASELINE_REQUIRED"
    assert request.status == "submitted" and request.record_revision == 1
    assert await effects(gates) == before


@pytest.mark.parametrize("policy_required", [True, False])
@pytest.mark.parametrize("foreign_managed", [True, False])
async def test_genuinely_generic_rules_and_half_day_quotes_are_preserved(
    gates, policy_required, foreign_managed,
) -> None:
    row = await leave_type(gates, policy_required=policy_required)
    await policy(gates, row, category=None, negative=True)
    if foreign_managed:
        await policy(gates, row, category="temporary", rules={"profile": "unknown"})
    before = await effects(gates)
    rows, _ = await HrWorkforceService(gates.session).list_requestable_leave_types(
        gates.employee, DAY, DAY
    )
    assert row.id in {item.id for item in rows}
    for half_day, expected in ((False, "1"), (True, "0.50")):
        fields = {
            "leave_type_id": str(row.id), "start_date": DAY.isoformat(),
            "end_date": DAY.isoformat(), "is_half_day": str(half_day).lower(),
        }
        if half_day:
            fields["half_day_period"] = "morning"
        response = await gates.client.get(
            "/api/v1/hr/me/leave-units", headers=gates.headers(gates.worker), params=fields
        )
        assert response.status_code == 200, response.text
        assert Decimal(response.json()["days_requested"]) == Decimal(expected)
    assert await effects(gates) == before


@pytest.mark.parametrize("policy_required", [True, False])
async def test_unknown_employee_eligibility_cannot_use_generic_managed_fallback(
    gates, policy_required,
) -> None:
    row = await leave_type(gates, policy_required=policy_required)
    await policy(gates, row, rules=managed_rules())
    await policy(gates, row, category=None, negative=True)
    generic = await leave_type(gates, policy_required=False)
    gates.employee.join_date = None
    await gates.session.flush()
    before = await effects(gates)
    rows, _ = await HrWorkforceService(gates.session).list_requestable_leave_types(
        gates.employee, DAY, DAY
    )
    assert row.id not in {item.id for item in rows}
    assert generic.id in {item.id for item in rows}
    response = await gates.client.get(
        "/api/v1/hr/me/leave-units", headers=gates.headers(gates.worker),
        params={
            "leave_type_id": str(row.id), "start_date": DAY.isoformat(),
            "end_date": DAY.isoformat(),
        },
    )
    assert response.status_code == 409
    assert response.json()["error_code"] == "LEAVE_ACCRUAL_EMPLOYMENT_PERIOD"
    assert await effects(gates) == before


async def test_paid_managed_profile_cannot_configure_an_unpaid_type(gates) -> None:
    row = await leave_type(gates)
    row.is_paid = False
    await policy(gates, row, rules=managed_rules())
    await policy(gates, row, category=None, negative=True)
    before = await effects(gates)
    rows, _ = await HrWorkforceService(gates.session).list_requestable_leave_types(
        gates.employee, DAY, DAY
    )
    assert row.id not in {item.id for item in rows}
    response = await gates.client.get(
        "/api/v1/hr/me/leave-units", headers=gates.headers(gates.worker),
        params={
            "leave_type_id": str(row.id), "start_date": DAY.isoformat(),
            "end_date": DAY.isoformat(),
        },
    )
    assert response.status_code == 409
    assert response.json()["error_code"] == "LEAVE_POLICY_CONFIGURATION_INCOMPLETE"
    assert await effects(gates) == before
