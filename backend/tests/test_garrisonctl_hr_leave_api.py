"""GARR-81 HR-09: CLI -> authenticated ASGI -> disposable PostgreSQL only.

Stored calendar/policy/credit inputs are fictional fixture history, not business
approval. Existing roles, dependencies, permissions and commit paths are used.
Every fixture is rolled back; no real data, policy activation or SQL writes.
"""

import asyncio
import io
import json
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import database
from app.config import get_settings
from app.middleware import audit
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
    HrWorkCalendar,
)
from app.models.user import User
from app.utils.permissions import ROLE_PERMISSIONS
from scripts import garrisonctl
from tests.password_fixtures import hash_fixture_password
from tests.test_hr import _auth, _client, _login
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool

DAY = date(2026, 11, 29)
HISTORY_AT = datetime.combine(DAY - timedelta(days=3), time(hour=12), tzinfo=UTC)
PASSWORD = "Synthetic-HR09-only!"
BASE = "/api/v1/hr"


@pytest.fixture
async def leave_cli_api(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[SimpleNamespace]:
    settings = get_settings()
    url = make_url(settings.database_url)
    assert settings.app_env == "test" and settings.log_purge_enabled is False
    assert settings.hr_scheduled_leave_policy_ids == []
    assert url.host in {"localhost", "127.0.0.1"} and url.database and "test" in url.database
    assert await database.check_database(), "HR-09 requires disposable PostgreSQL"
    permissions = deepcopy(ROLE_PERMISSIONS)
    monkeypatch.setattr("app.services.hr_workforce_service.business_today", lambda: DAY)
    monkeypatch.setattr("app.services.hr_leave_accrual.business_today", lambda: DAY)
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ENVIRONMENT", "local")
    async with database.engine.connect() as connection:
        transaction = await connection.begin()
        factory = async_sessionmaker(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        monkeypatch.setattr(database, "AsyncSessionLocal", factory)
        monkeypatch.setattr(audit, "AsyncSessionLocal", factory)
        try:
            async with factory() as session, _client() as client:
                roles = {
                    "hr": "hr_manager",
                    "reviewer": "hr_manager",
                    "supervisor": "group_project_manager",
                    "other": "group_project_manager",
                    "worker": "quantity_surveyor",
                }
                users = {
                    label: User(
                        id=uuid4(),
                        email=f"hr09-{uuid4().hex}@example.com",
                        full_name=f"Synthetic HR09 {label}",
                        role=role,
                        is_active=True,
                        must_change_password=False,
                        password_hash=hash_fixture_password(PASSWORD),
                    )
                    for label, role in roles.items()
                }
                session.add_all(users.values())
                await session.flush()
                employees = {
                    label: HrEmployee(
                        id=uuid4(),
                        user_id=user.id,
                        employee_code=f"SYN-HR09-{uuid4().hex[:12]}",
                        first_name="Synthetic",
                        last_name=label,
                        full_name=user.full_name,
                        employment_status="active",
                        employment_category="permanent",
                        join_date=date(2024, 1, 1),
                    )
                    for label, user in users.items()
                }
                session.add_all(employees.values())
                await session.flush()
                employee = employees["worker"]
                employee.manager_employee_id = employees["supervisor"].id
                calendar = HrWorkCalendar(
                    id=uuid4(),
                    code=f"HR09-{uuid4().hex[:12]}",
                    name="Synthetic stored calendar",
                    work_days_json=["MON", "TUE", "WED", "THU", "FRI"],
                    is_default=True,
                    effective_from=date(2026, 1, 1),
                    effective_to=date(2026, 12, 31),
                    timezone="Asia/Colombo",
                    status="published",
                    created_by_id=users["hr"].id,
                    submitted_by_id=users["hr"].id,
                    approved_by_id=users["reviewer"].id,
                    published_at=HISTORY_AT,
                )
                unpaid = HrLeaveType(
                    id=uuid4(),
                    code=f"HR09-U-{uuid4().hex[:10]}",
                    name="Synthetic private category",
                    is_paid=False,
                    policy_required=False,
                    is_active=True,
                )
                paid = HrLeaveType(
                    id=uuid4(),
                    code=f"HR09-P-{uuid4().hex[:10]}",
                    name="Synthetic managed annual",
                    is_paid=True,
                    policy_required=True,
                    is_active=True,
                )
                session.add_all([calendar, unpaid, paid])
                await session.flush()
                employee.work_calendar_id = calendar.id
                session.add(
                    HrEmploymentHistory(
                        employee_id=employee.id,
                        change_type="created",
                        effective_date=employee.join_date,
                        new_snapshot={
                            "employment_status": "active",
                            "employment_category": "permanent",
                        },
                        reason="Synthetic stored employment history",
                        actor_user_id=users["hr"].id,
                    )
                )
                policy = HrLeavePolicy(
                    id=uuid4(),
                    code=f"HR09-{uuid4().hex[:12]}",
                    name="Synthetic stored policy",
                    leave_type_id=paid.id,
                    annual_entitlement_days=Decimal("14.00"),
                    accrual_frequency="annual",
                    max_carry_forward_days=Decimal("0.00"),
                    expire_excess_on_rollover=True,
                    allow_negative_balance=False,
                    is_active=True,
                    status="approved",
                    created_by_id=users["hr"].id,
                    approved_by_id=users["reviewer"].id,
                    approved_at=HISTORY_AT,
                    effective_from=date(2024, 1, 1),
                    effective_to=date(2027, 12, 31),
                    entitlement_rules={
                        "profile": "garrisons_annual_v1",
                        "source_reference": "SYNTHETIC-HR09/not-company-approval",
                        "calendar_year_basis": "calendar_join_year",
                        "service_start_rule": "current_continuous_employment_only",
                        "rehire_rule": "current_period_only",
                        "completed_month_rule": "clamp_from_original_start",
                        "second_year_brackets": [
                            {
                                "from_month": 1,
                                "from_day": 1,
                                "through_month": 12,
                                "through_day": 31,
                                "days": "8.00",
                            }
                        ],
                        "seven_day_block_basis": "calendar_days",
                    },
                )
                session.add(policy)
                session.add(
                    HrLeaveLedger(
                        employee_id=employee.id,
                        leave_type_id=paid.id,
                        leave_year=2026,
                        entry_type="opening_balance",
                        days_delta=Decimal("3.00"),
                        reason="Synthetic existing credit",
                        actor_user_id=users["hr"].id,
                        created_at=HISTORY_AT,
                    )
                )
                await session.commit()
                tokens = {
                    label: await _login(client, user.email, PASSWORD)
                    for label, user in users.items()
                }
                context = SimpleNamespace(
                    session=session,
                    client=client,
                    users=users,
                    employees=employees,
                    employee=employee,
                    unpaid=unpaid,
                    paid=paid,
                    policy=policy,
                    tokens=tokens,
                    calls=[],
                )
                loop = asyncio.get_running_loop()

                async def send(request: httpx.Request) -> httpx.Response:
                    context.calls.append((request.method, request.url.path))
                    return await client.request(
                        request.method,
                        request.url.raw_path.decode("ascii"),
                        headers=request.headers,
                        content=request.content,
                    )

                def transport(request: httpx.Request) -> httpx.Response:
                    response = asyncio.run_coroutine_threadsafe(send(request), loop).result(10)
                    return httpx.Response(
                        response.status_code, headers=response.headers, content=response.content
                    )

                async def invoke(*args, who="hr"):
                    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", tokens[who])
                    stdout, stderr = io.StringIO(), io.StringIO()
                    code = await asyncio.to_thread(
                        garrisonctl.run,
                        ["hr", "leave", *args, "--json"],
                        transport=httpx.MockTransport(transport),
                        stdout=stdout,
                        stderr=stderr,
                    )
                    output = stdout.getvalue() + stderr.getvalue()
                    for private in (
                        "Synthetic confidential baseline reference",
                        "Synthetic private decision note",
                        "Synthetic temporary reason",
                    ):
                        assert private not in output
                    return code, json.loads(stdout.getvalue())

                context.invoke = invoke
                yield context
        finally:
            await transaction.rollback()
            assert ROLE_PERMISSIONS == permissions


async def _leave(context) -> dict:
    response = await context.client.post(
        f"{BASE}/me/leave-requests",
        headers=_auth(context.tokens["worker"]),
        json={
            "leave_type_id": str(context.unpaid.id),
            "start_date": "2026-12-01",
            "end_date": "2026-12-02",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _baseline_args(context) -> list[str]:
    return [
        "--employee-id",
        str(context.employee.id),
        "--leave-type-id",
        str(context.paid.id),
        "--year",
        "2026",
        "--as-of-date",
        DAY.isoformat(),
        "--verified-balance",
        "2",
        "--recognized-due-date",
        "2026-01-01",
        "--supporting-reference",
        "Synthetic confidential baseline reference",
    ]


async def _count(context, model, *conditions) -> int:
    scope = (
        ActivityLog.user_id.in_([user.id for user in context.users.values()])
        if model is ActivityLog
        else model.employee_id == context.employee.id
    )
    return int(
        await context.session.scalar(
            select(func.count()).select_from(model).where(scope, *conditions)
        )
        or 0
    )


@pytest.mark.parametrize("decision", ["approved", "rejected"])
async def test_hr09_supervisor_cli_committed_actor_revision_privacy_and_replay(
    leave_cli_api, decision
):
    context = leave_cli_api
    row = await _leave(context)
    code, page = await context.invoke("reviews", "list", who="supervisor")
    assert code == 0
    item = next(item for item in page["data"]["items"] if item["id"] == row["id"])
    assert item["allowed_actions"] == ["approve", "reject"]
    assert not {"leave_type_id", "reason", "attachment_document_id"}.intersection(item)
    args = [
        "reviews",
        "decide",
        "--leave-request-id",
        row["id"],
        "--expected-revision",
        "1",
        "--decision",
        decision,
        "--notes",
        "Synthetic private decision note",
    ]
    start = len(context.calls)
    code, preview = await context.invoke(*args, "--dry-run", who="supervisor")
    assert code == 0 and set(method for method, _ in context.calls[start:]) == {"GET"}
    assert not await _count(
        context, HrLeaveLedger, HrLeaveLedger.reference_request_id == UUID(row["id"])
    )
    code, result = await context.invoke(
        *args, "--apply", "--expect", preview["data"]["plan_sha256"], who="supervisor"
    )
    assert code == 0 and result["changed"] is True
    assert result["data"]["decided_by_id"] == str(context.users["supervisor"].id)
    assert result["data"]["allowed_actions"] == [] and result["data"]["route_status"] == "final"
    stored = await context.session.get(HrLeaveRequest, UUID(row["id"]), populate_existing=True)
    assert stored.status == decision and stored.record_revision == 2
    assert stored.decided_by_id == context.users["supervisor"].id
    assert stored.decision_notes == "Synthetic private decision note"
    assert await _count(
        context, HrLeaveLedger, HrLeaveLedger.reference_request_id == stored.id
    ) == int(decision == "approved")
    assert (
        await context.invoke(
            *args, "--apply", "--expect", preview["data"]["plan_sha256"], who="supervisor"
        )
    )[0] == 4
    stale = await context.client.post(
        f"{BASE}/me/leave-reviews/{row['id']}/decision",
        headers=_auth(context.tokens["supervisor"]),
        json={"decision": decision, "expected_revision": 1, "notes": "Synthetic stale retry"},
    )
    assert stale.status_code == 409
    assert (
        await _count(
            context,
            ActivityLog,
            ActivityLog.entity_id == stored.id,
            ActivityLog.action == f"hr.leave_request.{decision}",
        )
        == 1
    )


async def test_hr09_current_actor_and_ordinary_authorization_denials(leave_cli_api):
    context = leave_cli_api
    row = await _leave(context)
    args = [
        "reviews",
        "decide",
        "--leave-request-id",
        row["id"],
        "--expected-revision",
        "1",
        "--decision",
        "approved",
    ]
    code, preview = await context.invoke(*args, "--dry-run", who="supervisor")
    assert code == 0
    assert (
        await context.invoke(
            *args, "--apply", "--expect", preview["data"]["plan_sha256"], who="other"
        )
    )[0] == 4
    assert (
        await context.invoke(
            "requests",
            "decide",
            "--leave-request-id",
            row["id"],
            "--decision",
            "approved",
            "--dry-run",
            who="supervisor",
        )
    )[0] == 3
    # Standard role and current-reviewer refusals only; no predicate is bypassed.
    response = await context.client.get(
        f"{BASE}/leave/requests/{row['id']}/decision", headers=_auth(context.tokens["supervisor"])
    )
    assert response.status_code == 403
    response = await context.client.post(
        f"{BASE}/me/leave-reviews/{row['id']}/decision",
        headers=_auth(context.tokens["other"]),
        json={"decision": "approved", "expected_revision": 1},
    )
    assert response.status_code == 409
    stored = await context.session.get(HrLeaveRequest, UUID(row["id"]), populate_existing=True)
    assert stored.status == "submitted" and stored.record_revision == 1
    assert not await _count(context, HrLeaveLedger, HrLeaveLedger.reference_request_id == stored.id)


async def _fallback(context, row):
    args = [
        "requests",
        "fallback",
        "--leave-request-id",
        row["id"],
        "--expected-revision",
        "1",
        "--reason-code",
        "manager_temporarily_unavailable",
        "--until",
        "2026-12-15",
        "--reason",
        "Synthetic temporary reason",
    ]
    code, preview = await context.invoke(*args, "--dry-run")
    assert code == 0 and preview["data"]["actor_id"] == str(context.users["hr"].id)
    count = await _count(context, ActivityLog, ActivityLog.entity_id == UUID(row["id"]))
    code, result = await context.invoke(
        *args, "--apply", "--expect", preview["data"]["plan_sha256"]
    )
    assert code == 0 and result["data"]["record_revision"] == 2
    assert result["data"]["fallback_recorded_by_id"] == str(context.users["hr"].id)
    assert result["data"]["approval_route"] == "hr_fallback"
    assert "approve" in result["data"]["allowed_actions"]
    assert (await context.invoke(*args, "--apply", "--expect", preview["data"]["plan_sha256"]))[
        0
    ] == 4
    assert await _count(context, ActivityLog, ActivityLog.entity_id == UUID(row["id"])) == count + 1
    return result["data"]


async def test_hr09_fallback_cli_final_route_and_actual_committed_readback(leave_cli_api):
    context = leave_cli_api
    row = await _fallback(context, await _leave(context))
    args = ["requests", "decide", "--leave-request-id", row["id"], "--decision", "approved"]
    code, preview = await context.invoke(*args, "--dry-run", who="reviewer")
    assert code == 0 and preview["data"]["approval_route"] == "hr_fallback"
    assert "manager_recommendation" not in preview["data"]
    code, result = await context.invoke(
        *args, "--apply", "--expect", preview["data"]["plan_sha256"], who="reviewer"
    )
    assert code == 0 and result["data"]["record_revision"] == 3
    assert result["data"]["decided_by_id"] == str(context.users["reviewer"].id)
    assert result["data"]["allowed_actions"] == ["cancel"]
    stored = await context.session.get(HrLeaveRequest, UUID(row["id"]), populate_existing=True)
    assert stored.status == "approved" and stored.decided_by_id == context.users["reviewer"].id
    assert (
        await _count(context, HrLeaveLedger, HrLeaveLedger.reference_request_id == stored.id) == 1
    )


async def test_hr09_refresh_cli_restoration_and_current_route_noop(leave_cli_api):
    context = leave_cli_api
    row = await _fallback(context, await _leave(context))
    args = [
        "requests",
        "refresh-route",
        "--leave-request-id",
        row["id"],
        "--expected-revision",
        "2",
        "--restoration-reason",
        "Synthetic supervisor available",
    ]
    code, preview = await context.invoke(*args, "--dry-run")
    assert code == 0
    code, result = await context.invoke(
        *args, "--apply", "--expect", preview["data"]["plan_sha256"]
    )
    assert code == 0 and result["data"]["record_revision"] == 3
    assert result["data"]["route_status"] == "pending_supervisor"
    assert result["data"]["fallback_recorded_by_id"] is None
    event = await context.session.scalar(
        select(ActivityLog)
        .where(
            ActivityLog.entity_id == UUID(row["id"]),
            ActivityLog.action == "hr.leave_request.rerouted",
        )
        .order_by(ActivityLog.created_at.desc())
    )
    assert event.user_id == context.users["hr"].id and event.new_values["revision"] == 3
    args = [
        "requests",
        "refresh-route",
        "--leave-request-id",
        row["id"],
        "--expected-revision",
        "3",
    ]
    code, preview = await context.invoke(*args, "--dry-run")
    assert code == 0
    code, result = await context.invoke(
        *args, "--apply", "--expect", preview["data"]["plan_sha256"]
    )
    assert code == 0 and result["data"]["record_revision"] == 3


async def test_hr09_refresh_cli_reconciles_a_synthetic_stale_assignment(leave_cli_api):
    context = leave_cli_api
    # Fictional frozen routing input, never an altered real request or identity.
    stored = HrLeaveRequest(
        id=uuid4(),
        employee_id=context.employee.id,
        leave_type_id=context.unpaid.id,
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 2),
        days_requested=Decimal("2.00"),
        scheduled_work_dates=[date(2026, 12, 1), date(2026, 12, 2)],
        status="submitted",
        requested_by_id=context.users["worker"].id,
        record_revision=1,
        approval_route="supervisor",
        assigned_supervisor_user_id=context.users["other"].id,
    )
    context.session.add(stored)
    await context.session.commit()
    args = [
        "requests",
        "refresh-route",
        "--leave-request-id",
        str(stored.id),
        "--expected-revision",
        "1",
    ]
    code, preview = await context.invoke(*args, "--dry-run")
    assert code == 0 and preview["data"]["route_status"] == "refresh_required"
    assert preview["data"]["current_actions"] == ["refresh_route"]
    code, result = await context.invoke(
        *args, "--apply", "--expect", preview["data"]["plan_sha256"]
    )
    assert code == 0 and result["data"]["route_status"] == "pending_supervisor"
    assert result["data"]["record_revision"] == 2
    await context.session.refresh(stored)
    assert stored.assigned_supervisor_user_id == context.users["supervisor"].id
    event = await context.session.scalar(
        select(ActivityLog).where(
            ActivityLog.entity_id == stored.id,
            ActivityLog.action == "hr.leave_request.rerouted",
        )
    )
    assert event.user_id == context.users["hr"].id


async def test_hr09_baseline_cli_actor_digest_exact_receipt_and_replay(leave_cli_api):
    context = leave_cli_api
    selection = _baseline_args(context)
    code, read = await context.invoke("baseline", "preview", *selection)
    assert code == 0 and read["data"]["preview"]["receipt_id"] is None
    args = ["baseline", "apply", *selection]
    code, preview = await context.invoke(*args, "--dry-run")
    assert code == 0 and not await _count(context, HrLeaveEntitlementBaseline)
    assert not any(path.endswith("/apply") for _, path in context.calls)
    code, result = await context.invoke(
        *args, "--apply", "--expect", preview["data"]["plan_sha256"]
    )
    assert code == 0 and result["data"]["balance_days"] == "2.00"
    receipt = await context.session.get(
        HrLeaveEntitlementBaseline, UUID(result["data"]["receipt_id"])
    )
    assert receipt.reviewed_by_id == context.users["hr"].id
    assert (
        receipt.plan_digest
        == result["data"]["receipt_digest"]
        == preview["data"]["preview"]["digest"]
    )
    assert receipt.verified_balance == Decimal("2.00")
    assert (await context.invoke(*args, "--dry-run", who="reviewer"))[0] == 4
    code, retry = await context.invoke(*args, "--dry-run")
    assert code == 0 and retry["data"]["preview"]["receipt_id"] == str(receipt.id)
    code, replay = await context.invoke(*args, "--apply", "--expect", retry["data"]["plan_sha256"])
    assert code == 0 and replay["data"]["receipt_id"] == str(receipt.id)
    assert await _count(context, HrLeaveEntitlementBaseline) == 1
    assert await _count(context, HrLeaveLedger, HrLeaveLedger.entry_type == "adjustment") == 1
    assert await _count(context, HrLeaveAccrual) == 0
    assert (
        await _count(
            context, ActivityLog, ActivityLog.action == "hr.leave_entitlement_baseline.reconciled"
        )
        == 1
    )


@pytest.mark.parametrize("change", ["actor", "payload", "revision", "unapproved_policy"])
async def test_hr09_baseline_cli_and_api_refuse_changed_review_without_effects(
    leave_cli_api, change
):
    context = leave_cli_api
    selection = _baseline_args(context)
    code, preview = await context.invoke("baseline", "apply", *selection, "--dry-run")
    assert code == 0
    if change == "payload":
        selection[selection.index("--verified-balance") + 1] = "1.00"
    if change == "revision":
        context.employee.record_revision += 1
        await context.session.commit()
    if change == "unapproved_policy":
        context.policy.status = "draft"
        await context.session.commit()
    code, _ = await context.invoke(
        "baseline",
        "apply",
        *selection,
        "--apply",
        "--expect",
        preview["data"]["plan_sha256"],
        who="reviewer" if change == "actor" else "hr",
    )
    assert code == 4
    assert not await _count(context, HrLeaveEntitlementBaseline)
    assert not await _count(context, HrLeaveLedger, HrLeaveLedger.entry_type == "adjustment")
    assert not any(path.endswith("/apply") for _, path in context.calls)
    payload = {
        "employee_id": str(context.employee.id),
        "leave_type_id": str(context.paid.id),
        "year": 2026,
        "as_of_date": DAY.isoformat(),
        "verified_balance": "2.00",
        "recognized_due_dates": ["2026-01-01"],
        "supporting_reference": "Synthetic confidential baseline reference",
        "expected_digest": preview["data"]["preview"]["digest"],
    }
    if change == "payload":
        payload["verified_balance"] = "1.00"
    response = await context.client.post(
        f"{BASE}/leave/entitlement-baseline/apply",
        json=payload,
        headers=_auth(context.tokens["reviewer" if change == "actor" else "hr"]),
    )
    assert response.status_code == 409
    assert not await _count(context, HrLeaveEntitlementBaseline)
    assert (await context.invoke("baseline", "preview", *selection, who="supervisor"))[0] == 3
