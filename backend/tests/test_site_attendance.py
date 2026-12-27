import asyncio
import re
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select

from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrAttendanceEntry,
    HrEmployee,
    HrEmploymentPeriod,
    HrHoliday,
    HrOffboardingCase,
    HrOvertimeRequest,
    HrPayrollPeriod,
    HrRosterAllocation,
    HrShiftAssignment,
    HrTimesheet,
    HrWorkCalendar,
)
from app.models.notification import Notification
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.user import User
from app.services.hr_payroll_time import reconcile_payroll_time_inputs
from app.utils.security import utc_now
from app.utils.time import business_today
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_inventory import (
    create_project,
    create_test_client,
    create_user,
    login_for_token,
    skip_if_database_unavailable,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


@pytest.mark.parametrize("reviewer_role", ["mep_project_manager", "group_project_manager"])
async def test_site_attendance_requires_independent_engineer_and_hr_checks(
    reviewer_role: str,
) -> None:
    await skip_if_database_unavailable()
    supervisor, supervisor_password = await create_user("site_supervisor")
    engineer, engineer_password = await create_user(reviewer_role)
    other_engineer, other_password = await create_user(reviewer_role)
    manager, _ = await create_user(
        "group_project_manager" if reviewer_role == "mep_project_manager" else "operations_director"
    )
    hr_manager, hr_password = await create_user("hr_manager")
    project = await create_project(manager, engineer)
    day = business_today()
    period = HrPayrollPeriod(
        id=uuid4(), period_code=f"site-{uuid4().hex[:8]}",
        period_start=day, period_end=day, pay_date=day
    )

    async with AsyncSessionLocal() as session:
        calendar = HrWorkCalendar(
            code=f"SITE-{uuid4().hex[:6]}",
            name="Site hours",
            project_id=project.id,
            timezone="Asia/Qatar",
            status="published",
            published_at=utc_now(),
            effective_from=day - timedelta(days=1),
            effective_to=day + timedelta(days=1),
            work_days_json=[("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")[day.weekday()]],
            standard_start_time=time(8, 30),
        )
        member = ProjectMember(project_id=project.id, user_id=supervisor.id)
        employee = HrEmployee(
            employee_code=f"WORK-{uuid4().hex[:8]}",
            first_name="Test",
            last_name="Worker",
            full_name="Test Worker",
            employment_status="active",
            join_date=day - timedelta(days=2),
        )
        session.add_all([calendar, member, employee])
        await session.flush()
        session.add(
            HrShiftAssignment(
                employee_id=employee.id,
                calendar_id=calendar.id,
                project_id=project.id,
                shift_name="Site",
                effective_from=day,
                effective_to=day,
                start_time=time(7),
                end_time=time(16),
            )
        )
        await session.commit()

    payload = {
        "employee_id": str(employee.id),
        "project_id": str(project.id),
        "work_date": day.isoformat(),
        "attendance_status": "present",
        "check_in_at": f"{day.isoformat()}T07:12:00+03:00",
        "check_out_at": f"{day.isoformat()}T16:00:00+03:00",
        "worked_hours": "8.00",
        "overtime_hours": "1.00",
    }

    async with create_test_client() as client:

        async def headers_for(user, password):
            return {"Authorization": f"Bearer {await login_for_token(client, user, password)}"}

        writer = await headers_for(supervisor, supervisor_password)
        reviewer = await headers_for(engineer, engineer_password)
        outsider = await headers_for(other_engineer, other_password)
        hr = await headers_for(hr_manager, hr_password)

        forbidden_directory = await client.get("/api/v1/hr/employees", headers=writer)
        assert forbidden_directory.status_code == 403
        workers = await client.get(
            "/api/v1/hr/site-attendance/workers",
            params={"project_id": str(project.id), "work_date": day.isoformat()},
            headers=writer,
        )
        assert workers.status_code == 200, workers.text
        assert workers.json()["items"] == [
            {
                "id": str(employee.id),
                "employee_code": employee.employee_code,
                "full_name": employee.full_name,
                "rest_day": False,
                "category": None, "scheduled_hours": "8.00",
            }
        ]

        # A direct HR record without a project ID must still honor the site assignment.
        manual = await client.post(
            "/api/v1/hr/attendance",
            json={
                key: value
                for key, value in payload.items()
                if key not in {"project_id", "overtime_hours", "check_in_at", "check_out_at"}
            },
            headers=hr,
        )
        assert manual.status_code == 409, manual.text
        assert manual.json()["error_code"] == "SITE_ATTENDANCE_WORKFLOW_REQUIRED"

        async with AsyncSessionLocal() as session:
            missing, csv_content = await reconcile_payroll_time_inputs(
                session, period, {employee.id}
            )
            finding = next(
                issue for issue in missing.issues if issue.code == "missing_site_attendance"
            )
            assert (finding.project_id, finding.work_date) == (project.id, day)
            assert csv_content is None

        site_path = "/api/v1/hr/site-attendance"
        counts_path = f"{site_path}/completeness"
        counts_params = {"project_id": str(project.id), "work_date": day.isoformat()}
        counts = await client.get(counts_path, params=counts_params, headers=writer)
        assert counts.status_code == 200, counts.text
        assert counts.json()["missing_workers"] == 1
        assert counts.json()["items"][0]["id"] == str(employee.id)
        outside = await client.get(counts_path, params=counts_params, headers=outsider)
        assert outside.status_code in (403, 404)
        empty = await client.get(
            counts_path,
            params={**counts_params, "work_date": (day - timedelta(days=1)).isoformat()},
            headers=hr,
        )
        assert empty.json()["empty_roster"] is True
        assert empty.json()["is_complete"] is False
        # The roster depends on assignments, so HR and the site supervisor get the same counts.
        hr_counts = await client.get(counts_path, params=counts_params, headers=hr)
        assert hr_counts.json() == counts.json()
        outstanding = {**counts_params, "missing_only": "true", "search": employee.employee_code}
        sheet_rows = await client.get(f"{site_path}/workers", params=outstanding, headers=writer)
        assert sheet_rows.json() == workers.json()
        denied = await client.get(f"{site_path}/workers", params=outstanding, headers=outsider)
        assert denied.status_code in (403, 404)
        created = await client.post(site_path, json=payload, headers=writer)
        assert created.status_code == 201, created.text
        entry = created.json()
        sheet_rows = await client.get(f"{site_path}/workers", params=outstanding, headers=writer)
        assert sheet_rows.json() == {"items": [], "total": 0}
        unchanged = await client.get(f"{site_path}/workers", params=counts_params, headers=writer)
        assert unchanged.json() == workers.json()
        from tests.test_blocking_io_offload import pdf_text

        pdf_path = f"{site_path}/report.pdf"
        allowed_pdf = await client.get(pdf_path, params=counts_params, headers=reviewer)
        assert allowed_pdf.status_code == 200, allowed_pdf.text
        operators = pdf_text(allowed_pdf.content)
        for heading in ("Attendance", "Overtime", "Revision"):
            assert f"({heading}) Tj" in operators
        printed = "".join(re.findall(r"\(([^()]*)\) Tj", operators))
        assert employee.employee_code in printed
        assert "pending_engineer" in printed
        assert (await client.get(pdf_path, params=counts_params, headers=outsider)).status_code in (
            403, 404,
        )
        entry_id = entry["id"]
        assert entry["stage"] == "pending_engineer"
        assert entry["submission"]["requirements"]["arrival_variance_seconds"] == 720
        assert entry["submission"]["requirements"]["scheduled_start_at"].startswith(
            f"{day.isoformat()}T04:00:00"
        )
        assessment = entry["submission"]["requirements"]["arrival_assessment"]
        assert assessment["source"] == "shift"
        assert assessment["timezone"] == "Asia/Qatar"
        assert assessment["status"] == "after_scheduled_start"
        assert assessment["minutes_after_start"] == 12
        from app.schemas.hr import SiteAttendanceCreateRequest
        from app.services.hr_site_attendance_service import HrSiteAttendanceService

        async with AsyncSessionLocal() as session:
            worker_row = await session.get(HrEmployee, employee.id)
            assert worker_row is not None
            service = HrSiteAttendanceService(session)
            for check_in, expected_status, expected_minutes in (
                (f"{day.isoformat()}T06:59:59+03:00", "on_time", None),
                (f"{day.isoformat()}T07:00:00+03:00", "on_time", None),
                (f"{day.isoformat()}T07:00:01+03:00", "after_scheduled_start", 1),
                (f"{day.isoformat()}T08:00:00+04:00", "on_time", None),
                (None, "unresolved", None),
            ):
                arrival_payload = SiteAttendanceCreateRequest.model_validate(
                    {
                        **payload,
                        "check_in_at": check_in,
                        "check_out_at": payload["check_out_at"] if check_in else None,
                    }
                )
                _, _, saved_assessment = await service._arrival_schedule_snapshot(
                    arrival_payload, worker_row
                )
                assert saved_assessment.status == expected_status
                assert saved_assessment.minutes_after_start == expected_minutes

            roster = HrRosterAllocation(
                id=uuid4(),
                employee_id=employee.id,
                project_id=project.id,
                calendar_id=calendar.id,
                shift_id=None,
                employee_name=employee.full_name,
                project_name=project.name,
                work_date=day,
                timezone="Asia/Qatar",
                starts_at=datetime.combine(day, time(6, 45), tzinfo=timezone(timedelta(hours=3))),
                ends_at=datetime.combine(day, time(15), tzinfo=timezone(timedelta(hours=3))),
                planned_hours=Decimal("8.00"),
                created_by_id=supervisor.id,
            )
            session.add(roster)
            await session.flush()
            _, _, roster_assessment = await service._arrival_schedule_snapshot(
                SiteAttendanceCreateRequest.model_validate(
                    {**payload, "check_in_at": f"{day.isoformat()}T07:12:00+03:00"}
                ),
                worker_row,
            )
            assert roster_assessment.source == "roster"
            assert roster_assessment.source_reference_id == roster.id
            assert roster_assessment.minutes_after_start == 27
            await session.delete(roster)

            calendar_worker = HrEmployee(
                employee_code=f"CAL-{uuid4().hex[:8]}",
                first_name="Calendar",
                last_name="Worker",
                full_name="Calendar Worker",
                employment_status="active",
                join_date=day - timedelta(days=2),
                work_calendar_id=calendar.id,
            )
            overnight_worker = HrEmployee(
                employee_code=f"NIGHT-{uuid4().hex[:8]}",
                first_name="Night",
                last_name="Worker",
                full_name="Night Worker",
                employment_status="active",
                join_date=day - timedelta(days=2),
                work_calendar_id=calendar.id,
            )
            session.add_all([calendar_worker, overnight_worker])
            await session.flush()
            calendar_payload = SiteAttendanceCreateRequest.model_validate(
                {
                    **payload,
                    "employee_id": str(calendar_worker.id),
                    "check_in_at": f"{day.isoformat()}T08:30:00+03:00",
                }
            )
            _, _, calendar_assessment = await service._arrival_schedule_snapshot(
                calendar_payload, calendar_worker
            )
            assert calendar_assessment.source == "calendar"
            assert calendar_assessment.status == "on_time"
            assert calendar_assessment.minutes_after_start is None

            session.add(
                HrHoliday(calendar_id=calendar.id, holiday_date=day, name="Synthetic holiday")
            )
            await session.flush()
            _, _, holiday_assessment = await service._arrival_schedule_snapshot(
                calendar_payload, calendar_worker
            )
            assert holiday_assessment.status == "not_applicable"

            absent_payload = SiteAttendanceCreateRequest.model_validate(
                {
                    **payload,
                    "attendance_status": "absent",
                    "check_in_at": None,
                    "check_out_at": None,
                    "worked_hours": Decimal("0"),
                    "overtime_hours": Decimal("0"),
                }
            )
            _, _, absent_assessment = await service._arrival_schedule_snapshot(
                absent_payload, worker_row
            )
            assert absent_assessment.status == "not_applicable"

            no_calendar_worker = HrEmployee(
                employee_code=f"NOCAL-{uuid4().hex[:8]}",
                first_name="No",
                last_name="Calendar",
                full_name="No Calendar",
                employment_status="active",
                join_date=day - timedelta(days=2),
            )
            session.add(no_calendar_worker)
            await session.flush()
            # A company default published by an earlier test can cover day + 10.
            # Exercise a genuine gap after any applicable schedule instead.
            no_calendar_date = day + timedelta(days=10)
            windows = await session.execute(
                select(HrWorkCalendar.effective_from, HrWorkCalendar.effective_to)
                .where(
                    HrWorkCalendar.status == "published",
                    HrWorkCalendar.deleted_at.is_(None),
                    HrWorkCalendar.is_default,
                    HrWorkCalendar.project_id.is_(None),
                )
                .order_by(HrWorkCalendar.effective_from)
            )
            for start, end in windows:
                if start and end and start <= no_calendar_date <= end:
                    no_calendar_date = end + timedelta(days=1)
            no_calendar_payload = SiteAttendanceCreateRequest.model_validate(
                {
                    **payload,
                    "employee_id": str(no_calendar_worker.id),
                    "work_date": no_calendar_date.isoformat(),
                    "check_in_at": f"{no_calendar_date.isoformat()}T08:30:00+03:00",
                }
            )
            _, _, no_calendar_assessment = await service._arrival_schedule_snapshot(
                no_calendar_payload, no_calendar_worker
            )
            assert no_calendar_assessment.status == "unresolved"

            overnight_date = day + timedelta(days=1)
            session.add(
                HrShiftAssignment(
                    employee_id=overnight_worker.id,
                    calendar_id=calendar.id,
                    project_id=project.id,
                    shift_name="Overnight site shift",
                    effective_from=overnight_date,
                    effective_to=overnight_date,
                    start_time=time(22),
                    end_time=time(6),
                )
            )
            await session.flush()
            overnight_payload = SiteAttendanceCreateRequest.model_validate(
                {
                    **payload,
                    "employee_id": str(overnight_worker.id),
                    "work_date": overnight_date.isoformat(),
                    "check_in_at": f"{overnight_date.isoformat()}T22:00:01+03:00",
                    "check_out_at": (
                        f"{(overnight_date + timedelta(days=1)).isoformat()}T06:00:00+03:00"
                    ),
                }
            )
            _, _, overnight_assessment = await service._arrival_schedule_snapshot(
                overnight_payload, overnight_worker
            )
            assert overnight_assessment.source == "shift"
            assert overnight_assessment.status == "after_scheduled_start"
            assert overnight_assessment.minutes_after_start == 1
        action = f"{site_path}/{entry_id}/decision"
        proposed = {"expected_revision": entry["record_revision"], "decision": "approved"}
        early = await client.post(action, json={**proposed, "stage": "hr"}, headers=hr)
        assert early.status_code == 409
        foreign = await client.post(
            action, json={**proposed, "stage": "engineer"}, headers=outsider
        )
        assert foreign.status_code == 404
        self_review = await client.post(
            action, json={**proposed, "stage": "engineer"}, headers=writer
        )
        assert self_review.status_code == 403

        reviewed = await client.post(
            action, json={**proposed, "stage": "engineer"}, headers=reviewer
        )
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["stage"] == "pending_hr"
        dashboard = "/api/v1/dashboard/summary"
        pending_summary = await client.get(dashboard, headers=reviewer)
        assert pending_summary.status_code == 200, pending_summary.text
        assert pending_summary.json()["site_operations"]["confirmed_present_today"] == 0
        async with AsyncSessionLocal() as session:
            result, csv_content = await reconcile_payroll_time_inputs(
                session, period, {employee.id}
            )
            assert any(
                issue.code == "pending_attendance" and issue.record_id == UUID(entry_id)
                for issue in result.issues
            )
            assert csv_content is None

        wrong_route = await client.post(
            f"/api/v1/hr/attendance/{entry_id}/decision",
            json={"decision": "approved", "expected_revision": reviewed.json()["record_revision"]},
            headers=hr,
        )
        assert wrong_route.status_code == 409, wrong_route.text
        assert wrong_route.json()["error_code"] == "SITE_ATTENDANCE_WORKFLOW_REQUIRED"

        returned = await client.post(
            action,
            json={
                "expected_revision": reviewed.json()["record_revision"],
                "stage": "hr",
                "decision": "returned",
                "comments": "Reconcile the recorded time.",
            },
            headers=hr,
        )
        assert returned.status_code == 200, returned.text
        missing_reason = await client.post(
            f"{site_path}/{entry_id}/correction",
            json={
                **payload,
                "expected_revision": returned.json()["record_revision"],
                "notes": "Time checked.",
            },
            headers=writer,
        )
        assert missing_reason.status_code == 422, missing_reason.text
        corrected = await client.post(
            f"{site_path}/{entry_id}/correction",
            json={
                **payload,
                "expected_revision": returned.json()["record_revision"],
                "notes": "Time checked.",
                "correction_reason": "Corrected after checking the site register.",
            },
            headers=writer,
        )
        assert corrected.status_code == 200, corrected.text
        assert corrected.json()["submission"]["submission_revision"] == 2
        assert corrected.json()["stage"] == "pending_engineer"
        assert corrected.json()["submission"]["requirements"]["correction_reason"] == (
            "Corrected after checking the site register."
        )

        reviewed_again = await client.post(
            action,
            json={
                "stage": "engineer",
                "decision": "approved",
                "expected_revision": corrected.json()["record_revision"],
            },
            headers=reviewer,
        )
        assert reviewed_again.status_code == 200, reviewed_again.text
        checks = await asyncio.gather(
            *[
                client.post(
                    action,
                    json={
                        "stage": "hr",
                        "decision": "approved",
                        "expected_revision": reviewed_again.json()["record_revision"],
                    },
                    headers=hr,
                )
                for _ in range(2)
            ]
        )
        assert sorted(check.status_code for check in checks) == [200, 409]
        approved = next(check.json() for check in checks if check.status_code == 200)
        assert approved["stage"] == "approved"
        complete = await client.get(counts_path, params=counts_params, headers=hr)
        assert complete.json()["is_complete"] is True
        assert complete.json()["confirmed_workers"] == 1
        scoped_report = await client.get(
            f"{site_path}/summary", headers=reviewer,
            params=dict(project_id=str(project.id), start=day.isoformat(), end=day.isoformat()),
        )
        assert scoped_report.status_code == 200
        summary = scoped_report.json()
        assert summary["submitted"] == summary["present"] == summary["confirmed"] == 1
        assert summary["items"][0]["stage"] == "confirmed"
        assert "passport" not in scoped_report.text and "salary" not in scoped_report.text
        confirmed_summary = await client.get(dashboard, headers=reviewer)
        foreign_summary = await client.get(dashboard, headers=outsider)
        hr_summary = await client.get(dashboard, headers=hr)
        assert confirmed_summary.json()["site_operations"]["confirmed_present_today"] == 1
        assert foreign_summary.json()["site_operations"]["confirmed_present_today"] == 0
        assert hr_summary.json()["site_operations"] is None

        sheet_id = uuid4()
        async with AsyncSessionLocal() as session:
            session.add(
                HrTimesheet(
                    id=sheet_id,
                    employee_id=employee.id,
                    project_id=project.id,
                    period_start=day,
                    period_end=day,
                    status="locked",
                    regular_hours=Decimal("8"),
                    approved_at=utc_now(),
                )
            )
            await session.commit()
            result, csv_content = await reconcile_payroll_time_inputs(
                session, period, {employee.id}
            )
            finding = next(
                issue for issue in result.issues if issue.code == "site_overtime_mismatch"
            )
            assert (finding.project_id, finding.work_date) == (project.id, day)
            assert csv_content is None
            sheet = await session.get(HrTimesheet, sheet_id)
            assert sheet is not None
            sheet.overtime_hours = Decimal("1")
            session.add(
                HrOvertimeRequest(
                    employee_id=employee.id,
                    project_id=project.id,
                    work_date=day,
                    requested_hours=Decimal("1"),
                    approved_hours=Decimal("1"),
                    reason="Approved site overtime",
                    status="approved",
                    decided_at=utc_now(),
                )
            )
            await session.commit()
            result, csv_content = await reconcile_payroll_time_inputs(
                session, period, {employee.id}
            )
            assert result.issues == []
            assert csv_content

        locked = await client.post(
            f"{site_path}/{entry_id}/correction",
            json={
                **payload,
                "expected_revision": approved["record_revision"],
                "correction_reason": "Correct an entry in a closed timesheet period.",
            },
            headers=writer,
        )
        assert locked.status_code == 409
        assert "locked timesheet period" in locked.json()["detail"]
        history = await client.get(f"{site_path}/{entry_id}/history", headers=writer)
        assert [row["hr_decision"] for row in history.json()] == ["approved", "returned"]
        summary = await client.get(
            site_path,
            params={"project_id": str(project.id), "work_date": day.isoformat()},
            headers=writer,
        )
        assert summary.json()["confirmed_present"] == 1


async def test_historical_payroll_obligations_match_project_and_work_date() -> None:
    await skip_if_database_unavailable()
    from app.models.hr import HrAttendanceEntry
    from app.models.project import Project

    manager, _ = await create_user("group_project_manager")
    engineer, _ = await create_user("mep_project_manager")
    required = await create_project(manager, engineer)
    other = await create_project(manager, engineer)
    day = business_today() - timedelta(days=10)
    second_day = day + timedelta(days=1)
    period = HrPayrollPeriod(
        id=uuid4(),
        period_code="historical-site-test",
        period_start=day,
        period_end=second_day,
        pay_date=second_day,
    )
    async with AsyncSessionLocal.begin() as session:
        project = await session.get(Project, required.id)
        assert project is not None
        project.status = "completed"
        employee = HrEmployee(
            employee_code=f"HIST-{uuid4().hex[:8]}",
            first_name="Former",
            last_name="Worker",
            full_name="Former Worker",
            employment_status="terminated",
            join_date=day - timedelta(days=10),
            termination_date=second_day,
        )
        calendar = HrWorkCalendar(
            code=f"HIST-{uuid4().hex[:6]}",
            name="Historical site",
            project_id=required.id,
            timezone="Asia/Qatar",
            status="published",
            published_at=utc_now(),
            effective_from=day,
            effective_to=second_day,
        )
        session.add_all([employee, calendar])
        await session.flush()
        session.add_all(
            [
                HrShiftAssignment(
                    employee_id=employee.id,
                    calendar_id=calendar.id,
                    project_id=required.id,
                    shift_name="Site",
                    effective_from=day,
                    effective_to=second_day,
                    start_time=time(7),
                    end_time=time(16),
                ),
                HrAttendanceEntry(
                    employee_id=employee.id,
                    project_id=other.id,
                    work_date=day,
                    attendance_status="present",
                    status="approved",
                    source="site",
                ),
            ]
        )
        await session.flush()
        result, _ = await reconcile_payroll_time_inputs(session, period, {employee.id})
        missing = {
            (issue.employee_id, issue.project_id, issue.work_date)
            for issue in result.issues
            if issue.code == "missing_site_attendance"
        }
        assert missing == {(employee.id, required.id, date) for date in (day, second_day)}
        employee.join_date = None
        await session.flush()
        result, _ = await reconcile_payroll_time_inputs(session, period, {employee.id})
        unresolved = [
            issue
            for issue in result.issues
            if issue.code == "site_employment_eligibility_unresolved"
        ]
        assert {issue.work_date for issue in unresolved} == {day, second_day}


async def test_payroll_time_preview_blocks_duplicate_and_cross_project_roster_obligations() -> None:
    await skip_if_database_unavailable()

    manager, _ = await create_user("group_project_manager")
    engineer, _ = await create_user("mep_project_manager")
    first = await create_project(manager, engineer)
    second = await create_project(manager, engineer)
    day = business_today() - timedelta(days=12)
    period = HrPayrollPeriod(
        id=uuid4(),
        period_code=f"roster-conflict-{uuid4().hex[:8]}",
        period_start=day,
        period_end=day,
        pay_date=day,
    )
    async with AsyncSessionLocal() as session:
        calendar = HrWorkCalendar(
            code=f"CONFLICT-{uuid4().hex[:8]}",
            name="Synthetic conflict calendar",
            timezone="Asia/Qatar",
            status="published",
            published_at=utc_now(),
            effective_from=day,
            effective_to=day,
            work_days_json=[("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")[day.weekday()]],
        )
        employee = HrEmployee(
            employee_code=f"ROSTER-{uuid4().hex[:8]}",
            first_name="Synthetic",
            last_name="Roster",
            full_name="Synthetic Roster Conflict",
            employment_status="active",
            join_date=day - timedelta(days=30),
        )
        session.add_all([calendar, employee])
        await session.flush()
        session.add_all(
            [
                HrRosterAllocation(
                    id=uuid4(),
                    employee_id=employee.id,
                    project_id=first.id,
                    calendar_id=calendar.id,
                    employee_name=employee.full_name,
                    project_name="First project",
                    work_date=day,
                    timezone="Asia/Qatar",
                    starts_at=datetime.combine(day, time(7), tzinfo=UTC),
                    ends_at=datetime.combine(day, time(15), tzinfo=UTC),
                    planned_hours=Decimal("8.00"),
                ),
                HrRosterAllocation(
                    id=uuid4(),
                    employee_id=employee.id,
                    project_id=first.id,
                    calendar_id=calendar.id,
                    employee_name=employee.full_name,
                    project_name="First project",
                    work_date=day,
                    timezone="Asia/Qatar",
                    starts_at=datetime.combine(day, time(7), tzinfo=UTC),
                    ends_at=datetime.combine(day, time(15), tzinfo=UTC),
                    planned_hours=Decimal("8.00"),
                ),
                HrRosterAllocation(
                    id=uuid4(),
                    employee_id=employee.id,
                    project_id=second.id,
                    calendar_id=calendar.id,
                    employee_name=employee.full_name,
                    project_name="Second project",
                    work_date=day,
                    timezone="Asia/Qatar",
                    starts_at=datetime.combine(day, time(7), tzinfo=UTC),
                    ends_at=datetime.combine(day, time(15), tzinfo=UTC),
                    planned_hours=Decimal("8.00"),
                ),
                HrTimesheet(
                    employee_id=employee.id,
                    project_id=first.id,
                    period_start=day,
                    period_end=day,
                    status="locked",
                    regular_hours=Decimal("8.00"),
                    approved_at=utc_now(),
                ),
            ]
        )
        await session.flush()
        result, csv_content = await reconcile_payroll_time_inputs(
            session, period, {employee.id}
        )
        conflicts = [issue for issue in result.issues if issue.code == "site_assignment_conflict"]
        assert {(issue.project_id, issue.candidate_count) for issue in conflicts} == {
            (first.id, 3),
            (second.id, 3),
        }
        assert not any(issue.code == "missing_site_attendance" for issue in result.issues)
        assert csv_content is None


@pytest.mark.parametrize(
    ("roster_rows", "shift_rows", "unknown_employment", "expected_projects", "candidate_count"),
    [
        pytest.param([(0, False), (1, False)], [], False, [0, 1], 2, id="roster-projects"),
        pytest.param([(0, False), (0, False)], [], False, [0], 2, id="roster-duplicates"),
        pytest.param(
            [(1, False), (0, False), (0, False)], [], False, [0, 1], 3,
            id="roster-duplicates-and-projects",
        ),
        pytest.param([], [(0, 0, None), (1, -1, 0)], False, [0, 1], 2, id="shift-projects"),
        pytest.param([], [(0, 0, None), (0, -1, 0)], False, [0], 2, id="shift-duplicates"),
        pytest.param(
            [(0, False)], [(0, 0, None), (1, -1, 0)], False, [0], None,
            id="roster-overrides-conflicting-shifts",
        ),
        pytest.param(
            [(0, True)], [(1, 0, None)], False, [1], None,
            id="cancelled-roster-falls-back-to-open-ended-shift",
        ),
        pytest.param(
            [(0, False), (0, True)], [(1, 0, None)], False, [0], None,
            id="cancelled-duplicate-is-ignored",
        ),
        pytest.param([], [(0, 0, 0)], False, [0], None, id="inclusive-shift-boundaries"),
        pytest.param(
            [], [(0, -2, -1), (1, 1, None), (None, 0, None)], False, [], None,
            id="expired-future-and-nonproject-shifts",
        ),
        pytest.param([], [], False, [], None, id="no-assignment"),
        pytest.param(
            [(0, False), (1, False)], [], True, [0, 1], 2,
            id="employment-evidence-reported-separately",
        ),
    ],
)
async def test_payroll_assignment_contract_through_preview_and_download(
    monkeypatch, roster_rows, shift_rows, unknown_employment, expected_projects, candidate_count,
) -> None:
    """SO-01 uses the same historical candidates as site attendance, before deduplication."""
    import hashlib

    from app.services.hr_site_attendance_service import HrSiteAttendanceService
    from app.utils.permissions import PERMISSION_HR_PAYROLL_PREPARE, ROLE_PERMISSIONS

    await skip_if_database_unavailable()
    monkeypatch.setitem(
        ROLE_PERMISSIONS, "administrative_executive",
        ROLE_PERMISSIONS["administrative_executive"] | {PERMISSION_HR_PAYROLL_PREPARE},
    )
    preparer, password = await create_user("administrative_executive")
    manager, _ = await create_user("group_project_manager")
    engineer, _ = await create_user("mep_project_manager")
    projects = [await create_project(manager, engineer), await create_project(manager, engineer)]
    day = business_today() - timedelta(days=12)
    async with AsyncSessionLocal.begin() as session:
        employee = HrEmployee(
            employee_code=f"SO01-{uuid4().hex[:8]}", first_name="Synthetic", last_name="SO01",
            full_name="Synthetic SO01", employment_status="terminated",
            join_date=None if unknown_employment else day - timedelta(days=30),
            termination_date=day,
        )
        calendar = HrWorkCalendar(
            code=f"SO01-{uuid4().hex[:8]}", name="Synthetic SO01 calendar",
            timezone="Asia/Qatar", status="published", published_at=utc_now(),
            effective_from=day - timedelta(days=30), effective_to=day,
        )
        period = HrPayrollPeriod(
            period_code=f"SO01-{uuid4().hex[:8]}", period_start=day, period_end=day, pay_date=day,
        )
        session.add_all([employee, calendar, period])
        await session.flush()
        session.add(HrTimesheet(
            employee_id=employee.id, period_start=day, period_end=day, status="locked",
            regular_hours=Decimal("8.00"), approved_at=utc_now(),
        ))
        for project_index, cancelled in roster_rows:
            session.add(HrRosterAllocation(
                id=uuid4(), employee_id=employee.id, project_id=projects[project_index].id,
                calendar_id=calendar.id, employee_name=employee.full_name,
                project_name="Synthetic SO01 project", work_date=day, timezone="Asia/Qatar",
                starts_at=datetime.combine(day, time(7), tzinfo=UTC),
                ends_at=datetime.combine(day, time(15), tzinfo=UTC),
                planned_hours=Decimal("8.00"), cancelled_at=utc_now() if cancelled else None,
                cancelled_by_id=preparer.id if cancelled else None,
                cancellation_reason="Synthetic reviewed cancellation" if cancelled else None,
            ))
        for project_index, starts, ends in shift_rows:
            session.add(HrShiftAssignment(
                employee_id=employee.id, calendar_id=calendar.id,
                project_id=None if project_index is None else projects[project_index].id,
                shift_name="Synthetic SO01", effective_from=day + timedelta(days=starts),
                effective_to=None if ends is None else day + timedelta(days=ends),
                start_time=time(7), end_time=time(15),
            ))
        await session.flush()
        # Guard the existing common contract without replacing either resolver.
        for index, project in enumerate(projects):
            assigned, conflict = HrSiteAttendanceService._project_assignment_state(project.id, day)
            state = (await session.execute(
                select(assigned, conflict).select_from(HrEmployee).where(
                    HrEmployee.id == employee.id
                )
            )).one()
            assert state == (
                index in expected_projects and candidate_count is None,
                index in expected_projects and candidate_count is not None,
            )

    async with create_test_client() as client:
        headers = {"Authorization": f"Bearer {await login_for_token(client, preparer, password)}"}
        inputs = f"/api/v1/hr/payroll/periods/{period.id}/time-inputs"
        roster = {"employee_ids": [str(employee.id)]}
        response = await client.post(f"{inputs}/preview", headers=headers, json=roster)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        data = response.json()
        project_ids = sorted(str(projects[index].id) for index in expected_projects)
        expected_code = "site_assignment_conflict" if candidate_count else "missing_site_attendance"
        issues = [issue for issue in data["issues"] if issue["code"] == expected_code]
        assert [issue["project_id"] for issue in issues] == project_ids
        assert all(issue["employee_id"] == str(employee.id) for issue in data["issues"])
        assert all(issue["work_date"] == day.isoformat() for issue in data["issues"])
        assert all(issue["candidate_count"] == candidate_count for issue in issues)
        expected_codes = {expected_code} if project_ids else set()
        if unknown_employment:
            expected_codes.add("site_employment_eligibility_unresolved")
            assert sorted(
                issue["project_id"] for issue in data["issues"]
                if issue["code"] == "site_employment_eligibility_unresolved"
            ) == project_ids
        assert {issue["code"] for issue in data["issues"]} == expected_codes
        if expected_codes:
            assert (data["csv_sha256"], data["regular_hours"], data["overtime_hours"]) == (
                None, None, None,
            )
            assert (await client.post(
                f"{inputs}.csv", headers=headers,
                json={**roster, "expected_csv_sha256": "0" * 64},
            )).status_code == 409
        else:
            assert (data["regular_hours"], data["overtime_hours"]) == ("8.00", "0.00")
            exported = await client.post(
                f"{inputs}.csv", headers=headers,
                json={**roster, "expected_csv_sha256": data["csv_sha256"]},
            )
            assert exported.status_code == 200
            assert hashlib.sha256(exported.content).hexdigest() == data["csv_sha256"]


async def test_assignment_conflict_rechecks_csv_and_payroll_source_binding(monkeypatch) -> None:
    from app.models.hr import (
        HrAttendanceEntry,
        HrCompensationTerm,
        HrEmploymentHistory,
        HrPayrollLine,
        HrPayrollPolicy,
        HrPayrollRun,
        HrSiteAttendanceSubmission,
    )
    from app.services.hr_crypto import encrypt_hr_value
    from app.utils.permissions import (
        PERMISSION_HR_PAYROLL_APPROVE,
        PERMISSION_HR_PAYROLL_PREPARE,
        PERMISSION_HR_PAYROLL_SENSITIVE,
        ROLE_PERMISSIONS,
    )

    await skip_if_database_unavailable()
    monkeypatch.setitem(
        ROLE_PERMISSIONS, "hr_manager", ROLE_PERMISSIONS["hr_manager"] | {
            PERMISSION_HR_PAYROLL_PREPARE, PERMISSION_HR_PAYROLL_APPROVE,
            PERMISSION_HR_PAYROLL_SENSITIVE,
        },
    )
    maker, password = await create_user("hr_manager")
    checker, checker_password = await create_user("hr_manager")
    supervisor, _ = await create_user("site_supervisor")
    engineer, _ = await create_user("mep_project_manager")
    project = await create_project(maker, engineer)
    # Approved payroll periods block overlapping runs across the entire company.
    # Keep this synthetic period separate from other modules' payroll fixtures.
    period_start, period_end = date(1999, 1, 1), date(1999, 1, 31)
    outside_period = period_end + timedelta(days=1)
    day = date(1999, 1, 4)
    async with AsyncSessionLocal.begin() as session:
        employee = HrEmployee(
            employee_code=f"SO01-BIND-{uuid4().hex[:8]}", first_name="Synthetic",
            last_name="SO01", full_name="Synthetic SO01", employment_status="active",
            join_date=period_start,
        )
        calendar = HrWorkCalendar(
            code=f"SO01-BIND-{uuid4().hex[:8]}", name="Synthetic SO01 binding",
            timezone="Asia/Qatar", status="published", published_at=utc_now(),
            effective_from=period_start, effective_to=period_end,
        )
        period = HrPayrollPeriod(
            period_code=f"SO01-BIND-{uuid4().hex[:8]}", period_start=period_start,
            period_end=period_end, pay_date=outside_period,
        )
        policy = HrPayrollPolicy(
            code=f"SO01-BIND-{uuid4().hex[:8]}", name="Synthetic SO01 fixture policy",
            rules_json={
                "calculation_basis": "base_salary_only", "pay_frequency": "monthly",
                "currency": "LKR", "rounding": "half_up", "employee_deduction_rate": "0",
            },
            is_approved=True, approved_by_id=maker.id, second_approved_by_id=checker.id,
            approved_at=utc_now(),
        )
        session.add_all([employee, calendar, period, policy])
        await session.flush()
        sheet = HrTimesheet(
            employee_id=employee.id, period_start=day, period_end=day, status="locked",
            regular_hours=Decimal("8.00"), approved_at=utc_now(),
        )
        entry = HrAttendanceEntry(
            employee_id=employee.id, project_id=project.id, work_date=day,
            attendance_status="present", status="approved", source="site",
            calendar_id=calendar.id, scheduled_workday=True, worked_hours=Decimal("8.00"),
            approved_by_id=checker.id, approved_at=utc_now(), site_submission_revision=2,
        )
        run = HrPayrollRun(
            payroll_period_id=period.id, policy_id=policy.id, prepared_by_id=maker.id,
        )
        session.add_all([sheet, entry, run, HrEmploymentHistory(
            employee_id=employee.id, change_type="created", effective_date=period.period_start,
            new_snapshot={"employment_status": "active", "employment_category": "permanent"},
            actor_user_id=maker.id,
        ), HrCompensationTerm(
            employee_id=employee.id, effective_from=period.period_start,
            base_salary_encrypted=encrypt_hr_value("100.00"), base_salary_masked="***",
            approved_by_id=checker.id, proposed_by_id=maker.id, approved_at=utc_now(),
        ), HrShiftAssignment(
            employee_id=employee.id, project_id=project.id, calendar_id=calendar.id,
            shift_name="Synthetic SO01", effective_from=day, effective_to=day,
            start_time=time(7), end_time=time(15),
        )])
        await session.flush()
        for revision in (1, 2):
            session.add(HrSiteAttendanceSubmission(
                entry_id=entry.id, submission_revision=revision, submitted_by=supervisor.id,
                engineer_id=engineer.id, engineer_decision="approved",
                engineer_decided_at=utc_now(),
                hr_id=checker.id, hr_decision="approved", hr_decided_at=utc_now(),
                requirements={"overtime_hours": "0.00"},
            ))

    async with create_test_client() as client:
        maker_headers = {
            "Authorization": f"Bearer {await login_for_token(client, maker, password)}",
        }
        checker_headers = {
            "Authorization": f"Bearer {await login_for_token(client, checker, checker_password)}",
        }
        root = f"/api/v1/hr/payroll/periods/{period.id}"
        roster = {"employee_ids": [str(employee.id)]}
        sources = {}
        for kind in ("time", "leave"):
            preview = await client.post(f"{root}/{kind}-inputs/preview", headers=maker_headers,
                                        json=roster)
            assert preview.status_code == 200, preview.text
            assert preview.json()["issues"] == []
            sources[f"{kind}_sha256"] = preview.json()["csv_sha256"]
        time_download = f"{root}/time-inputs.csv"
        download_payload = {**roster, "expected_csv_sha256": sources["time_sha256"]}
        assert (await client.post(time_download, headers=maker_headers,
                                  json=download_payload)).status_code == 200

        # An earlier approved submission cannot approve the current revision.
        async with AsyncSessionLocal.begin() as session:
            stored_entry = await session.get(HrAttendanceEntry, entry.id)
            assert stored_entry is not None
            stored_entry.site_submission_revision = 3
        pending = await client.post(
            f"{root}/time-inputs/preview", headers=maker_headers, json=roster,
        )
        assert {issue["code"] for issue in pending.json()["issues"]} == {"pending_attendance"}
        assert pending.json()["csv_sha256"] is None
        async with AsyncSessionLocal.begin() as session:
            stored_entry = await session.get(HrAttendanceEntry, entry.id)
            assert stored_entry is not None
            stored_entry.site_submission_revision = 2
            extra = HrShiftAssignment(
                employee_id=employee.id, project_id=project.id, calendar_id=calendar.id,
                shift_name="Synthetic SO01 duplicate", effective_from=day, effective_to=day,
                start_time=time(7), end_time=time(15),
            )
            session.add(extra)

        conflicting = await client.post(f"{root}/time-inputs/preview", headers=maker_headers,
                                        json=roster)
        assert conflicting.json()["issues"] == [{
            "employee_id": str(employee.id), "project_id": str(project.id),
            "work_date": day.isoformat(), "record_id": None, "candidate_count": 2,
            "code": "site_assignment_conflict",
        }]
        assert all(conflicting.json()[key] is None for key in (
            "csv_sha256", "regular_hours", "overtime_hours",
        ))
        assert (await client.post(time_download, headers=maker_headers,
                                  json=download_payload)).status_code == 409
        run_path = f"/api/v1/hr/payroll/runs/{run.id}"
        bound = {**roster, "source_evidence": sources}
        rejected = await client.post(f"{run_path}/calculate", headers=maker_headers, json=bound)
        assert rejected.status_code == 409, rejected.text
        assert "Refresh time and leave reconciliation" in rejected.json()["detail"]
        async with AsyncSessionLocal.begin() as session:
            stored_run = await session.get(HrPayrollRun, run.id)
            assert stored_run is not None
            assert stored_run.status == "draft" and stored_run.snapshot_encrypted is None
            assert await session.scalar(select(HrPayrollLine.id).where(
                HrPayrollLine.payroll_run_id == run.id,
            )) is None
            duplicate = await session.get(HrShiftAssignment, extra.id)
            assert duplicate is not None
            duplicate.effective_from = outside_period
            duplicate.effective_to = None

        calculated = await client.post(f"{run_path}/calculate", headers=maker_headers, json=bound)
        assert calculated.status_code == 200, calculated.text
        digest = calculated.json()["snapshot_digest"]
        async with AsyncSessionLocal.begin() as session:
            duplicate = await session.get(HrShiftAssignment, extra.id)
            assert duplicate is not None
            duplicate.effective_from = day
            duplicate.effective_to = day
        denied = await client.post(f"{run_path}/approve", headers=checker_headers,
                                   json={"expected_snapshot_digest": digest})
        assert denied.status_code == 409, denied.text
        assert denied.json()["error_code"] == "PAYROLL_SOURCES_CHANGED"
        retained = await client.get(f"{run_path}/snapshot", headers=checker_headers)
        assert retained.json()["status"] == "calculated"
        assert retained.json()["digest"] == digest

        # A revised locked timesheet also invalidates a formerly valid CSV digest.
        async with AsyncSessionLocal.begin() as session:
            duplicate = await session.get(HrShiftAssignment, extra.id)
            assert duplicate is not None
            duplicate.effective_from = outside_period
            duplicate.effective_to = None
            stored_sheet = await session.get(HrTimesheet, sheet.id)
            assert stored_sheet is not None
            stored_sheet.record_revision += 1
        assert (await client.post(time_download, headers=maker_headers,
                                  json=download_payload)).status_code == 409
        refreshed = await client.post(f"{root}/time-inputs/preview", headers=maker_headers,
                                      json=roster)
        assert refreshed.json()["issues"] == []
        assert refreshed.json()["csv_sha256"] != sources["time_sha256"]
        assert refreshed.json()["regular_hours"] == "8.00"


async def test_historical_site_attendance_uses_evidence_and_preserves_period_locks() -> None:
    await skip_if_database_unavailable()
    from app.models.project import Project

    supervisor, supervisor_password = await create_user("site_supervisor")
    engineer, engineer_password = await create_user("mep_project_manager")
    manager, _ = await create_user("group_project_manager")
    hr_manager, hr_password = await create_user("hr_manager")
    project = await create_project(manager, engineer)
    work_date = business_today() - timedelta(days=14)

    async with AsyncSessionLocal() as session:
        project_row = await session.get(Project, project.id)
        assert project_row is not None
        project_row.status = "completed"
        calendar = HrWorkCalendar(
            code=f"HIST-{uuid4().hex[:6]}",
            name="Historical site schedule",
            project_id=project.id,
            timezone="Asia/Qatar",
            status="published",
            published_at=utc_now(),
            effective_from=work_date - timedelta(days=20),
            effective_to=work_date,
        )
        employee = HrEmployee(
            employee_code=f"FORMER-{uuid4().hex[:8]}",
            first_name="Former",
            last_name="Worker",
            full_name="Former Worker",
            employment_status="terminated",
            join_date=work_date - timedelta(days=30),
            termination_date=work_date + timedelta(days=1),
        )
        session.add_all(
            [
                calendar,
                employee,
                ProjectMember(project_id=project.id, user_id=supervisor.id),
            ]
        )
        await session.flush()
        offboarding = HrOffboardingCase(
            id=uuid4(),
            employee_id=employee.id,
            separation_type="resignation",
            last_working_date=work_date + timedelta(days=1),
            status="completed",
            completed_at=utc_now(),
        )
        session.add(offboarding)
        await session.flush()
        session.add_all(
            [
                HrEmploymentPeriod(
                    employee_id=employee.id,
                    started_on=work_date - timedelta(days=30),
                    ended_on=work_date + timedelta(days=1),
                    separation_case_id=offboarding.id,
                ),
                HrShiftAssignment(
                    employee_id=employee.id,
                    calendar_id=calendar.id,
                    project_id=project.id,
                    shift_name="Historical site shift",
                    effective_from=work_date - timedelta(days=1),
                    effective_to=work_date,
                    start_time=time(7),
                    end_time=time(16),
                ),
            ]
        )
        await session.commit()

    body = {
        "employee_id": str(employee.id),
        "project_id": str(project.id),
        "work_date": work_date.isoformat(),
        "attendance_status": "present",
        "check_in_at": f"{work_date.isoformat()}T07:00:00+03:00",
        "check_out_at": f"{work_date.isoformat()}T16:00:00+03:00",
        "worked_hours": "8.00",
        "overtime_hours": "0.00",
    }

    async with create_test_client() as client:
        async def headers_for(user, password):
            return {"Authorization": f"Bearer {await login_for_token(client, user, password)}"}

        writer = await headers_for(supervisor, supervisor_password)
        engineer_headers = await headers_for(engineer, engineer_password)
        hr_headers = await headers_for(hr_manager, hr_password)
        workers = await client.get(
            "/api/v1/hr/site-attendance/workers",
            params={
                "project_id": str(project.id),
                "work_date": work_date.isoformat(),
                "historical": True,
            },
            headers=writer,
        )
        assert workers.status_code == 200, workers.text
        assert [row["id"] for row in workers.json()["items"]] == [str(employee.id)]
        project_options = await client.get(
            "/api/v1/hr/site-attendance/project-options",
            params={"historical": True, "search": project.name},
            headers=writer,
        )
        assert project_options.status_code == 200, project_options.text
        assert [row["id"] for row in project_options.json()] == [str(project.id)]
        active_options = await client.get(
            "/api/v1/hr/site-attendance/project-options",
            params={"search": project.name},
            headers=writer,
        )
        assert active_options.status_code == 200, active_options.text
        assert active_options.json() == []

        missing_reason = await client.post("/api/v1/hr/site-attendance", json=body, headers=writer)
        assert missing_reason.status_code == 409, missing_reason.text
        assert missing_reason.json()["error_code"] == "HISTORICAL_REASON_REQUIRED"

        submitted = await client.post(
            "/api/v1/hr/site-attendance",
            json={**body, "historical_reason": "Reconcile the verified site register."},
            headers=writer,
        )
        assert submitted.status_code == 201, submitted.text
        entry_id = submitted.json()["id"]
        assert submitted.json()["submission"]["requirements"]["historical_reason"] == (
            "Reconcile the verified site register."
        )
        assert submitted.json()["submission"]["requirements"]["historical_remediation"] is True
        engineer_decision = await client.post(
            f"/api/v1/hr/site-attendance/{entry_id}/decision",
            json={"expected_revision": 1, "stage": "engineer", "decision": "approved"},
            headers=engineer_headers,
        )
        assert engineer_decision.status_code == 200, engineer_decision.text
        hr_decision = await client.post(
            f"/api/v1/hr/site-attendance/{entry_id}/decision",
            json={
                "expected_revision": engineer_decision.json()["record_revision"],
                "stage": "hr",
                "decision": "approved",
            },
            headers=hr_headers,
        )
        assert hr_decision.status_code == 200, hr_decision.text

        dropped_mode = await client.post(
            f"/api/v1/hr/site-attendance/{entry_id}/correction",
            json={
                **body,
                "expected_revision": hr_decision.json()["record_revision"],
                "correction_reason": "Check the historical record again.",
            },
            headers=writer,
        )
        assert dropped_mode.status_code == 422, dropped_mode.text
        assert dropped_mode.json()["error_code"] == "HISTORICAL_REASON_REQUIRED"

        corrected = await client.post(
            f"/api/v1/hr/site-attendance/{entry_id}/correction",
            json={
                **body,
                "historical_reason": "Reconcile the verified site register.",
                "expected_revision": hr_decision.json()["record_revision"],
                "correction_reason": "Correct the recorded arrival from the signed register.",
            },
            headers=writer,
        )
        assert corrected.status_code == 200, corrected.text
        assert corrected.json()["submission"]["submission_revision"] == 2
        corrected_engineer = await client.post(
            f"/api/v1/hr/site-attendance/{entry_id}/decision",
            json={
                "expected_revision": corrected.json()["record_revision"],
                "stage": "engineer",
                "decision": "approved",
            },
            headers=engineer_headers,
        )
        assert corrected_engineer.status_code == 200, corrected_engineer.text
        corrected_hr = await client.post(
            f"/api/v1/hr/site-attendance/{entry_id}/decision",
            json={
                "expected_revision": corrected_engineer.json()["record_revision"],
                "stage": "hr",
                "decision": "approved",
            },
            headers=hr_headers,
        )
        assert corrected_hr.status_code == 200, corrected_hr.text
        history = await client.get(
            f"/api/v1/hr/site-attendance/{entry_id}/history", headers=writer
        )
        assert history.status_code == 200, history.text
        assert [row["submission_revision"] for row in history.json()] == [2, 1]
        assert history.json()[1]["requirements"]["historical_reason"] == (
            "Reconcile the verified site register."
        )
        assert history.json()[0]["requirements"]["correction_reason"].startswith(
            "Correct the recorded arrival"
        )
        assert history.json()[0]["requirements"]["historical_remediation"] is True

        async with AsyncSessionLocal.begin() as session:
            session.add(
                HrTimesheet(
                    id=uuid4(),
                    employee_id=employee.id,
                    project_id=project.id,
                    period_start=work_date,
                    period_end=work_date,
                    regular_hours=Decimal("8.00"),
                    overtime_hours=Decimal("0.00"),
                    status="locked",
                )
            )
        locked = await client.post(
            f"/api/v1/hr/site-attendance/{entry_id}/correction",
            json={
                **body,
                "historical_reason": "Reconcile the verified site register.",
                "expected_revision": corrected_hr.json()["record_revision"],
                "correction_reason": "Attempt correction after payroll lock.",
            },
            headers=writer,
        )
        assert locked.status_code == 409
        assert "locked timesheet period" in locked.json()["detail"]


@pytest.fixture
async def so02_historical_site():
    """Only synthetic accounts and dated evidence; no substitution policy or grants."""
    await skip_if_database_unavailable()
    accounts = {
        name: await create_user(role)
        for name, role in (
            ("recorder", "site_supervisor"),
            ("engineer", "mep_project_manager"),
            ("hr", "hr_manager"),
            ("peer_recorder", "site_supervisor"),
            ("peer_engineer", "mep_project_manager"),
            ("manager", "group_project_manager"),
            ("subject", "hr_manager"),
            ("foreign_engineer", "mep_project_manager"),
        )
    }
    manager = accounts["manager"][0]
    project = await create_project(manager, accounts["engineer"][0])
    await create_project(manager, accounts["foreign_engineer"][0])
    day = business_today() - timedelta(days=14)
    async with AsyncSessionLocal.begin() as session:
        stored_project = await session.get(Project, project.id)
        assert stored_project is not None
        stored_project.status = "completed"
        calendar = HrWorkCalendar(
            code=f"SO02-{uuid4().hex[:8]}",
            name="Synthetic historical schedule",
            project_id=project.id,
            timezone="Asia/Qatar",
            status="published",
            published_at=utc_now(),
            effective_from=day,
            effective_to=day,
        )
        employee = HrEmployee(
            employee_code=f"SO02-{uuid4().hex[:8]}",
            first_name="Synthetic",
            last_name="Historical Worker",
            full_name="Synthetic Historical Worker",
            employment_status="active",
            join_date=day - timedelta(days=30),
            user_id=accounts["subject"][0].id,
        )
        session.add_all([calendar, employee])
        session.add_all(
            ProjectMember(project_id=project.id, user_id=accounts[name][0].id)
            for name in ("recorder", "peer_recorder", "peer_engineer")
        )
        await session.flush()
        session.add(
            HrShiftAssignment(
                employee_id=employee.id,
                calendar_id=calendar.id,
                project_id=project.id,
                shift_name="Synthetic dated site assignment",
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
        "historical_reason": "Verified synthetic dated register.",
    }
    async with create_test_client() as client:
        headers = {
            name: {"Authorization": f"Bearer {await login_for_token(client, user, password)}"}
            for name, (user, password) in accounts.items()
        }
        created = await client.post(
            "/api/v1/hr/site-attendance", json=body, headers=headers["recorder"]
        )
        assert created.status_code == 201, created.text
        assert created.json()["submission"]["engineer_id"] == str(accounts["engineer"][0].id)
        yield client, body, accounts, headers, created.json()


async def _so02_receipts(client, entry_id, headers):
    history = await client.get(f"/api/v1/hr/site-attendance/{entry_id}/history", headers=headers)
    assert history.status_code == 200, history.text
    async with AsyncSessionLocal() as session:
        audit = list(
            await session.scalars(
                select(ActivityLog.id)
                .where(
                    ActivityLog.entity_id == UUID(entry_id),
                    ActivityLog.action.like("hr.site_attendance.%"),
                    ActivityLog.deleted_at.is_(None),
                )
                .order_by(ActivityLog.id)
            )
        )
        notifications = list(
            await session.scalars(
                select(Notification.id)
                .where(Notification.reference_id == UUID(entry_id))
                .order_by(Notification.id)
            )
        )
        entry = await session.get(HrAttendanceEntry, UUID(entry_id))
        assert entry is not None
        state = (
            entry.recorded_by_id,
            entry.status,
            entry.record_revision,
            entry.site_submission_revision,
            entry.approved_by_id,
            entry.approved_at,
        )
    return history.json(), audit, notifications, state


async def test_so02_historical_successor_retains_decisions_and_rejects_stale_review(
    so02_historical_site,
) -> None:
    client, body, accounts, headers, entry = so02_historical_site
    path = f"/api/v1/hr/site-attendance/{entry['id']}"
    for stage, actor in (("engineer", "engineer"), ("hr", "hr")):
        response = await client.post(
            f"{path}/decision",
            headers=headers[actor],
            json={
                "expected_revision": entry["record_revision"],
                "stage": stage,
                "decision": "approved",
            },
        )
        assert response.status_code == 200, response.text
        entry = response.json()
    before = await _so02_receipts(client, entry["id"], headers["hr"])
    correction = {
        **body,
        "expected_revision": entry["record_revision"],
        "correction_reason": "Correct synthetic hours against the original register.",
        "worked_hours": "7.00",
    }
    stale = await client.post(
        f"{path}/correction",
        headers=headers["recorder"],
        json={
            **correction,
            "expected_revision": entry["record_revision"] - 1,
        },
    )
    assert stale.status_code == 409, stale.text
    assert stale.json()["error_code"] == "REVISION_CONFLICT"
    assert await _so02_receipts(client, entry["id"], headers["hr"]) == before
    corrected = await client.post(
        f"{path}/correction", headers=headers["recorder"], json=correction
    )
    assert corrected.status_code == 200, corrected.text
    successor = corrected.json()
    assert successor["stage"] == "pending_engineer"
    assert successor["submission"]["submission_revision"] == 2
    assert successor["submission"]["submitted_by"] == str(accounts["recorder"][0].id)
    for key in (
        "engineer_decision",
        "engineer_decided_at",
        "hr_id",
        "hr_decision",
        "hr_decided_at",
    ):
        assert successor["submission"][key] is None
    retained = await _so02_receipts(client, entry["id"], headers["hr"])
    assert retained[0][1:] == before[0]
    assert retained[3][0] == before[3][0]
    for stage, revision, actor in (
        ("engineer", entry["record_revision"], "engineer"),
        ("hr", successor["record_revision"], "hr"),
    ):
        denied = await client.post(
            f"{path}/decision",
            headers=headers[actor],
            json={
                "expected_revision": revision,
                "stage": stage,
                "decision": "approved",
            },
        )
        assert denied.status_code == 409, denied.text
        assert await _so02_receipts(client, entry["id"], headers["hr"]) == retained
    for stage, actor in (("engineer", "engineer"), ("hr", "hr")):
        response = await client.post(
            f"{path}/decision",
            headers=headers[actor],
            json={
                "expected_revision": successor["record_revision"],
                "stage": stage,
                "decision": "approved",
            },
        )
        assert response.status_code == 200, response.text
        successor = response.json()
    assert successor["stage"] == "approved"
    assert (await _so02_receipts(client, entry["id"], headers["hr"]))[0][1:] == before[0]


@pytest.mark.parametrize("unavailable_actor", ["recorder", "engineer"])
@pytest.mark.parametrize("unavailable_state", ["inactive", "unassigned"])
async def test_so02_unavailable_original_actor_retains_history_without_transfer(
    so02_historical_site,
    unavailable_actor: str,
    unavailable_state: str,
) -> None:
    client, body, accounts, headers, entry = so02_historical_site
    path = f"/api/v1/hr/site-attendance/{entry['id']}"
    if unavailable_actor == "recorder":
        returned = await client.post(
            f"{path}/decision",
            headers=headers["engineer"],
            json={
                "expected_revision": entry["record_revision"],
                "stage": "engineer",
                "decision": "returned",
                "comments": "Recheck synthetic source hours.",
            },
        )
        assert returned.status_code == 200, returned.text
        entry = returned.json()
    before = await _so02_receipts(client, entry["id"], headers["hr"])
    async with AsyncSessionLocal.begin() as session:
        actor_id = accounts[unavailable_actor][0].id
        if unavailable_state == "inactive":
            actor = await session.get(User, actor_id)
            assert actor is not None
            actor.is_active = False
        else:
            membership = await session.scalar(
                select(ProjectMember).where(
                    ProjectMember.project_id == UUID(body["project_id"]),
                    ProjectMember.user_id == actor_id,
                )
            )
            assert membership is not None
            membership.deleted_at = utc_now()
    action = "correction" if unavailable_actor == "recorder" else "decision"
    payload = (
        {
            **body,
            "expected_revision": entry["record_revision"],
            "correction_reason": "Recheck the synthetic historical source.",
        }
        if unavailable_actor == "recorder"
        else {
            "expected_revision": entry["record_revision"],
            "stage": "engineer",
            "decision": "approved",
        }
    )
    blocked = await client.post(
        f"{path}/{action}", headers=headers[unavailable_actor], json=payload
    )
    expected = (
        401
        if unavailable_state == "inactive"
        else (403 if unavailable_actor == "recorder" else 404)
    )
    assert blocked.status_code == expected, blocked.text
    peer = await client.post(
        f"{path}/{action}", headers=headers[f"peer_{unavailable_actor}"], json=payload
    )
    assert peer.status_code == (404 if unavailable_actor == "recorder" else 403), peer.text
    if unavailable_actor == "engineer":
        premature_hr = await client.post(
            f"{path}/decision",
            headers=headers["hr"],
            json={
                "expected_revision": entry["record_revision"],
                "stage": "hr",
                "decision": "approved",
            },
        )
        assert premature_hr.status_code == 409, premature_hr.text
        assert entry["stage"] == "pending_engineer"
    assert await _so02_receipts(client, entry["id"], headers["hr"]) == before


@pytest.mark.parametrize("actor_name", ["recorder", "engineer", "subject", "foreign_engineer"])
async def test_so02_historical_review_preserves_scope_and_independence(
    so02_historical_site,
    actor_name: str,
) -> None:
    client, _, accounts, headers, entry = so02_historical_site
    path = f"/api/v1/hr/site-attendance/{entry['id']}"
    reviewed = await client.post(
        f"{path}/decision",
        headers=headers["engineer"],
        json={
            "expected_revision": entry["record_revision"],
            "stage": "engineer",
            "decision": "approved",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    entry = reviewed.json()
    before = await _so02_receipts(client, entry["id"], headers["hr"])
    # Synthetic role transitions keep maker/prior-stage identity; they grant no reassignment.
    if actor_name in {"recorder", "engineer"}:
        async with AsyncSessionLocal.begin() as session:
            actor = await session.get(User, accounts[actor_name][0].id)
            assert actor is not None
            actor.role = "hr_manager"
    stage = "engineer" if actor_name == "foreign_engineer" else "hr"
    denied = await client.post(
        f"{path}/decision",
        headers=headers[actor_name],
        json={
            "expected_revision": entry["record_revision"],
            "stage": stage,
            "decision": "approved",
        },
    )
    assert denied.status_code == (404 if actor_name == "foreign_engineer" else 403), denied.text
    if actor_name == "foreign_engineer":
        hidden = await client.get(f"{path}/history", headers=headers[actor_name])
        assert hidden.status_code == 404, hidden.text
    assert await _so02_receipts(client, entry["id"], headers["hr"]) == before


async def test_so02_historical_correction_without_configured_reviewer_is_atomic(
    so02_historical_site,
) -> None:
    client, body, accounts, headers, entry = so02_historical_site
    path = f"/api/v1/hr/site-attendance/{entry['id']}"
    returned = await client.post(
        f"{path}/decision",
        headers=headers["engineer"],
        json={
            "expected_revision": entry["record_revision"],
            "stage": "engineer",
            "decision": "returned",
            "comments": "Recheck the synthetic source register.",
        },
    )
    assert returned.status_code == 200, returned.text
    entry = returned.json()
    before = await _so02_receipts(client, entry["id"], headers["hr"])
    async with AsyncSessionLocal.begin() as session:
        for name in ("engineer", "peer_engineer", "manager"):
            actor = await session.get(User, accounts[name][0].id)
            assert actor is not None
            actor.is_active = False
    failed = await client.post(
        f"{path}/correction",
        headers=headers["recorder"],
        json={
            **body,
            "expected_revision": entry["record_revision"],
            "correction_reason": "Correct using the verified synthetic register.",
        },
    )
    assert failed.status_code == 409, failed.text
    assert failed.json()["error_code"] == "APPROVER_NOT_CONFIGURED"
    assert await _so02_receipts(client, entry["id"], headers["hr"]) == before


@pytest.mark.parametrize("boundary", ["cancelled", "deleted", "employment", "assignment"])
async def test_so02_historical_review_rechecks_project_and_work_date_evidence(
    so02_historical_site,
    boundary: str,
) -> None:
    client, body, _, headers, entry = so02_historical_site
    before = await _so02_receipts(client, entry["id"], headers["hr"])
    day = date.fromisoformat(body["work_date"])
    async with AsyncSessionLocal.begin() as session:
        if boundary in {"cancelled", "deleted"}:
            project = await session.get(Project, UUID(body["project_id"]))
            assert project is not None
            if boundary == "cancelled":
                project.status = "cancelled"
            else:
                project.deleted_at = utc_now()
        elif boundary == "employment":
            employee = await session.get(HrEmployee, UUID(body["employee_id"]))
            assert employee is not None
            employee.join_date = day + timedelta(days=1)
        else:
            shift = await session.scalar(
                select(HrShiftAssignment).where(
                    HrShiftAssignment.employee_id == UUID(body["employee_id"])
                )
            )
            assert shift is not None
            shift.effective_from = day + timedelta(days=1)
            shift.effective_to = day + timedelta(days=1)
    denied = await client.post(
        f"/api/v1/hr/site-attendance/{entry['id']}/decision",
        headers=headers["engineer"],
        json={
            "expected_revision": entry["record_revision"],
            "stage": "engineer",
            "decision": "approved",
        },
    )
    assert denied.status_code == 404, denied.text
    assert await _so02_receipts(client, entry["id"], headers["hr"]) == before
