"""CFG-08 synthetic calendar evidence; no real workweek, holidays or roster.

Stored publication fixtures and service commits are contained in an outer
transaction which is always rolled back. No policy or schedule is activated.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import check_database, engine
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrEmployee,
    HrHoliday,
    HrLeaveLedger,
    HrLeaveRequest,
    HrLeaveType,
    HrShiftAssignment,
    HrWorkCalendar,
)
from app.models.notification import Notification
from app.models.task_outbox import TaskOutbox
from app.models.user import User
from app.schemas.hr import (
    LeaveRequestDecisionRequest,
    LeaveUnitsQuery,
    ShiftAssignmentCreateRequest,
    WorkCalendarCreateRequest,
    WorkCalendarDecisionRequest,
)
from app.services.hr_workforce_service import HrWorkforceService
from app.utils.exceptions import AppException
from app.utils.security import utc_now

DAY = date(2096, 6, 2)
pytestmark = pytest.mark.asyncio


@dataclass
class Context:
    session: AsyncSession
    maker: User
    reviewer: User
    employee: HrEmployee
    calendar: HrWorkCalendar
    leave_type: HrLeaveType
    request: HrLeaveRequest
    email: Mock

    @property
    def service(self) -> HrWorkforceService:
        return HrWorkforceService(self.session)


@pytest.fixture
async def context(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Context]:
    settings = get_settings()
    url = make_url(settings.database_url)
    assert settings.app_env == "test" and settings.log_purge_enabled is False
    assert settings.hr_scheduled_leave_policy_ids == []
    assert url.host in {"127.0.0.1", "localhost"} and url.database and "test" in url.database
    await engine.dispose()
    assert await check_database(), "CFG-08 requires disposable local PostgreSQL."
    email = Mock()
    monkeypatch.setattr("app.services.notification_service.send_email_notification.delay", email)
    async with engine.connect() as connection:
        outer = await connection.begin()
        try:
            async with AsyncSession(
                bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
            ) as session:
                maker, reviewer, worker = [
                    User(
                        id=uuid4(), email=f"cfg08-{uuid4().hex}@example.test",
                        full_name=f"Synthetic CFG08 {label}", role=role, is_active=True,
                        must_change_password=False,
                    )
                    for role, label in [
                        ("hr_manager", "maker"), ("hr_manager", "reviewer"),
                        ("quantity_surveyor", "worker"),
                    ]
                ]
                session.add_all([maker, reviewer, worker])
                await session.flush()
                calendar = HrWorkCalendar(
                    id=uuid4(), code=f"CFG08-{uuid4().hex[:12]}",
                    name="Synthetic CFG08 calendar", work_days_json=["SAT", "SUN", "TUE"],
                    effective_from=DAY, effective_to=DAY + timedelta(days=6),
                    timezone="Pacific/Kiritimati", status="published", revision=1,
                    created_by_id=maker.id, submitted_by_id=maker.id,
                    approved_by_id=reviewer.id, published_at=utc_now(),
                )
                leave_type = HrLeaveType(
                    id=uuid4(), code=f"CFG08-{uuid4().hex[:12]}",
                    name="Synthetic generic unpaid leave", is_paid=False, is_active=True,
                    policy_required=False, allow_half_day=True,
                )
                session.add_all([calendar, leave_type])
                await session.flush()
                employee = HrEmployee(
                    id=uuid4(), user_id=worker.id, employee_code=f"CFG08-{uuid4().hex[:12]}",
                    first_name="Synthetic", last_name="Worker", full_name="Synthetic CFG08 Worker",
                    employment_status="active", work_calendar_id=calendar.id,
                )
                session.add(employee)
                await session.flush()
                request = HrLeaveRequest(
                    id=uuid4(), employee_id=employee.id, leave_type_id=leave_type.id,
                    start_date=DAY, end_date=DAY, days_requested=Decimal("1.00"),
                    scheduled_work_dates=[DAY], status="submitted", record_revision=1,
                    requested_by_id=worker.id, approval_route="hr_fallback",
                    fallback_reason_code="manager_missing",
                    fallback_reason="No valid direct supervisor is assigned.",
                    fallback_recorded_at=utc_now(),
                )
                session.add(request)
                await session.flush()
                yield Context(
                    session, maker, reviewer, employee, calendar, leave_type, request, email,
                )
        finally:
            await outer.rollback()
            await engine.dispose()


async def effects(context: Context) -> tuple:
    return tuple([
        await context.session.scalar(select(func.count()).select_from(model))
        for model in (HrLeaveLedger, Notification, TaskOutbox, ActivityLog)
    ])


async def assert_quote_and_approval_blocked(
    context: Context, code: str, operations: tuple[str, ...] = ("quote", "approval"),
) -> AppException:
    before = await effects(context)
    revision = context.request.record_revision
    calls = {
        "quote": lambda: context.service.get_leave_units(context.employee, LeaveUnitsQuery(
            leave_type_id=context.leave_type.id,
            start_date=context.request.start_date, end_date=context.request.end_date,
        )),
        "approval": lambda: context.service.decide_leave_request(
            context.request.id,
            LeaveRequestDecisionRequest(decision="approved", expected_revision=revision),
            context.reviewer,
        ),
        "schedule": lambda: context.service.get_work_schedule(context.employee.id, DAY),
    }
    for operation in operations:
        with pytest.raises(AppException) as blocked:
            await calls[operation]()
        assert (blocked.value.status_code, blocked.value.error_code) == (409, code)
    assert context.request.status == "submitted" and context.request.record_revision == revision
    assert await effects(context) == before
    context.email.assert_not_called()
    return blocked.value


@pytest.mark.parametrize("timezone", ["unconfigured", "", "../UTC"])
@pytest.mark.parametrize("operation", ["quote", "approval", "schedule"])
async def test_invalid_stored_timezone_fails_closed(context, timezone: str, operation: str) -> None:
    context.calendar.timezone = timezone
    await context.session.flush()
    await assert_quote_and_approval_blocked(context, "LEAVE_SCHEDULE_MISSING", (operation,))


@pytest.mark.parametrize("status,action", [
    ("draft", "submit"), ("submitted", "approve"), ("approved", "publish"),
])
async def test_calendar_transition_rechecks_stored_timezone(
    context, status: str, action: Literal["submit", "approve", "publish"],
) -> None:
    context.calendar.status = status
    context.calendar.timezone = "Synthetic/Unconfigured"
    await context.session.flush()
    before = await effects(context)
    with pytest.raises(AppException) as invalid:
        await context.service.decide_work_calendar(
            context.calendar.id,
            WorkCalendarDecisionRequest(action=action, expected_revision=1), context.reviewer,
        )
    assert invalid.value.status_code == 422
    assert (context.calendar.status, context.calendar.revision) == (status, 1)
    assert await effects(context) == before


async def test_invalid_stored_timezone_can_still_be_returned_for_correction(context) -> None:
    context.calendar.status = "approved"
    context.calendar.timezone = "Synthetic/Unconfigured"
    await context.session.flush()
    result = await context.service.decide_work_calendar(
        context.calendar.id,
        WorkCalendarDecisionRequest(
            action="return_to_draft", expected_revision=1,
            reason="Synthetic timezone requires correction before review",
        ),
        context.reviewer,
    )
    assert result.status == "draft" and result.revision == 2
    assert result.approved_by_id is None and result.submitted_by_id is None


async def test_uncovered_date_blocks_quote_and_approval(context) -> None:
    context.calendar.effective_to = DAY
    context.request.end_date = DAY + timedelta(days=2)
    context.session.add(HrWorkCalendar(
        code=f"CFG08-{uuid4().hex[:12]}", name="Synthetic later coverage", is_default=True,
        work_days_json=["MON"], status="published", timezone="UTC",
        effective_from=DAY + timedelta(days=2), effective_to=DAY + timedelta(days=2),
    ))
    await context.session.flush()
    error = await assert_quote_and_approval_blocked(context, "LEAVE_SCHEDULE_MISSING")
    assert (DAY + timedelta(days=1)).isoformat() in error.message
    schedule = await context.service.get_work_schedule(context.employee.id, DAY + timedelta(days=1))
    assert schedule.calendar is None and schedule.shift is None
    assert schedule.holiday is None and schedule.is_workday is None


@pytest.mark.parametrize("status", ["draft", "submitted", "approved"])
async def test_unpublished_calendar_cannot_supply_leave_coverage(context, status: str) -> None:
    context.calendar.status = status
    await context.session.flush()
    await assert_quote_and_approval_blocked(context, "LEAVE_SCHEDULE_MISSING")


async def test_invalid_assigned_timezone_cannot_fall_back_to_valid_employee_calendar(
    context,
) -> None:
    assigned = HrWorkCalendar(
        id=uuid4(), code=f"CFG08-{uuid4().hex[:12]}", name="Synthetic invalid shift calendar",
        work_days_json=["SAT"], status="published", timezone="Synthetic/Invalid",
        effective_from=DAY, effective_to=DAY,
    )
    context.session.add(assigned)
    await context.session.flush()
    context.session.add(HrShiftAssignment(
        employee_id=context.employee.id, calendar_id=assigned.id,
        shift_name="Synthetic invalid assignment", effective_from=DAY, effective_to=DAY,
        start_time=time(8), end_time=time(9),
    ))
    await context.session.flush()
    await assert_quote_and_approval_blocked(context, "LEAVE_SCHEDULE_MISSING")


async def test_clock_date_uses_calendar_timezone_instead_of_utc(context) -> None:
    # A synthetic +14 timezone makes this instant fall on the next local date.
    instant = datetime(2096, 6, 1, 10, 30, tzinfo=UTC)
    context.service._validate_local_work_date(instant, DAY, context.calendar.timezone)
    with pytest.raises(AppException) as wrong_date:
        context.service._validate_local_work_date(
            instant, instant.date(), context.calendar.timezone,
        )
    assert wrong_date.value.status_code == 422


@pytest.mark.parametrize("start,end", [
    (date(2096, 6, 3), DAY), (date(2096, 12, 31), date(2097, 1, 1)),
])
async def test_leave_date_ranges_remain_ordered_and_within_one_year(context, start, end) -> None:
    with pytest.raises(AppException) as invalid:
        await context.service.get_leave_units(context.employee, LeaveUnitsQuery(
            leave_type_id=context.leave_type.id, start_date=start, end_date=end,
        ))
    assert invalid.value.status_code == 422


async def test_synthetic_weekend_and_holiday_exclusions(context) -> None:
    # This arbitrary fixture is deliberately not a real company workweek.
    assert DAY.strftime("%a") == "Sat"
    context.session.add(HrHoliday(
        calendar_id=context.calendar.id, holiday_date=DAY + timedelta(days=1),
        name="Synthetic exclusion; not a real holiday", holiday_type="company",
    ))
    await context.session.flush()
    quote = LeaveUnitsQuery(
        leave_type_id=context.leave_type.id, start_date=DAY, end_date=DAY + timedelta(days=3),
    )
    assert await context.service.get_leave_units(context.employee, quote) == Decimal("2")
    half = LeaveUnitsQuery(
        leave_type_id=context.leave_type.id, start_date=DAY, end_date=DAY,
        is_half_day=True, half_day_period="morning",
    )
    assert await context.service.get_leave_units(context.employee, half) == Decimal("0.50")
    context.request.end_date = DAY + timedelta(days=1)
    context.request.days_requested = Decimal("2.00")
    context.request.scheduled_work_dates = [DAY, DAY + timedelta(days=1)]
    await context.session.flush()
    before = await effects(context)
    with pytest.raises(AppException) as changed:
        await context.service.decide_leave_request(
            context.request.id,
            LeaveRequestDecisionRequest(decision="approved", expected_revision=1),
            context.reviewer,
        )
    assert changed.value.error_code == "LEAVE_SCHEDULE_CHANGED"
    assert context.request.status == "submitted"
    assert await effects(context) == before
    context.email.assert_not_called()


async def test_ambiguous_assignments_block_quote_and_approval(context) -> None:
    context.session.add_all([
        HrShiftAssignment(
            employee_id=context.employee.id, calendar_id=context.calendar.id,
            shift_name=f"Synthetic overlapping shift {start}", effective_from=DAY,
            effective_to=None, start_time=time(start), end_time=time(start + 1),
        )
        for start in (8, 10)
    ])
    await context.session.flush()
    await assert_quote_and_approval_blocked(context, "LEAVE_SCHEDULE_AMBIGUOUS")


async def test_assignment_window_and_inclusive_overlap(context) -> None:
    payload = dict(
        employee_id=context.employee.id, calendar_id=context.calendar.id,
        shift_name="Synthetic assignment", effective_from=DAY, start_time=time(8), end_time=time(9),
    )
    with pytest.raises(AppException) as outside:
        await context.service.create_shift_assignment(
            ShiftAssignmentCreateRequest(**payload, effective_to=DAY + timedelta(days=7)),
            context.maker,
        )
    assert outside.value.status_code == 422
    assigned = await context.service.create_shift_assignment(
        ShiftAssignmentCreateRequest(**payload), context.maker,
    )
    assert assigned.effective_to == context.calendar.effective_to
    with pytest.raises(AppException) as overlap:
        await context.service.create_shift_assignment(
            ShiftAssignmentCreateRequest(**{**payload, "effective_from": assigned.effective_to}),
            context.maker,
        )
    assert overlap.value.status_code == 409


@pytest.mark.parametrize("timezone", ["unconfigured", "", "../UTC"])
async def test_calendar_input_rejects_unknown_timezone(timezone: str) -> None:
    with pytest.raises(ValidationError):
        WorkCalendarCreateRequest(
            code="SYNTHETIC-CFG08", name="Synthetic", work_days_json=["SUN"],
            standard_start_time=time(8), standard_end_time=time(9), daily_hours=Decimal("1"),
            effective_from=DAY, effective_to=DAY, timezone=timezone,
        )
