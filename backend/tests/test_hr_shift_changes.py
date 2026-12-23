import asyncio
from datetime import date, time, timedelta
from typing import Self
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrAttendanceEntry,
    HrEmployee,
    HrPayrollPeriod,
    HrRosterAllocation,
    HrShiftAssignment,
    HrWorkCalendar,
)
from app.models.project import Project
from app.models.project_member import ProjectMember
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
SHIFTS = "/api/v1/hr/shifts"
WEEK = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


class Setup:
    """One worker, a published calendar around today, and two open projects."""

    def __init__(self) -> None:
        self.today = business_today()
        self.start = self.today - timedelta(days=10)
        self.end = self.today + timedelta(days=10)

    async def build(self) -> Self:
        await skip_if_database_unavailable()
        manager, _ = await create_user("group_project_manager")
        engineer, _ = await create_user("mep_project_manager")
        self.hr = await create_user("hr_manager")
        self.supervisor = await create_user("site_supervisor")
        self.first = (await create_project(manager, engineer)).id
        self.second = (await create_project(manager, engineer)).id
        async with AsyncSessionLocal.begin() as session:
            employee = HrEmployee(
                employee_code=f"SHIFT-{uuid4().hex[:8]}",
                first_name="Shift",
                last_name="Worker",
                full_name="Shift Worker",
                employment_status="active",
                join_date=self.start,
            )
            calendar = HrWorkCalendar(
                code=f"SHIFT-{uuid4().hex[:6]}",
                name="Shift calendar",
                timezone="Asia/Qatar",
                status="published",
                published_at=utc_now(),
                effective_from=self.start,
                effective_to=self.end,
                work_days_json=WEEK,
                standard_start_time=time(7),
                standard_end_time=time(16),
            )
            session.add_all([employee, calendar])
            session.add_all(
                ProjectMember(project_id=project, user_id=self.supervisor[0].id)
                for project in (self.first, self.second)
            )
            await session.flush()
            self.employee, self.calendar = employee.id, calendar.id
        return self

    async def headers(self, client, account=None) -> dict[str, str]:
        user, password = account or self.hr
        return {"Authorization": f"Bearer {await login_for_token(client, user, password)}"}

    async def create(self, client, headers, project=None) -> dict:
        response = await client.post(
            SHIFTS,
            headers=headers,
            json={
                "employee_id": str(self.employee),
                "calendar_id": str(self.calendar),
                "project_id": str(project) if project else None,
                "shift_name": "Main",
                "effective_from": self.start.isoformat(),
                "start_time": "07:00",
                "end_time": "16:00",
            },
        )
        assert response.status_code == 201, response.text
        return response.json()

    async def change(self, client, headers, shift, project=None, *, day: date, **extra):
        return await client.post(
            f"{SHIFTS}/{shift['id']}/change",
            headers=headers,
            json={
                "action": "reassign" if project else "stop",
                "project_id": str(project) if project else None,
                "apply_from": day.isoformat(),
                "reason": "Wrong site was chosen",
                "expected_updated_at": shift["updated_at"],
                **extra,
            },
        )

    async def shifts(self) -> list[tuple]:
        async with AsyncSessionLocal() as session:
            rows = await session.scalars(
                select(HrShiftAssignment)
                .where(HrShiftAssignment.employee_id == self.employee)
                .order_by(HrShiftAssignment.effective_from)
            )
            return [(r.project_id, r.effective_from, r.effective_to) for r in rows]

    async def rostered(self, client, headers, project, day: date) -> bool:
        response = await client.get(
            "/api/v1/hr/site-attendance/workers",
            headers=headers,
            params={"project_id": str(project), "work_date": day.isoformat()},
        )
        assert response.status_code == 200, response.text
        return str(self.employee) in {row["id"] for row in response.json()["items"]}


async def test_shift_without_a_project_can_be_moved_onto_a_site_roster() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        hr = await case.headers(client)
        supervisor = await case.headers(client, case.supervisor)
        shift = await case.create(client, hr)
        assert shift["project_id"] is None
        listed = (await client.get(SHIFTS, headers=hr)).json()["items"]
        row = next(item for item in listed if item["id"] == shift["id"])
        assert (row["employee_name"], row["project_name"]) == ("Shift Worker", None)
        assert not await case.rostered(client, supervisor, case.first, case.today)

        # Earlier days hold ordinary HR attendance, which the correction must not disturb.
        async with AsyncSessionLocal.begin() as session:
            session.add(
                HrAttendanceEntry(
                    employee_id=case.employee,
                    shift_assignment_id=shift["id"],
                    work_date=case.today - timedelta(days=1),
                    attendance_status="present",
                    source="manual",
                )
            )
        blocked = await case.change(client, hr, shift, case.first, day=case.start)
        assert blocked.status_code == 409
        assert blocked.json()["error_code"] == "SHIFT_ATTENDANCE_RECORDED"
        assert (case.today - timedelta(days=1)).isoformat() in blocked.json()["detail"]

        moved = await case.change(client, hr, shift, case.first, day=case.today)
        assert moved.status_code == 200, moved.text
        assert moved.json()["total"] == 2
        yesterday = case.today - timedelta(days=1)
        assert await case.shifts() == [
            (None, case.start, yesterday),
            (case.first, case.today, case.end),
        ]
        assert await case.rostered(client, supervisor, case.first, case.today)

    async with AsyncSessionLocal() as session:
        log = await session.scalar(
            select(ActivityLog).where(
                ActivityLog.entity_id == shift["id"], ActivityLog.action == "hr.shift.reassigned"
            )
        )
        assert log is not None and log.comments == "Wrong site was chosen"
        assert log.old_values is not None and log.new_values is not None
        assert log.old_values["effective_to"] == case.end.isoformat()
        assert log.new_values["project_id"] == str(case.first)


async def test_whole_shift_moves_in_place_and_can_be_removed_and_replaced() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        hr = await case.headers(client)
        shift = await case.create(client, hr, case.first)
        same = await case.change(client, hr, shift, case.first, day=case.start)
        assert same.status_code == 409
        moved = await case.change(client, hr, shift, case.second, day=case.start)
        assert moved.status_code == 200, moved.text
        current = moved.json()["items"][0]
        assert current["id"] == shift["id"] and current["project_name"]
        assert await case.shifts() == [(case.second, case.start, case.end)]

        stale = await case.change(client, hr, shift, case.first, day=case.start)
        assert stale.status_code == 409 and stale.json()["error_code"] == "REVISION_CONFLICT"

        removed = await case.change(client, hr, current, day=case.start)
        assert removed.status_code == 200 and removed.json() == {"items": [], "total": 0}
        assert await case.shifts() == []
        await case.create(client, hr, case.first)
        assert await case.shifts() == [(case.first, case.start, case.end)]


async def test_stopping_a_shift_keeps_history_and_frees_later_dates() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        hr = await case.headers(client)
        shift = await case.create(client, hr, case.first)
        allocation = await client.post(
            "/api/v1/hr/roster",
            headers=hr,
            json={
                "id": str(uuid4()),
                "employee_id": str(case.employee),
                "project_id": str(case.second),
                "work_date": case.today.isoformat(),
            },
        )
        assert allocation.status_code == 201, allocation.text
        in_use = await case.change(client, hr, shift, day=case.start)
        assert in_use.status_code == 409 and in_use.json()["error_code"] == "SHIFT_IN_USE"

        stopped = await case.change(client, hr, shift, day=case.today)
        assert stopped.status_code == 200, stopped.text
        assert await case.shifts() == [
            (case.first, case.start, case.today - timedelta(days=1))
        ]
        async with AsyncSessionLocal() as session:
            kept = await session.get(HrRosterAllocation, allocation.json()["id"])
            assert kept is not None and str(kept.shift_id) == shift["id"]


async def test_shift_change_rejects_invalid_dates_projects_and_closed_payroll() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        hr = await case.headers(client)
        shift = await case.create(client, hr, case.first)
        for day in (case.start - timedelta(days=1), case.end + timedelta(days=1)):
            assert (
                await case.change(client, hr, shift, case.second, day=day)
            ).status_code == 422
        for extra in ({"project_id": None}, {"reason": "  "}, {"action": "stop"}):
            assert (
                await case.change(client, hr, shift, case.second, day=case.today, **extra)
            ).status_code == 422
        assert (
            await case.change(client, hr, shift, uuid4(), day=case.today)
        ).status_code == 404
        assert (
            await case.change(client, hr, {**shift, "id": uuid4()}, case.second, day=case.today)
        ).status_code == 404
        async with AsyncSessionLocal.begin() as session:
            project = await session.get(Project, case.second)
            assert project is not None
            project.status = "completed"
        assert (
            await case.change(client, hr, shift, case.second, day=case.today)
        ).status_code == 409

        period_id = uuid4()
        async with AsyncSessionLocal.begin() as session:
            project = await session.get(Project, case.second)
            assert project is not None
            project.status = "active"
            session.add(
                HrPayrollPeriod(
                    id=period_id,
                    period_code=f"shift-{uuid4().hex[:8]}",
                    period_start=case.start,
                    period_end=case.today - timedelta(days=5),
                    pay_date=case.today,
                    status="closed",
                )
            )
        try:
            closed = await case.change(client, hr, shift, case.second, day=case.start)
            assert closed.status_code == 409 and "closed payroll" in closed.json()["detail"]
            assert await case.shifts() == [(case.first, case.start, case.end)]
            later = await case.change(client, hr, shift, case.second, day=case.today)
            assert later.status_code == 200, later.text
        finally:
            async with AsyncSessionLocal.begin() as session:
                await session.delete(await session.get(HrPayrollPeriod, period_id))


async def test_only_policy_managers_can_change_a_shift() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        shift = await case.create(client, await case.headers(client), case.first)
        supervisor = await case.headers(client, case.supervisor)
        denied = await case.change(client, supervisor, shift, case.second, day=case.today)
        assert denied.status_code == 403 and denied.json()["error_code"] == "PERMISSION_DENIED"
        assert await case.shifts() == [(case.first, case.start, case.end)]


async def test_concurrent_shift_changes_apply_once() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        hr = await case.headers(client)
        shift = await case.create(client, hr)
        results = await asyncio.gather(
            case.change(client, hr, shift, case.first, day=case.today),
            case.change(client, hr, shift, case.second, day=case.today),
        )
        assert sorted(r.status_code for r in results) == [200, 409]
        assert len(await case.shifts()) == 2
