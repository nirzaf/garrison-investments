from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, update

from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrEmployee,
    HrEmploymentHistory,
    HrHoliday,
    HrLeavePolicy,
    HrLeaveType,
    HrShiftAssignment,
    HrWorkCalendar,
)
from app.models.user import User
from app.schemas.hr import LeaveAccrualRequest
from app.services.hr_leave_accrual import _plan_leave_accrual
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from app.utils.time import business_today
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr_shift_changes import WEEK, Setup
from tests.test_inventory import create_test_client, create_user, skip_if_database_unavailable

pytestmark = pytest.mark.asyncio
SITE = "/api/v1/hr/site-attendance"
CALENDARS = "/api/v1/hr/calendars"


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


async def set_calendar(case: Setup, **values) -> None:
    async with AsyncSessionLocal.begin() as session:
        await session.execute(
            update(HrWorkCalendar).where(HrWorkCalendar.id == case.calendar).values(**values)
        )


async def site_day(client, headers, case: Setup, day: date) -> tuple[list[dict], dict]:
    params = {"project_id": str(case.first), "work_date": day.isoformat()}
    workers = await client.get(
        f"{SITE}/workers", params={**params, "missing_only": "true"}, headers=headers
    )
    counts = await client.get(f"{SITE}/completeness", params=params, headers=headers)
    assert workers.status_code == counts.status_code == 200, (workers.text, counts.text)
    return workers.json()["items"], counts.json()


def attendance(case: Setup, day: date) -> dict:
    return {
        "employee_id": str(case.employee),
        "project_id": str(case.first),
        "work_date": day.isoformat(),
        "attendance_status": "present",
        "worked_hours": "8.00",
        "overtime_hours": "0.00",
    }


@pytest.mark.parametrize("reason", ["weekday", "holiday"])
async def test_rest_day_is_not_missing_but_work_can_be_recorded(reason: str) -> None:
    case = await Setup().build()
    workdays = [day for day in WEEK if day != WEEK[case.today.weekday()]]
    if reason == "weekday":
        await set_calendar(case, work_days_json=workdays)
    else:
        async with AsyncSessionLocal.begin() as session:
            session.add(
                HrHoliday(calendar_id=case.calendar, holiday_date=case.today, name="Poya day")
            )
    async with create_test_client() as client:
        await case.create(client, await case.headers(client), case.first)
        supervisor = await case.headers(client, case.supervisor)

        workers, counts = await site_day(client, supervisor, case, case.today)
        assert [(row["id"], row["rest_day"]) for row in workers] == [(str(case.employee), True)]
        assert (counts["expected_workers"], counts["missing_workers"]) == (0, 0)
        assert counts["rest_day_workers"] == 1 and counts["items"] == []
        assert counts["empty_roster"] is False and counts["is_complete"] is False

        workers, counts = await site_day(client, supervisor, case, case.today - timedelta(days=1))
        assert [row["rest_day"] for row in workers] == [False]
        assert (counts["missing_workers"], counts["rest_day_workers"]) == (1, 0)

        # HR can require attendance on rest days, for example for island crews.
        await set_calendar(case, expect_attendance_on_rest_days=True)
        _, counts = await site_day(client, supervisor, case, case.today)
        assert (counts["missing_workers"], counts["rest_day_workers"]) == (1, 0)
        await set_calendar(case, expect_attendance_on_rest_days=False)

        worked = await client.post(SITE, json=attendance(case, case.today), headers=supervisor)
        assert worked.status_code == 201, worked.text
        _, counts = await site_day(client, supervisor, case, case.today)
        assert (counts["expected_workers"], counts["recorded_workers"]) == (1, 1)
        assert counts["rest_day_workers"] == 0 and counts["is_complete"] is False


async def test_lapsed_calendar_keeps_the_worker_expected() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        await case.create(client, await case.headers(client), case.first)
        await set_calendar(
            case, work_days_json=[], effective_to=case.today - timedelta(days=1)
        )
        supervisor = await case.headers(client, case.supervisor)
        _, counts = await site_day(client, supervisor, case, case.today)
        assert (counts["missing_workers"], counts["rest_day_workers"]) == (1, 0)


@pytest.mark.parametrize("status", ["resigned", "terminated"])
async def test_last_working_day_can_be_recorded_after_offboarding(status: str) -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        await case.create(client, await case.headers(client), case.first)
        supervisor = await case.headers(client, case.supervisor)

        async def leave_on(day: date) -> None:
            async with AsyncSessionLocal.begin() as session:
                await session.execute(
                    update(HrEmployee)
                    .where(HrEmployee.id == case.employee)
                    .values(employment_status=status, termination_date=day)
                )

        await leave_on(case.today - timedelta(days=1))
        workers, _ = await site_day(client, supervisor, case, case.today)
        assert workers == []
        refused = await client.post(SITE, json=attendance(case, case.today), headers=supervisor)
        assert refused.status_code >= 400

        await leave_on(case.today)
        workers, counts = await site_day(client, supervisor, case, case.today)
        assert [row["id"] for row in workers] == [str(case.employee)]
        assert counts["missing_workers"] == 1
        recorded = await client.post(SITE, json=attendance(case, case.today), headers=supervisor)
        assert recorded.status_code == 201, recorded.text


async def test_separated_worker_without_an_end_date_is_not_eligible() -> None:
    case = await Setup().build()
    async with create_test_client() as client:
        await case.create(client, await case.headers(client), case.first)
        async with AsyncSessionLocal.begin() as session:
            await session.execute(
                update(HrEmployee)
                .where(HrEmployee.id == case.employee)
                .values(employment_status="terminated", termination_date=None)
            )
        supervisor = await case.headers(client, case.supervisor)
        workers, _ = await site_day(client, supervisor, case, case.today)
        assert workers == []


async def test_new_calendar_replaces_the_published_one_from_a_future_day() -> None:
    case = await Setup().build()
    await set_calendar(case, project_id=case.first)
    switch = case.today + timedelta(days=3)
    holiday = switch + timedelta(days=1)
    async with AsyncSessionLocal.begin() as session:
        session.add(HrHoliday(calendar_id=case.calendar, holiday_date=holiday, name="Eid"))
    reviewer = await create_user("hr_manager")
    async with create_test_client() as client:
        hr = await case.headers(client)
        other = await case.headers(client, reviewer)
        await case.create(client, hr, case.first)

        async def approved(start: date, end: date, *, with_holiday: bool = True) -> dict:
            created = await client.post(
                CALENDARS,
                headers=hr,
                json={
                    "code": f"NEXT-{uuid4().hex[:8]}",
                    "name": "Friday rest",
                    "work_days_json": [day for day in WEEK if day != "FRI"],
                    "standard_start_time": "07:00",
                    "standard_end_time": "16:00",
                    "daily_hours": "8.00",
                    "expect_attendance_on_rest_days": True,
                    "project_id": str(case.first),
                    "effective_from": start.isoformat(),
                    "effective_to": end.isoformat(),
                    "timezone": "Indian/Maldives",
                },
            )
            assert created.status_code == 201, created.text
            row = created.json()
            assert row["expect_attendance_on_rest_days"] is True
            revision = row["revision"]
            if with_holiday and start <= holiday <= end:
                added = await client.post(
                    "/api/v1/hr/holidays",
                    headers=hr,
                    json={
                        "calendar_id": row["id"],
                        "holiday_date": holiday.isoformat(),
                        "name": "Eid",
                    },
                )
                assert added.status_code == 201, added.text
                revision += 1
            for action, headers in (("submit", hr), ("approve", other)):
                decided = await decide(row["id"], action, revision, headers)
                assert decided.status_code == 200, decided.text
                revision = decided.json()["revision"]
            return decided.json()

        async def decide(calendar_id, action, revision, headers, **extra):
            return await client.post(
                f"{CALENDARS}/{calendar_id}/decision",
                headers=headers,
                json={"action": action, "expected_revision": revision, **extra},
            )

        async def replace(row):
            return await decide(row["id"], "publish", row["revision"], hr, replace_current=True)

        # Nothing already worked, no scheduled tail and no holiday may be lost.
        assert (await replace(await approved(case.today, case.end))).status_code == 422
        too_short = await approved(switch, case.today + timedelta(days=5))
        assert (await replace(too_short)).status_code == 422
        forgotten = await replace(await approved(switch, case.end, with_holiday=False))
        assert forgotten.json()["error_code"] == "CALENDAR_HOLIDAYS_MISSING"
        assert holiday.isoformat() in forgotten.json()["detail"]

        row = await approved(switch, case.end)
        blocked = await decide(row["id"], "publish", row["revision"], hr)
        assert blocked.json()["error_code"] == "CALENDAR_WINDOW_COVERED"
        published = await replace(row)
        assert published.status_code == 200, published.text

    async with AsyncSessionLocal() as session:
        shifts = [
            (shift.calendar_id, shift.project_id, shift.effective_from, shift.effective_to)
            for shift in await session.scalars(
                select(HrShiftAssignment)
                .where(HrShiftAssignment.employee_id == case.employee)
                .order_by(HrShiftAssignment.effective_from)
            )
        ]
        before = switch - timedelta(days=1)
        assert shifts == [
            (case.calendar, case.first, case.start, before),
            (UUID(row["id"]), case.first, switch, case.end),
        ]
        current = await session.get(HrWorkCalendar, case.calendar)
        assert current is not None and current.effective_to == before
        audit = await session.scalar(
            select(ActivityLog).where(
                ActivityLog.action == "hr.calendar.replaced", ActivityLog.entity_id == case.calendar
            )
        )
        assert audit is not None and audit.new_values is not None
        assert audit.new_values["moved_shifts"] == 1


@pytest.mark.parametrize(
    ("last_day", "prorated", "counted", "credit"),
    [
        ("end", False, True, "1.00"),
        ("end", False, False, None),
        ("middle", True, True, "15"),
        ("middle", True, False, "14"),
        ("first", True, True, "1"),
        ("first", True, False, None),
    ],
)
async def test_leave_credit_follows_the_policy_for_the_last_day(
    last_day: str, prorated: bool, counted: bool, credit: str | None
) -> None:
    await skip_if_database_unavailable()
    user, _ = await create_user("hr_manager")
    end = business_today().replace(day=1) - timedelta(days=1)
    start = end.replace(day=1)
    leaving = {"end": end, "middle": start.replace(day=15), "first": start}[last_day]
    joined = start - timedelta(days=60)
    async with AsyncSessionLocal() as session:
        employee = HrEmployee(
            employee_code=f"LAST-{uuid4().hex[:8]}",
            first_name="Last",
            last_name="Day",
            full_name="Last Day",
            employment_status="resigned",
            employment_category="permanent",
            join_date=joined,
            termination_date=leaving,
        )
        leave_type = HrLeaveType(
            code=f"LAST-{uuid4().hex[:8]}", name="Annual", is_paid=True, is_active=True
        )
        session.add_all([employee, leave_type])
        await session.flush()
        policy = HrLeavePolicy(
            code=f"LAST-{uuid4().hex[:8]}",
            name="Annual",
            leave_type_id=leave_type.id,
            annual_entitlement_days=Decimal("12.00"),
            accrual_frequency="monthly",
            prorate_by_calendar_day=prorated,
            status="approved",
            is_active=True,
            approved_at=utc_now(),
            effective_from=joined,
            effective_to=end,
        )
        if not counted:
            policy.count_last_working_day = False
        session.add_all(
            [
                policy,
                HrEmploymentHistory(
                    employee_id=employee.id,
                    change_type="created",
                    effective_date=joined,
                    new_snapshot={
                        "employment_status": "active",
                        "employment_category": "permanent",
                    },
                ),
                HrEmploymentHistory(
                    employee_id=employee.id,
                    change_type="offboarding_completed",
                    effective_date=leaving,
                    new_snapshot={"employment_status": "resigned"},
                ),
            ]
        )
        await session.flush()
        actor = await session.get(User, user.id)
        payload = LeaveAccrualRequest(
            employee_id=employee.id,
            leave_type_id=leave_type.id,
            year=start.year,
            month=start.month,
        )
        if credit is None:
            with pytest.raises(AppException) as refused:
                await _plan_leave_accrual(session, payload, actor, lock=False)
            assert refused.value.error_code == "LEAVE_ACCRUAL_EMPLOYMENT_PERIOD"
        else:
            quote, _, _ = await _plan_leave_accrual(session, payload, actor, lock=False)
            month_days = monthrange(start.year, start.month)[1]
            expected = (
                Decimal(credit)
                if last_day == "end"
                else (Decimal(credit) / month_days).quantize(Decimal("0.01"))
            )
            assert quote.days == expected
            if last_day == "end":
                assert quote.eligible_through is None
            else:
                assert quote.eligible_through == (
                    leaving if counted else leaving - timedelta(days=1)
                )
        await session.rollback()
