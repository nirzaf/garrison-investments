"""GARR-79 / 60-finding HR-07: existing manual due/apply regressions.

Synthetic business users use the existing grants and normal password/OTP login.
No scheduler, automatic execution identity, persisted grant or policy is added.
"""

from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import database
from app.config import get_settings
from app.middleware import audit
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrEmployee,
    HrEmploymentChange,
    HrEmploymentHistory,
    HrEmploymentPeriod,
    HrLeaveRequest,
    HrLeaveType,
    HrOffboardingCase,
    HrOnboardingCase,
)
from app.models.notification import Notification
from app.models.task_outbox import TaskOutbox, notification_email_outbox_dedupe_key
from app.models.user import User
from app.services.hr_service import HrService
from app.utils.permissions import ROLE_PERMISSIONS
from app.utils.security import utc_now
from tests.password_fixtures import hash_fixture_password
from tests.test_hr import _auth, _client, _login
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool

BASE = "/api/v1/hr"
DUE = f"{BASE}/employment-changes/due"
PASSWORD = "Synthetic-HR07-only!"


@pytest.fixture
async def manual_context(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[SimpleNamespace]:
    assert await database.check_database(), "HR-07 requires disposable PostgreSQL"
    assert get_settings().log_purge_enabled is False
    permissions = deepcopy(ROLE_PERMISSIONS)
    clock = SimpleNamespace(today=date(2026, 11, 29))
    monkeypatch.setattr("app.services.hr_service.business_today", lambda: clock.today)
    monkeypatch.setattr("app.services.hr_workforce_service.business_today", lambda: clock.today)
    async with database.engine.connect() as connection:
        transaction = await connection.begin()
        factory = async_sessionmaker(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        # Only session construction changes: authentication, grants and services execute.
        monkeypatch.setattr(database, "AsyncSessionLocal", factory)
        monkeypatch.setattr(audit, "AsyncSessionLocal", factory)
        try:
            async with factory() as session, _client() as client:
                actors = [
                    User(
                        id=uuid4(),
                        email=f"hr07-{uuid4().hex}@example.com",
                        full_name=f"Synthetic HR07 {label}",
                        role=role,
                        is_active=True,
                        must_change_password=False,
                        password_hash=hash_fixture_password(PASSWORD),
                    )
                    for label, role in (
                        ("maker", "hr_manager"),
                        ("reviewer", "hr_manager"),
                        ("old-manager", "group_project_manager"),
                        ("new-manager", "group_project_manager"),
                        ("worker", "quantity_surveyor"),
                    )
                ]
                session.add_all(actors)
                await session.commit()
                context = SimpleNamespace(
                    session=session,
                    client=client,
                    clock=clock,
                    maker=actors[0],
                    reviewer=actors[1],
                    old_manager=actors[2],
                    new_manager=actors[3],
                    worker=actors[4],
                )
                for actor in actors:
                    await employee(context, actor.role, user_id=actor.id)
                context.maker_headers = _auth(await _login(client, actors[0].email, PASSWORD))
                context.reviewer_headers = _auth(await _login(client, actors[1].email, PASSWORD))
                yield context
        finally:
            await transaction.rollback()
            assert ROLE_PERMISSIONS == permissions


async def employee(context, label: str, **values) -> HrEmployee:
    row = HrEmployee(
        id=uuid4(),
        employee_code=f"SYN-HR07-{uuid4().hex[:12]}",
        first_name="Synthetic",
        last_name=label,
        full_name=f"Synthetic {label}",
        employment_status="active",
        join_date=date(2025, 1, 1),
    )
    for key, value in values.items():
        setattr(row, key, value)
    context.session.add(row)
    await context.session.commit()
    return row


def change_path(employee_id: UUID, change_id: str) -> str:
    return f"{BASE}/employees/{employee_id}/employment-changes/{change_id}"


async def proposal(
    context, emp, *, days=0, decision="approved", change_type="transfer", updates=None
) -> dict:
    response = await context.client.post(
        f"{BASE}/employees/{emp.id}/employment-changes",
        headers=context.maker_headers,
        json={
            "change_type": change_type,
            "employee_revision": emp.record_revision,
            "effective_date": (context.clock.today + timedelta(days=days)).isoformat(),
            "reason": "Synthetic reviewed HR07 change",
            "updates": updates if updates is not None else {"work_location": "Synthetic site"},
        },
    )
    assert response.status_code == 201
    change = response.json()
    if decision is not None:
        response = await context.client.post(
            f"{change_path(emp.id, change['id'])}/decision",
            headers=context.reviewer_headers,
            json={"decision": decision, "reason": "Synthetic independent review"},
        )
        assert response.status_code == 200
        change = response.json()
        assert change["decided_by"] == str(context.reviewer.id)
    return change


async def stored(session: AsyncSession, model, predicate) -> list[tuple]:
    """Compare stored columns without logging or decrypting their contents."""
    return [
        tuple(row)
        for row in await session.execute(
            select(model.__table__).where(predicate).order_by(model.id)
        )
    ]


async def employment_state(context, employee_id: UUID) -> tuple:
    session = context.session
    return (
        await stored(session, HrEmployee, HrEmployee.id == employee_id),
        await stored(session, HrEmploymentChange, HrEmploymentChange.employee_id == employee_id),
        await stored(session, HrEmploymentHistory, HrEmploymentHistory.employee_id == employee_id),
        await stored(session, HrEmploymentPeriod, HrEmploymentPeriod.employee_id == employee_id),
        await stored(session, HrOnboardingCase, HrOnboardingCase.employee_id == employee_id),
    )


async def change_audits(context, change_id: str) -> list[ActivityLog]:
    return list(
        await context.session.scalars(
            select(ActivityLog)
            .where(
                ActivityLog.entity_id == UUID(change_id),
                ActivityLog.entity_type == "hr_employment_changes",
            )
            .order_by(ActivityLog.action)
        )
    )


async def due_changes(context) -> list[dict]:
    async def page(offset: int) -> dict:
        response = await context.client.get(
            DUE, headers=context.reviewer_headers, params={"limit": 50, "offset": offset}
        )
        assert response.status_code == 200
        return response.json()

    first = await page(0)
    changes = first["items"]
    for offset in range(50, first["total"], 50):
        changes.extend((await page(offset))["items"])
    assert len(changes) == first["total"]
    return changes


async def leave_email_outbox(context, request_id: UUID) -> list[tuple]:
    ids = await context.session.scalars(
        select(Notification.id).where(Notification.reference_id == request_id)
    )
    return await stored(
        context.session,
        TaskOutbox,
        TaskOutbox.dedupe_key.in_([notification_email_outbox_dedupe_key(id_) for id_ in ids]),
    )


async def test_hr07_due_queue_is_bounded_stable_minimal_and_read_only(manual_context):
    c = manual_context
    c.clock.today += timedelta(days=1)
    existing = await due_changes(c)
    c.clock.today -= timedelta(days=1)
    cases = []
    for label, days, decision in (
        ("overdue", 0, "approved"),
        ("due-a", 1, "approved"),
        ("due-b", 1, "approved"),
        ("future", 2, "approved"),
        ("proposed", 0, None),
        ("rejected", 0, "rejected"),
    ):
        emp = await employee(c, label)
        change = await proposal(c, emp, days=days, decision=decision)
        cases.append((emp, change))
    c.clock.today += timedelta(days=1)
    before = [await employment_state(c, emp.id) for emp, _ in cases]
    expected = sorted(
        [*existing, *(row for _, row in cases[:3])],
        key=lambda row: (row["effective_date"], UUID(row["id"])),
    )
    page = await c.client.get(DUE, headers=c.reviewer_headers, params={"limit": 50})
    assert page.status_code == 200 and page.headers["cache-control"] == "no-store"
    assert page.json()["as_of"] == c.clock.today.isoformat()
    assert page.json()["total"] == len(expected)
    listed = await due_changes(c)
    assert [row["id"] for row in listed] == [row["id"] for row in expected]
    assert page.json()["items"] == listed[:50]
    fixture_ids = {row["id"] for _, row in cases[:3]}
    for row in listed:
        assert set(row) == {
            "id",
            "employee_id",
            "employee_code",
            "change_type",
            "effective_date",
            "revision_matches",
        }
        if row["id"] in fixture_ids:
            assert row["revision_matches"] is True
    fixture_offsets = [index for index, row in enumerate(listed) if row["id"] in fixture_ids]
    for offset in [*fixture_offsets, len(expected)]:
        response = await c.client.get(
            DUE, headers=c.reviewer_headers, params={"limit": 1, "offset": offset}
        )
        assert response.status_code == 200
        assert response.json()["items"] == listed[offset : offset + 1]
        assert response.json()["total"] == len(expected)
    assert [await employment_state(c, emp.id) for emp, _ in cases] == before
    for index, (_, change) in enumerate(cases):
        assert len(await change_audits(c, change["id"])) == (1 if index == 4 else 2)


@pytest.mark.parametrize("params", ({"limit": 0}, {"limit": 51}, {"offset": -1}))
async def test_hr07_due_queue_validates_existing_pagination(manual_context, params):
    response = await manual_context.client.get(
        DUE, headers=manual_context.reviewer_headers, params=params
    )
    assert response.status_code == 422


@pytest.mark.parametrize("late_days", (0, 2), ids=("effective-day", "overdue"))
async def test_hr07_manual_apply_waits_for_due_date_and_replays_once(manual_context, late_days):
    c = manual_context
    emp = await employee(c, "dated")
    change = await proposal(c, emp, days=1)
    path = change_path(emp.id, change["id"])
    before = await employment_state(c, emp.id)
    early = await c.client.post(f"{path}/apply", headers=c.maker_headers)
    assert early.status_code == 409
    assert await employment_state(c, emp.id) == before
    c.clock.today += timedelta(days=1 + late_days)
    assert change["id"] in {row["id"] for row in await due_changes(c)}
    applied = await c.client.post(f"{path}/apply", headers=c.maker_headers)
    assert applied.status_code == 200
    result = applied.json()
    assert result["status"] == "applied" and result["applied_by"] == str(c.maker.id)
    assert result["employee_revision"] == change["employee_revision"]
    assert result["applied_employee_revision"] == change["employee_revision"] + 1
    assert (
        result["updates"] == change["updates"]
        and result["effective_date"] == change["effective_date"]
    )
    assert result["proposed_by"] == str(c.maker.id)
    assert result["decided_by"] == str(c.reviewer.id)
    assert result["decided_at"] <= result["applied_at"]
    frozen = await employment_state(c, emp.id)
    replay = await c.client.post(f"{path}/apply", headers=c.reviewer_headers)
    assert replay.status_code == 200 and replay.json() == result
    assert await employment_state(c, emp.id) == frozen
    history = list(
        await c.session.scalars(
            select(HrEmploymentHistory).where(HrEmploymentHistory.employee_id == emp.id)
        )
    )
    assert len(history) == 1
    assert history[0].effective_date.isoformat() == change["effective_date"]
    assert history[0].actor_user_id == c.maker.id
    assert history[0].new_snapshot["work_location"] == "Synthetic site"
    audits = await change_audits(c, change["id"])
    assert [event.action for event in audits] == [
        "hr.employment_change.applied",
        "hr.employment_change.approved",
        "hr.employment_change.proposed",
    ]
    assert audits[0].user_id == c.maker.id
    assert change["id"] not in {row["id"] for row in await due_changes(c)}


@pytest.mark.parametrize("decision", (None, "rejected"), ids=("proposed", "rejected"))
async def test_hr07_nonapproved_due_change_keeps_all_domain_columns(manual_context, decision):
    c = manual_context
    emp = await employee(c, "nonapproved")
    change = await proposal(c, emp, decision=decision)
    before = await employment_state(c, emp.id)
    events = len(await change_audits(c, change["id"]))
    response = await c.client.post(
        f"{change_path(emp.id, change['id'])}/apply", headers=c.maker_headers
    )
    assert response.status_code == 409
    assert await employment_state(c, emp.id) == before
    assert len(await change_audits(c, change["id"])) == events
    assert change["id"] not in {row["id"] for row in await due_changes(c)}


async def test_hr07_stale_approved_change_stops_without_blocking_another_manual_apply(
    manual_context,
):
    c = manual_context
    stale = await employee(c, "stale")
    healthy = await employee(c, "healthy")
    old = await proposal(c, stale)
    current = await proposal(c, healthy)
    edit = await c.client.patch(
        f"{BASE}/employees/{stale.id}",
        headers=c.maker_headers,
        json={"expected_revision": stale.record_revision, "work_location": "Intervening site"},
    )
    assert edit.status_code == 200
    before = await employment_state(c, stale.id)
    events = len(await change_audits(c, old["id"]))
    fixture_ids = {old["id"], current["id"]}
    assert {
        row["id"]: row["revision_matches"]
        for row in await due_changes(c) if row["id"] in fixture_ids
    } == {
        old["id"]: False,
        current["id"]: True,
    }
    refused = await c.client.post(
        f"{change_path(stale.id, old['id'])}/apply", headers=c.maker_headers
    )
    assert refused.status_code == 409 and refused.json()["error_code"] == "REVISION_CONFLICT"
    assert await employment_state(c, stale.id) == before
    assert len(await change_audits(c, old["id"])) == events
    applied = await c.client.post(
        f"{change_path(healthy.id, current['id'])}/apply", headers=c.maker_headers
    )
    assert applied.status_code == 200
    remaining = {row["id"] for row in await due_changes(c)}
    assert remaining & fixture_ids == {old["id"]}
    assert await employment_state(c, stale.id) == before


async def manager_transfer(context):
    c = context
    old = await c.session.scalar(select(HrEmployee).where(HrEmployee.user_id == c.old_manager.id))
    new = await c.session.scalar(select(HrEmployee).where(HrEmployee.user_id == c.new_manager.id))
    emp = await c.session.scalar(select(HrEmployee).where(HrEmployee.user_id == c.worker.id))
    assert old is not None and new is not None and emp is not None
    emp.manager_employee_id = old.id
    emp.line_manager_reviewer_id = old.id
    leave_type = HrLeaveType(
        id=uuid4(),
        code=f"SYN-HR07-{uuid4().hex[:10]}",
        name="Synthetic HR07 leave",
        is_paid=True,
        is_active=True,
        policy_required=False,
    )
    c.session.add(leave_type)
    await c.session.flush()
    request = HrLeaveRequest(
        id=uuid4(),
        employee_id=emp.id,
        leave_type_id=leave_type.id,
        start_date=c.clock.today + timedelta(days=10),
        end_date=c.clock.today + timedelta(days=10),
        days_requested=Decimal("1.00"),
        status="submitted",
        requested_by_id=c.worker.id,
        record_revision=1,
        approval_route="supervisor",
        assigned_supervisor_user_id=c.old_manager.id,
    )
    c.session.add(request)
    await c.session.commit()
    change = await proposal(c, emp, updates={"manager_employee_id": str(new.id)})
    return emp, request, new, change


async def test_hr07_manual_manager_transfer_reroutes_once_in_same_transaction(manual_context):
    c = manual_context
    emp, request, new, change = await manager_transfer(c)
    path = f"{change_path(emp.id, change['id'])}/apply"
    response = await c.client.post(path, headers=c.maker_headers)
    assert response.status_code == 200
    await c.session.refresh(emp)
    await c.session.refresh(request)
    assert emp.manager_employee_id == new.id and emp.line_manager_reviewer_id is None
    assert emp.record_revision == 2 and emp.primary_project_id is None
    assert request.status == "submitted" and request.record_revision == 2
    assert request.approval_route == "supervisor"
    assert request.assigned_supervisor_user_id == c.new_manager.id
    events = list(
        await c.session.scalars(
            select(ActivityLog).where(
                ActivityLog.entity_id == request.id,
                ActivityLog.action == "hr.leave_request.rerouted",
            )
        )
    )
    assert len(events) == 1 and events[0].user_id == c.maker.id
    notices = await stored(c.session, Notification, Notification.reference_id == request.id)
    recipients = list(
        await c.session.scalars(
            select(Notification.user_id).where(
                Notification.reference_id == request.id,
                Notification.event_code == "rerouted",
                Notification.event_revision == 2,
            )
        )
    )
    assert recipients == [c.new_manager.id]
    outbox = await leave_email_outbox(c, request.id)
    assert len(outbox) == 1
    frozen = await employment_state(c, emp.id)
    leave = await stored(c.session, HrLeaveRequest, HrLeaveRequest.id == request.id)
    replay = await c.client.post(path, headers=c.reviewer_headers)
    assert replay.status_code == 200 and replay.json() == response.json()
    assert await employment_state(c, emp.id) == frozen
    assert await stored(c.session, HrLeaveRequest, HrLeaveRequest.id == request.id) == leave
    assert await stored(c.session, Notification, Notification.reference_id == request.id) == notices
    assert await leave_email_outbox(c, request.id) == outbox
    assert (
        await c.session.scalar(
            select(func.count(HrEmploymentHistory.id)).where(
                HrEmploymentHistory.employee_id == emp.id,
                HrEmploymentHistory.change_type == "transfer",
            )
        )
        == 1
    )
    assert (
        await c.session.scalar(
            select(func.count(ActivityLog.id)).where(
                ActivityLog.entity_id == request.id,
                ActivityLog.action == "hr.leave_request.rerouted",
            )
        )
        == 1
    )


async def test_hr07_reroute_failure_rolls_back_change_history_and_notifications(
    manual_context, monkeypatch
):
    c = manual_context
    emp, request, _, change = await manager_transfer(c)
    before = await employment_state(c, emp.id)
    leave = await stored(c.session, HrLeaveRequest, HrLeaveRequest.id == request.id)
    notices = await stored(c.session, Notification, Notification.reference_id == request.id)
    outbox = await leave_email_outbox(c, request.id)
    count_outbox = select(func.count()).select_from(TaskOutbox)
    outbox_count = await c.session.scalar(count_outbox)
    events = await stored(
        c.session, ActivityLog, ActivityLog.entity_id.in_((emp.id, request.id, UUID(change["id"])))
    )
    reroute = HrService._reroute_pending_leave_request

    async def unavailable_after_staging(self, leave_request, employee_record, actor):
        await reroute(self, leave_request, employee_record, actor)
        raise RuntimeError("Synthetic HR07 transaction failure")

    with monkeypatch.context() as patch:
        patch.setattr(HrService, "_reroute_pending_leave_request", unavailable_after_staging)
        with pytest.raises(RuntimeError, match="Synthetic HR07 transaction failure"):
            await c.client.post(
                f"{change_path(emp.id, change['id'])}/apply", headers=c.maker_headers
            )
    assert await employment_state(c, emp.id) == before
    assert await stored(c.session, HrLeaveRequest, HrLeaveRequest.id == request.id) == leave
    assert await stored(c.session, Notification, Notification.reference_id == request.id) == notices
    assert await leave_email_outbox(c, request.id) == outbox
    assert await c.session.scalar(count_outbox) == outbox_count
    assert (
        await stored(
            c.session,
            ActivityLog,
            ActivityLog.entity_id.in_((emp.id, request.id, UUID(change["id"]))),
        )
        == events
    )
    retried = await c.client.post(
        f"{change_path(emp.id, change['id'])}/apply", headers=c.maker_headers
    )
    assert retried.status_code == 200 and retried.json()["status"] == "applied"
    assert len(await leave_email_outbox(c, request.id)) == 1


@pytest.mark.parametrize("prior_period_exists", (False, True))
async def test_hr07_manual_rehire_retains_prior_period_and_creates_one_history(
    manual_context, prior_period_exists
):
    c = manual_context
    ended_on = c.clock.today - timedelta(days=30)
    emp = await employee(c, "former", employment_status="resigned", termination_date=ended_on)
    separation = HrOffboardingCase(
        id=uuid4(),
        employee_id=emp.id,
        separation_type="resignation",
        last_working_date=ended_on,
        status="completed",
        rehire_eligible=True,
        initiated_by_id=c.maker.id,
        completed_by_id=c.reviewer.id,
        completed_at=utc_now(),
    )
    c.session.add(separation)
    prior_history = HrEmploymentHistory(
        id=uuid4(),
        employee_id=emp.id,
        change_type="offboarding_completed",
        effective_date=ended_on,
        actor_user_id=c.reviewer.id,
        previous_snapshot={"employment_status": "active"},
        new_snapshot={"employment_status": "resigned"},
        reason="Synthetic historical separation",
    )
    c.session.add(prior_history)
    await c.session.flush()
    if prior_period_exists:
        c.session.add(
            HrEmploymentPeriod(
                employee_id=emp.id,
                started_on=emp.join_date,
                ended_on=ended_on,
                separation_case_id=separation.id,
            )
        )
    # Historical source rows only; proposal, independent review and apply are real services.
    await c.session.commit()
    historic = await stored(c.session, HrEmploymentPeriod, HrEmploymentPeriod.employee_id == emp.id)
    separation_before = await stored(
        c.session, HrOffboardingCase, HrOffboardingCase.id == separation.id
    )
    history_before = await stored(
        c.session, HrEmploymentHistory, HrEmploymentHistory.id == prior_history.id
    )
    change = await proposal(
        c,
        emp,
        change_type="rehire",
        updates={
            "separation_case_id": str(separation.id),
            "employment_category": "probation",
            "probation_days": 90,
        },
    )
    path = f"{change_path(emp.id, change['id'])}/apply"
    applied = await c.client.post(path, headers=c.maker_headers)
    assert applied.status_code == 200
    await c.session.refresh(emp)
    assert emp.employment_status == "onboarding" and emp.record_revision == 2
    assert emp.join_date == c.clock.today and emp.termination_date is None
    periods = list(
        await c.session.scalars(
            select(HrEmploymentPeriod)
            .where(HrEmploymentPeriod.employee_id == emp.id)
            .order_by(HrEmploymentPeriod.started_on)
        )
    )
    assert len(periods) == 2
    assert periods[0].started_on == date(2025, 1, 1) and periods[0].ended_on == ended_on
    assert periods[0].separation_case_id == separation.id
    if historic:
        assert (
            await stored(c.session, HrEmploymentPeriod, HrEmploymentPeriod.id == periods[0].id)
            == historic
        )
    assert periods[1].started_on == c.clock.today and periods[1].ended_on is None
    assert periods[1].rehire_change_id == UUID(change["id"])
    assert periods[1].onboarding_case_id is not None
    assert (
        await stored(c.session, HrOffboardingCase, HrOffboardingCase.id == separation.id)
        == separation_before
    )
    frozen = await employment_state(c, emp.id)
    replay = await c.client.post(path, headers=c.reviewer_headers)
    assert replay.status_code == 200 and replay.json() == applied.json()
    assert await employment_state(c, emp.id) == frozen
    assert (
        await stored(c.session, HrEmploymentHistory, HrEmploymentHistory.id == prior_history.id)
        == history_before
    )
    assert (
        await c.session.scalar(
            select(func.count(HrEmploymentHistory.id)).where(
                HrEmploymentHistory.employee_id == emp.id,
                HrEmploymentHistory.change_type == "rehire",
            )
        )
        == 1
    )
    assert (
        await c.session.scalar(
            select(func.count(HrOnboardingCase.id)).where(HrOnboardingCase.employee_id == emp.id)
        )
        == 1
    )
