"""SO-03 synthetic guard/diagnostic checks; no payroll calculation or posting."""

import hashlib
import itertools
import json
from datetime import date, time, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from app.config import get_settings
from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrAttendanceCorrection,
    HrAttendanceEntry,
    HrEmployee,
    HrLeaveLedger,
    HrOvertimeRequest,
    HrPayrollClosure,
    HrPayrollCorrection,
    HrPayrollExport,
    HrPayrollLine,
    HrPayrollPeriod,
    HrPayrollRun,
    HrPayrollSettlementEvent,
    HrPayslipPublication,
    HrShiftAssignment,
    HrSiteAttendanceSubmission,
    HrTimesheet,
    HrWorkCalendar,
)
from app.models.notification import Notification
from app.models.project_member import ProjectMember
from app.services.hr_crypto import encrypt_hr_value
from app.services.hr_payroll_snapshot import _line_hash
from app.utils.permissions import (
    PERMISSION_HR_PAYROLL_APPROVE,
    PERMISSION_HR_PAYROLL_PREPARE,
    PERMISSION_HR_PAYROLL_SENSITIVE,
    ROLE_PERMISSIONS,
    roles_with_permission,
)
from app.utils.security import utc_now
from scripts.report_legacy_site_workflows import report
from tests.test_inventory import (
    create_project,
    create_test_client,
    create_user,
    login_for_token,
    skip_if_database_unavailable,
)

pytestmark = pytest.mark.asyncio
_days = itertools.count()
BLOCKERS = ("locked_timesheet", "locked_payroll_period", "closed_payroll_period", "approved_run")


@pytest.fixture(autouse=True)
async def isolated_engine_pool(monkeypatch):
    await engine.dispose()
    monkeypatch.setenv("HR_ENCRYPTION_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    yield
    await engine.dispose()
    get_settings.cache_clear()


@pytest.fixture
async def site():
    await skip_if_database_unavailable()
    # Each scenario has a separate date: period guards intentionally cover all employees.
    day = date(2023, 3, 1) + timedelta(days=next(_days))
    accounts = {
        name: await create_user(role)
        for name, role in (
            ("recorder", "site_supervisor"),
            ("peer", "site_supervisor"),
            ("engineer", "mep_project_manager"),
            ("foreign", "mep_project_manager"),
            ("hr", "hr_manager"),
            ("subject", "hr_manager"),
        )
    }
    manager, _ = await create_user("group_project_manager")
    project = await create_project(manager, accounts["engineer"][0])
    async with AsyncSessionLocal.begin() as session:
        calendar = HrWorkCalendar(
            code=f"SO03-{uuid4().hex[:8]}",
            name="Synthetic dated site calendar",
            project_id=project.id,
            timezone="Asia/Qatar",
            status="published",
            published_at=utc_now(),
            effective_from=day,
            effective_to=day,
        )
        employee = HrEmployee(
            employee_code=f"SO03-{uuid4().hex[:8]}",
            first_name="Synthetic",
            last_name="Lock fixture",
            full_name="Synthetic Lock Fixture",
            employment_status="active",
            join_date=day - timedelta(days=30),
            user_id=accounts["subject"][0].id,
        )
        session.add_all([calendar, employee])
        session.add_all(
            ProjectMember(project_id=project.id, user_id=accounts[name][0].id)
            for name in ("recorder", "peer")
        )
        await session.flush()
        session.add(
            HrShiftAssignment(
                employee_id=employee.id,
                calendar_id=calendar.id,
                project_id=project.id,
                shift_name="Synthetic dated assignment",
                effective_from=day,
                effective_to=day,
                start_time=time(7),
                end_time=time(16),
            )
        )
    body = {
        "employee_id": str(employee.id),
        "project_id": str(project.id),
        "work_date": day.isoformat(),
        "attendance_status": "present",
        "worked_hours": "8.00",
        "overtime_hours": "0.00",
        "historical_remediation": True,
        "historical_reason": "Synthetic dated register.",
    }
    async with create_test_client() as client:
        headers = {
            name: {"Authorization": f"Bearer {await login_for_token(client, user, password)}"}
            for name, (user, password) in accounts.items()
        }
        created = await client.post(
            "/api/v1/hr/site-attendance",
            headers=headers["recorder"],
            json=body,
        )
        assert created.status_code == 201, created.text
        yield {
            "client": client,
            "headers": headers,
            "body": body,
            "accounts": accounts,
            "employee": employee,
            "day": day,
            "project": project,
            "entry": created.json(),
        }


async def _advance(site, stage="approved"):
    for next_stage, actor in (("engineer", "engineer"), ("hr", "hr")):
        if site["entry"]["stage"] == stage:
            break
        response = await site["client"].post(
            f"/api/v1/hr/site-attendance/{site['entry']['id']}/decision",
            headers=site["headers"][actor],
            json={
                "stage": next_stage,
                "decision": "approved",
                "expected_revision": site["entry"]["record_revision"],
            },
        )
        assert response.status_code == 200, response.text
        site["entry"] = response.json()


async def _block(site, blocker):
    async with AsyncSessionLocal.begin() as session:
        if blocker == "locked_timesheet":
            row = HrTimesheet(
                id=uuid4(),
                employee_id=site["employee"].id,
                project_id=site["project"].id,
                period_start=site["day"],
                period_end=site["day"],
                status="locked",
                regular_hours=Decimal("8.00"),
                overtime_hours=Decimal("0.00"),
                approved_by_id=site["accounts"]["hr"][0].id,
                approved_at=utc_now(),
            )
            session.add(row)
            return row.id, None
        period = HrPayrollPeriod(
            id=uuid4(),
            period_code=f"SO03-{uuid4().hex[:8]}",
            period_start=site["day"],
            period_end=site["day"],
            pay_date=site["day"],
            status={
                "locked_payroll_period": "locked",
                "closed_payroll_period": "closed",
                "approved_run": "open",
            }[blocker],
        )
        session.add(period)
        await session.flush()
        if blocker != "approved_run":
            return period.id, period.id
        # Deliberately inconsistent synthetic state tests the independent approved-run guard.
        run = HrPayrollRun(
            id=uuid4(),
            payroll_period_id=period.id,
            status="approved",
            prepared_by_id=site["accounts"]["hr"][0].id,
            approved_by_id=site["accounts"]["subject"][0].id,
            approved_at=utc_now(),
            snapshot_encrypted=encrypt_hr_value("Synthetic immutable guard fixture"),
        )
        session.add(run)
        return run.id, period.id


async def _state(site):
    employee_id = site["employee"].id
    entries = select(HrAttendanceEntry.id).where(HrAttendanceEntry.employee_id == employee_id)
    periods = select(HrPayrollPeriod.id).where(
        HrPayrollPeriod.period_start <= site["day"],
        HrPayrollPeriod.period_end >= site["day"],
    )
    runs = select(HrPayrollRun.id).where(HrPayrollRun.payroll_period_id.in_(periods))
    lines = select(HrPayrollLine.id).where(HrPayrollLine.payroll_run_id.in_(runs))
    queries = (
        (HrAttendanceEntry, HrAttendanceEntry.employee_id == employee_id),
        (HrSiteAttendanceSubmission, HrSiteAttendanceSubmission.entry_id.in_(entries)),
        (HrAttendanceCorrection, HrAttendanceCorrection.employee_id == employee_id),
        (HrOvertimeRequest, HrOvertimeRequest.employee_id == employee_id),
        (HrTimesheet, HrTimesheet.employee_id == employee_id),
        (HrLeaveLedger, HrLeaveLedger.employee_id == employee_id),
        (HrPayrollPeriod, HrPayrollPeriod.id.in_(periods)),
        (HrPayrollRun, HrPayrollRun.id.in_(runs)),
        (HrPayrollLine, HrPayrollLine.id.in_(lines)),
        (HrPayrollClosure, HrPayrollClosure.run_id.in_(runs)),
        (HrPayslipPublication, HrPayslipPublication.run_id.in_(runs)),
        (HrPayrollExport, HrPayrollExport.run_id.in_(runs)),
        (HrPayrollCorrection, HrPayrollCorrection.line_id.in_(lines)),
        (HrPayrollSettlementEvent, HrPayrollSettlementEvent.run_id.in_(runs)),
        (ActivityLog, ActivityLog.entity_id.in_(entries)),
        (Notification, Notification.reference_id.in_(entries)),
    )
    state = {}
    async with AsyncSessionLocal() as session:
        for model, condition in queries:
            rows = (await session.execute(select(*model.__table__.columns).where(condition))).all()
            state[model.__tablename__] = sorted(
                json.dumps(dict(row._mapping), sort_keys=True, default=str) for row in rows
            )
    return state


@pytest.mark.parametrize("blocker", BLOCKERS)
@pytest.mark.parametrize("stage", ("approved", "pending_engineer", "pending_hr"))
async def test_so03_site_writes_preserve_locked_originals(site, blocker, stage):
    await _advance(site, stage)
    await _block(site, blocker)
    before = await _state(site)
    path = f"/api/v1/hr/site-attendance/{site['entry']['id']}"
    client, headers = site["client"], site["headers"]
    responses = [
        await client.post(
            "/api/v1/hr/site-attendance",
            headers=headers["recorder"],
            json=site["body"],
        )
    ]
    if stage == "approved":
        responses.append(
            await client.post(
                f"{path}/correction",
                headers=headers["recorder"],
                json={
                    **site["body"],
                    "expected_revision": site["entry"]["record_revision"],
                    "correction_reason": "Synthetic correction must retain the lock.",
                },
            )
        )
    else:
        actor = "engineer" if stage == "pending_engineer" else "hr"
        responses.append(
            await client.post(
                f"{path}/decision",
                headers=headers[actor],
                json={
                    "stage": actor,
                    "decision": "approved",
                    "expected_revision": site["entry"]["record_revision"],
                },
            )
        )
    responses.append(
        await client.post(
            "/api/v1/hr/attendance/corrections",
            headers=headers["hr"],
            json={
                "employee_id": str(site["employee"].id),
                "work_date": site["day"].isoformat(),
                "attendance_entry_id": site["entry"]["id"],
                "requested_status": "present",
                "requested_worked_hours": site["body"]["worked_hours"],
                "reason": "Synthetic alternate route must retain the lock.",
            },
        )
    )
    for response in responses:
        assert response.status_code == 409, response.text
        assert response.json()["error_code"] == "APP_ERROR"
        assert "locked timesheet period" in response.json()["detail"]
    assert await _state(site) == before


@pytest.mark.parametrize("blocker", BLOCKERS)
async def test_so03_restricted_report_links_blocker_without_hours_or_mutation(
    site, blocker, capsys
):
    await _advance(site)
    blocked_id, period_id = await _block(site, blocker)
    before = await _state(site)
    await report(categories=["locked_site_attendance"])
    findings = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    finding = next(row for row in findings if row["id"] == site["entry"]["id"])
    assert finding == {
        "finding": "locked_site_attendance",
        "id": site["entry"]["id"],
        "project_id": str(site["project"].id),
        "work_date": site["day"].isoformat(),
        "revision": site["entry"]["record_revision"],
        "blocker": blocker,
        "blocked_record_id": str(blocked_id),
        "payroll_period_id": str(period_id) if period_id else None,
        "period_start": site["day"].isoformat(),
        "period_end": site["day"].isoformat(),
        "disposition": "blocked_policy",
    }
    assert all(row["finding"] == "locked_site_attendance" for row in findings)
    assert await _state(site) == before


@pytest.mark.parametrize("actor,expected", (("peer", 404), ("foreign", 403), ("hr", 403)))
async def test_so03_locked_correction_keeps_actor_scope(site, actor, expected):
    await _advance(site)
    await _block(site, "locked_timesheet")
    before = await _state(site)
    response = await site["client"].post(
        f"/api/v1/hr/site-attendance/{site['entry']['id']}/correction",
        headers=site["headers"][actor],
        json={
            **site["body"],
            "expected_revision": site["entry"]["record_revision"],
            "correction_reason": "Synthetic forbidden actor.",
        },
    )
    assert response.status_code == expected, response.text
    foreign_history = await site["client"].get(
        f"/api/v1/hr/site-attendance/{site['entry']['id']}/history",
        headers=site["headers"]["foreign"],
    )
    assert foreign_history.status_code == 404
    assert await _state(site) == before


async def _closed_fixture(site):
    """Zero-value frozen negative-test records, without a policy or financial events."""
    async with AsyncSessionLocal.begin() as session:
        period = HrPayrollPeriod(
            id=uuid4(),
            period_code=f"SO03-{uuid4().hex[:8]}",
            period_start=site["day"],
            period_end=site["day"],
            pay_date=site["day"],
            status="locked",
        )
        session.add(period)
        await session.flush()
        run = HrPayrollRun(id=uuid4(), payroll_period_id=period.id, status="approved")
        session.add(run)
        await session.flush()
        line = HrPayrollLine(
            id=uuid4(),
            payroll_run_id=run.id,
            employee_id=site["employee"].id,
            gross_encrypted=encrypt_hr_value("0.00"),
            deductions_encrypted=encrypt_hr_value("0.00"),
            net_encrypted=encrypt_hr_value("0.00"),
        )
        session.add(line)
        await session.flush()
        run.snapshot_encrypted = encrypt_hr_value(
            json.dumps(
                {
                    "run_id": str(run.id),
                    "period_id": str(period.id),
                    "policy_id": str(None),
                    "currency": "XXX",
                    "line_hash": _line_hash([line]),
                    "terms": {str(line.employee_id): None},
                }
            )
        )
        assert run.snapshot_digest is not None
        session.add(
            HrPayrollClosure(
                run_id=run.id,
                closed_by_id=site["accounts"]["hr"][0].id,
                snapshot_digest=run.snapshot_digest,
                csv_sha256="0" * 64,
                settlement_digest="0" * 64,
            )
        )
    return run, line


@pytest.mark.parametrize("stale", ("snapshot", "baseline", "decision_digest", "decision_baseline"))
async def test_so03_existing_correction_rejects_stale_evidence_without_execution(
    site,
    stale,
    monkeypatch,
):
    run, line = await _closed_fixture(site)
    # Existing test convention: permissions live only in this synthetic Pytest process.
    # No persisted grants, source approval, calculations, correction approval or posting.
    for permission in (
        PERMISSION_HR_PAYROLL_PREPARE,
        PERMISSION_HR_PAYROLL_APPROVE,
        PERMISSION_HR_PAYROLL_SENSITIVE,
    ):
        assert roles_with_permission(permission) == set()
    monkeypatch.setitem(
        ROLE_PERMISSIONS,
        "hr_manager",
        ROLE_PERMISSIONS["hr_manager"]
        | {
            PERMISSION_HR_PAYROLL_PREPARE,
            PERMISSION_HR_PAYROLL_APPROVE,
            PERMISSION_HR_PAYROLL_SENSITIVE,
        },
    )
    path = f"/api/v1/hr/payroll/runs/{run.id}/lines/{line.id}/corrections"
    proposal = {
        "correction_id": str(uuid4()),
        "expected_snapshot_digest": run.snapshot_digest,
        "expected_previous_id": str(uuid4()) if stale == "baseline" else None,
        "gross": "0.00",
        "deductions": "0.00",
        "evidence_reference": "SO03-SYNTHETIC-ONLY",
    }
    if stale == "snapshot":
        proposal["expected_snapshot_digest"] = "0" * 64
    if stale.startswith("decision_"):
        detail = encrypt_hr_value(
            json.dumps(
                {
                    "currency": "XXX",
                    "baseline": {"gross": "0", "deductions": "0", "net": "0"},
                    "proposed": {"gross": "0", "deductions": "0", "net": "0"},
                    "evidence_reference": "SO03-SYNTHETIC-ONLY",
                }
            )
        )
        assert detail is not None
        correction_id = UUID(proposal["correction_id"])
        async with AsyncSessionLocal.begin() as session:
            previous = HrPayrollCorrection(
                id=uuid4(),
                line_id=line.id,
                snapshot_digest=run.snapshot_digest,
                detail_encrypted=detail,
                submitted_by_id=site["accounts"]["subject"][0].id,
                decided_by_id=site["accounts"]["hr"][0].id,
                decided_at=utc_now(),
                status="approved",
            )
            if stale == "decision_baseline":
                session.add(previous)
                await session.flush()
            session.add(
                HrPayrollCorrection(
                    id=correction_id,
                    line_id=line.id,
                    snapshot_digest=run.snapshot_digest,
                    detail_encrypted=detail,
                    submitted_by_id=site["accounts"]["subject"][0].id,
                )
            )
        before = await _state(site)
        decision = {
            "decision": "approved",
            "expected_digest": (
                "0" * 64
                if stale == "decision_digest"
                else hashlib.sha256(detail.encode()).hexdigest()
            ),
        }
        self_review = await site["client"].post(
            f"{path}/{correction_id}/decision",
            headers=site["headers"]["subject"],
            json=decision,
        )
        assert self_review.status_code == 403
        response = await site["client"].post(
            f"{path}/{correction_id}/decision",
            headers=site["headers"]["hr"],
            json=decision,
        )
    else:
        before = await _state(site)
        response = await site["client"].post(path, headers=site["headers"]["hr"], json=proposal)
    assert response.status_code == 409, response.text
    assert (
        "baseline" in response.json()["detail"]
        if "baseline" in stale
        else (
            "snapshot" in response.json()["detail"]
            or "exact correction" in response.json()["detail"]
        )
    )
    assert await _state(site) == before


async def test_so03_payroll_correction_is_denied_without_business_grants(site):
    run, line = await _closed_fixture(site)
    before = await _state(site)
    path = f"/api/v1/hr/payroll/runs/{run.id}/lines/{line.id}/corrections"
    for actor in ("recorder", "engineer", "hr", "subject"):
        response = await site["client"].post(
            path,
            headers=site["headers"][actor],
            json={
                "correction_id": str(uuid4()),
                "expected_snapshot_digest": run.snapshot_digest,
                "expected_previous_id": None,
                "gross": "0.00",
                "deductions": "0.00",
                "evidence_reference": "SO03-SYNTHETIC-ONLY",
            },
        )
        assert response.status_code == 403, response.text
        assert (await site["client"].get(path, headers=site["headers"][actor])).status_code == 403
    assert await _state(site) == before


async def test_so03_closed_run_receipt_keeps_period_locked_and_snapshot_unchanged(site, capsys):
    await _advance(site)
    run, _ = await _closed_fixture(site)
    before = await _state(site)
    response = await site["client"].post(
        f"/api/v1/hr/site-attendance/{site['entry']['id']}/correction",
        headers=site["headers"]["recorder"],
        json={
            **site["body"],
            "expected_revision": site["entry"]["record_revision"],
            "correction_reason": "Retain the synthetic closed run and original evidence.",
        },
    )
    assert response.status_code == 409, response.text
    assert "locked timesheet period" in response.json()["detail"]
    await report(categories=["locked_site_attendance"])
    findings = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    linked = [row for row in findings if row["id"] == site["entry"]["id"]]
    assert {row["blocker"] for row in linked} == {"locked_payroll_period", "closed_payroll_run"}
    closed = next(row for row in linked if row["blocker"] == "closed_payroll_run")
    assert closed["blocked_record_id"] == str(run.id)
    assert closed["payroll_period_id"] == str(run.payroll_period_id)
    assert await _state(site) == before


async def test_so03_report_omits_unlocked_and_unrelated_inputs(site, capsys):
    async with AsyncSessionLocal.begin() as session:
        other = HrEmployee(
            employee_code=f"SO03-{uuid4().hex[:8]}",
            first_name="Synthetic",
            last_name="Unrelated",
            full_name="Synthetic Unrelated",
            employment_status="active",
        )
        session.add(other)
        await session.flush()
        session.add_all(
            [
                HrTimesheet(
                    employee_id=other.id,
                    period_start=site["day"],
                    period_end=site["day"],
                    status="locked",
                ),
                HrTimesheet(
                    employee_id=site["employee"].id,
                    period_start=site["day"] + timedelta(days=1),
                    period_end=site["day"] + timedelta(days=1),
                    status="locked",
                ),
            ]
        )
    before = await _state(site)
    await report(categories=["locked_site_attendance"])
    findings = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert all(row["id"] != site["entry"]["id"] for row in findings)
    assert await _state(site) == before


async def test_so03_report_rejects_unknown_category_before_database_access():
    with pytest.raises(ValueError, match="Unknown diagnostic category"):
        await report(categories=["not_a_category"])
