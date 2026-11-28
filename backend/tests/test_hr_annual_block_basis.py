"""CFG-04 synthetic boundary evidence, not approval of either company basis.

Database fixtures and simulated approval states roll back. No policy is activated
through the application, and assessment/rollover previews must remain read-only.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import case, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine
from app.models.hr import (
    HrEmployee,
    HrEmploymentHistory,
    HrHoliday,
    HrLeaveAccrual,
    HrLeaveLedger,
    HrLeavePolicy,
    HrLeaveRequest,
    HrLeaveRollover,
    HrLeaveType,
    HrWorkCalendar,
)
from app.models.user import User
from app.schemas.hr import GarrisonsAnnualLeaveRules, LeaveRolloverRequest, LeaveUnitsQuery
from app.services import hr_leave_rollover, hr_workforce_service
from app.services.hr_workforce_service import HrWorkforceService
from app.utils.exceptions import AppException
from app.utils.security import utc_now


def synthetic_rules(basis: str = "calendar_days") -> dict:
    return {
        "profile": "garrisons_annual_v1",
        "source_reference": "SYNTHETIC-CFG04/rev-1; not HR-approved company policy",
        "calendar_year_basis": "calendar_join_year",
        "service_start_rule": "current_continuous_employment_only",
        "rehire_rule": "current_period_only",
        "completed_month_rule": "clamp_from_original_start",
        "seven_day_block_basis": basis,
        "second_year_brackets": [
            dict(from_month=1, from_day=1, through_month=12, through_day=31, days="8.00"),
        ],
    }


@pytest.mark.parametrize("basis", [None, "", "working_days", "calendar", 7])
def test_no_implicit_basis_in_managed_rule_contract(basis: object) -> None:
    rules = synthetic_rules()
    if basis is None:
        del rules["seven_day_block_basis"]
    else:
        rules["seven_day_block_basis"] = basis
    with pytest.raises(ValidationError):
        GarrisonsAnnualLeaveRules.model_validate(rules)


@pytest.mark.parametrize("basis", ["calendar_days", "chargeable_workdays"])
def test_rule_contract_cannot_enable_a_closure_waiver(basis: str) -> None:
    rules = synthetic_rules(basis)
    assert GarrisonsAnnualLeaveRules.model_validate(rules).seven_day_block_basis == basis
    rules["closure_exception_authority"] = "SYNTHETIC; no approved authority"
    with pytest.raises(ValidationError):
        GarrisonsAnnualLeaveRules.model_validate(rules)


@dataclass
class BlockContext:
    session: AsyncSession
    employee: HrEmployee
    leave_type: HrLeaveType
    policy: HrLeavePolicy
    maker: User
    reviewer: User
    calendar: HrWorkCalendar


@pytest.fixture
async def block_context(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[BlockContext]:
    url = make_url(get_settings().database_url)
    assert url.host in {"127.0.0.1", "localhost"} and url.database and "test" in url.database, (
        "Use a dedicated local synthetic test database."
    )
    await engine.dispose()
    assert await check_database(), "The synthetic PostgreSQL database must be available."
    monkeypatch.setattr(hr_workforce_service, "business_today", lambda: date(2026, 1, 1))
    monkeypatch.setattr(hr_leave_rollover, "business_today", lambda: date(2026, 1, 1))
    employee_id = uuid4()
    try:
        async with AsyncSessionLocal() as session:
            try:
                maker, reviewer = [
                    User(
                        id=uuid4(), email=f"cfg04-{uuid4().hex}@example.test",
                        full_name="Synthetic CFG04 actor", role="hr_manager", is_active=True,
                    )
                    for _ in range(2)
                ]
                employee = HrEmployee(
                    id=employee_id, employee_code=f"CFG04-{uuid4().hex[:12]}",
                    first_name="Synthetic", last_name="Block", full_name="Synthetic CFG04 Block",
                    employment_status="active", employment_category="permanent",
                    join_date=date(2022, 1, 1),
                )
                leave_type = HrLeaveType(
                    id=uuid4(), code=f"CFG04-{uuid4().hex[:12]}", name="Synthetic CFG04 annual",
                    is_paid=True, is_active=True, allow_half_day=True,
                )
                calendar = HrWorkCalendar(
                    id=uuid4(), code=f"CFG04-{uuid4().hex[:12]}", name="Synthetic CFG04 calendar",
                    work_days_json=["MON", "TUE", "WED", "THU", "FRI"],
                    status="published", effective_from=date(2025, 1, 1),
                    effective_to=date(2025, 12, 31), timezone="Asia/Qatar",
                )
                session.add_all([maker, reviewer, employee, leave_type, calendar])
                await session.flush()
                employee.work_calendar_id = calendar.id
                # These cases exercise annual-block evidence with one known calendar.
                # Other integration modules may leave published company defaults.
                scope = HrWorkforceService._work_calendar_scope

                def isolated_scope(worker: HrEmployee):
                    if worker.id == employee_id:
                        assigned = HrWorkCalendar.id == calendar.id
                        return assigned, case((assigned, 0), else_=1)
                    return scope(worker)

                monkeypatch.setattr(
                    HrWorkforceService, "_work_calendar_scope", staticmethod(isolated_scope)
                )
                policy = HrLeavePolicy(
                    id=uuid4(), code=f"CFG04-{uuid4().hex[:12]}", name="Synthetic CFG04 policy",
                    leave_type_id=leave_type.id, annual_entitlement_days=Decimal("14.00"),
                    accrual_frequency="annual", prorate_by_calendar_day=False,
                    max_carry_forward_days=Decimal("0.00"), expire_excess_on_rollover=True,
                    allow_negative_balance=False, status="approved", is_active=True,
                    effective_from=date(2025, 1, 1), effective_to=date(2025, 12, 31),
                    created_by_id=maker.id, approved_by_id=reviewer.id, approved_at=utc_now(),
                    entitlement_rules=synthetic_rules(),
                )
                session.add_all([
                    policy,
                    HrEmploymentHistory(
                        employee_id=employee.id, change_type="created",
                        effective_date=date(2022, 1, 1),
                        new_snapshot={
                            "employment_status": "active", "employment_category": "permanent",
                        },
                        reason="Synthetic CFG04 verified employment", actor_user_id=maker.id,
                    ),
                    HrHoliday(
                        calendar_id=calendar.id, holiday_date=date(2025, 1, 8),
                        name="Synthetic CFG04 holiday",
                    ),
                    HrLeaveLedger(
                        employee_id=employee.id, leave_type_id=leave_type.id,
                        entry_type="opening_balance", days_delta=Decimal("14.00"), leave_year=2025,
                        reason="Synthetic CFG04 historical balance", actor_user_id=maker.id,
                    ),
                ])
                await session.flush()
                yield BlockContext(session, employee, leave_type, policy, maker, reviewer, calendar)
            finally:
                await session.rollback()
        async with AsyncSessionLocal() as session:
            assert await session.scalar(
                select(func.count()).select_from(HrEmployee).where(HrEmployee.id == employee_id)
            ) == 0
    finally:
        await engine.dispose()


async def add_request(
    context: BlockContext, start: date, end: date, *,
    half: Literal["morning", "afternoon"] | None = None, debit: bool = True,
) -> HrLeaveRequest:
    units, workdays = await HrWorkforceService(context.session)._calculate_leave_schedule(
        context.employee,
        LeaveUnitsQuery(
            leave_type_id=context.leave_type.id, start_date=start, end_date=end,
            is_half_day=half is not None, half_day_period=half,
        ),
        context.leave_type,
    )
    request = HrLeaveRequest(
        id=uuid4(), employee_id=context.employee.id, leave_type_id=context.leave_type.id,
        start_date=start, end_date=end, days_requested=units, scheduled_work_dates=workdays,
        is_half_day=half is not None, half_day_period=half, status="approved",
        requested_by_id=context.maker.id, decided_by_id=context.reviewer.id, decided_at=utc_now(),
    )
    context.session.add(request)
    await context.session.flush()
    if debit:
        context.session.add(HrLeaveLedger(
            employee_id=context.employee.id, leave_type_id=context.leave_type.id,
            leave_year=2025, entry_type="taken", days_delta=-units,
            reference_request_id=request.id, reason="Synthetic CFG04 approved debit",
            actor_user_id=context.reviewer.id,
        ))
        await context.session.flush()
    return request


async def assess(context: BlockContext, basis: str) -> str:
    context.policy.entitlement_rules = synthetic_rules(basis)
    await context.session.flush()
    ledger_before = list(await context.session.execute(
        select(HrLeaveLedger.id, HrLeaveLedger.entry_type, HrLeaveLedger.days_delta)
        .where(HrLeaveLedger.employee_id == context.employee.id).order_by(HrLeaveLedger.id)
    ))
    result = await HrWorkforceService(context.session)._annual_block_status(
        context.employee, context.leave_type.id, 2025, Decimal("0.00")
    )
    assert not context.session.new and not context.session.dirty and not context.session.deleted
    assert ledger_before == list(await context.session.execute(
        select(HrLeaveLedger.id, HrLeaveLedger.entry_type, HrLeaveLedger.days_delta)
        .where(HrLeaveLedger.employee_id == context.employee.id).order_by(HrLeaveLedger.id)
    ))
    for model in (HrLeaveAccrual, HrLeaveRollover):
        assert await context.session.scalar(
            select(func.count()).select_from(model).where(model.employee_id == context.employee.id)
        ) == 0
    return result


@pytest.mark.parametrize("basis", ["calendar_days", "chargeable_workdays"])
@pytest.mark.parametrize("later_start,later_end", [
    (date(2025, 2, 3), date(2025, 2, 11)),
    (date(2025, 1, 16), date(2025, 1, 24)),
])
async def test_later_evidenced_block_is_not_hidden_by_first_unverified_block(
    block_context: BlockContext, basis: str, later_start: date, later_end: date,
) -> None:
    await add_request(block_context, date(2025, 1, 6), date(2025, 1, 15), debit=False)
    await add_request(block_context, later_start, later_end)
    assert await assess(block_context, basis) == "taken"


@pytest.mark.parametrize("basis", ["calendar_days", "chargeable_workdays"])
async def test_consecutive_completed_requests_remain_taken_beside_a_scheduled_request(
    block_context: BlockContext, monkeypatch: pytest.MonkeyPatch, basis: str,
) -> None:
    await add_request(block_context, date(2025, 1, 6), date(2025, 1, 12))
    await add_request(block_context, date(2025, 1, 13), date(2025, 1, 15))
    await add_request(block_context, date(2025, 1, 16), date(2025, 1, 17))
    monkeypatch.setattr(hr_workforce_service, "business_today", lambda: date(2025, 1, 16))
    assert await assess(block_context, basis) == "taken"


@pytest.mark.parametrize("basis", ["calendar_days", "chargeable_workdays"])
@pytest.mark.parametrize("mismatch", ["employee", "type", "year", "amount"])
async def test_taken_block_requires_the_matching_employee_type_year_and_exact_debit(
    block_context: BlockContext, basis: str, mismatch: str,
) -> None:
    request = await add_request(block_context, date(2025, 1, 6), date(2025, 1, 15))
    debit = await block_context.session.scalar(
        select(HrLeaveLedger).where(HrLeaveLedger.reference_request_id == request.id)
    )
    assert debit is not None
    if mismatch == "employee":
        foreign = HrEmployee(
            id=uuid4(), employee_code=f"CFG04-{uuid4().hex[:12]}",
            first_name="Synthetic", last_name="Foreign", full_name="Synthetic CFG04 Foreign",
            employment_status="active", employment_category="permanent", join_date=date(2022, 1, 1),
        )
        block_context.session.add(foreign)
        await block_context.session.flush()
        debit.employee_id = foreign.id
    elif mismatch == "type":
        other_type = HrLeaveType(
            id=uuid4(), code=f"CFG04-{uuid4().hex[:12]}", name="Synthetic CFG04 other type",
        )
        block_context.session.add(other_type)
        await block_context.session.flush()
        debit.leave_type_id = other_type.id
    elif mismatch == "year":
        debit.leave_year = 2024
    else:
        debit.days_delta = Decimal("-6.50")
    await block_context.session.flush()
    assert await assess(block_context, basis) == "unverified"


@pytest.mark.parametrize("basis", [None, "working_days"])
async def test_missing_or_unknown_stored_basis_stays_unverified(
    block_context: BlockContext, basis: str | None,
) -> None:
    rules = synthetic_rules()
    if basis is None:
        del rules["seven_day_block_basis"]
    else:
        rules["seven_day_block_basis"] = basis
    block_context.policy.entitlement_rules = rules
    await block_context.session.flush()
    assert await HrWorkforceService(block_context.session)._annual_block_status(
        block_context.employee, block_context.leave_type.id, 2025, Decimal("14.00")
    ) == "unverified"


@pytest.mark.parametrize(
    "intervals,calendar_status,workday_status",
    [
        pytest.param([(6, 12, None)], "taken", "outstanding", id="seven-calendar-four-workdays"),
        pytest.param([(6, 14, None)], "taken", "outstanding", id="nine-calendar-six-workdays"),
        pytest.param([(6, 15, None)], "taken", "taken", id="seven-workdays-with-holiday"),
        pytest.param([(6, 11, None)], "outstanding", "outstanding", id="six-calendar-days"),
        pytest.param([(6, 8, None), (9, 12, None)], "taken", "outstanding", id="adjacent-requests"),
        pytest.param([(9, 10, None), (13, 17, None)], "outstanding", "taken", id="weekend-gap"),
        pytest.param([(2, 7, None), (9, 13, None)], "outstanding", "taken", id="holiday-gap"),
        pytest.param([(2, 7, None), (10, 15, None)],
                     "outstanding", "outstanding", id="workday-gap"),
        pytest.param([(6, 6, None)], "outstanding", "outstanding", id="one-day-valid-request"),
        pytest.param([(6, 6, "morning")], "outstanding", "outstanding", id="half-day-morning"),
        pytest.param([(6, 6, "afternoon")], "outstanding", "outstanding", id="half-day-afternoon"),
        pytest.param([(6, 10, None), (13, 13, "morning"), (14, 16, None)],
                     "outstanding", "outstanding", id="half-day-breaks-full-day-continuity"),
    ],
)
async def test_calendar_and_workday_boundaries_use_their_own_units(
    block_context: BlockContext,
    intervals: list[tuple[int, int, Literal["morning", "afternoon"] | None]],
    calendar_status: str, workday_status: str,
) -> None:
    for start, end, half in intervals:
        await add_request(block_context, date(2025, 1, start), date(2025, 1, end), half=half)
    assert await assess(block_context, "calendar_days") == calendar_status
    assert await assess(block_context, "chargeable_workdays") == workday_status


@pytest.mark.parametrize("basis", ["calendar_days", "chargeable_workdays"])
@pytest.mark.parametrize("today,status", [
    (date(2025, 1, 5), "scheduled"), (date(2025, 1, 15), "scheduled"),
    (date(2025, 1, 16), "taken"),
])
async def test_scheduled_block_is_taken_only_after_its_inclusive_end(
    block_context: BlockContext, monkeypatch: pytest.MonkeyPatch,
    basis: str, today: date, status: str,
) -> None:
    await add_request(block_context, date(2025, 1, 6), date(2025, 1, 15))
    monkeypatch.setattr(hr_workforce_service, "business_today", lambda: today)
    assert await assess(block_context, basis) == status


@pytest.mark.parametrize("missing", ["dates", "gap_calendar", "debit"])
async def test_workday_evidence_gaps_fail_closed(block_context: BlockContext, missing: str) -> None:
    first = await add_request(block_context, date(2025, 1, 9), date(2025, 1, 10))
    await add_request(block_context, date(2025, 1, 13), date(2025, 1, 17), debit=missing != "debit")
    if missing == "dates":
        first.scheduled_work_dates = None
    elif missing == "gap_calendar":
        block_context.calendar.effective_from = date(2025, 1, 13)
    await block_context.session.flush()
    assert await assess(block_context, "chargeable_workdays") == "unverified"


@pytest.mark.parametrize("basis", ["calendar_days", "chargeable_workdays"])
async def test_rollover_uses_the_same_basis_without_waiving_an_unmet_block(
    block_context: BlockContext, basis: str,
) -> None:
    request = await add_request(block_context, date(2025, 1, 6), date(2025, 1, 12))
    assert request.days_requested == Decimal("4.00")
    assert request.scheduled_work_dates == [
        date(2025, 1, 6), date(2025, 1, 7), date(2025, 1, 9), date(2025, 1, 10),
    ]
    expected = "taken" if basis == "calendar_days" else "outstanding"
    assert await assess(block_context, basis) == expected
    payload = LeaveRolloverRequest(
        employee_id=block_context.employee.id, leave_type_id=block_context.leave_type.id,
        source_year=2025,
    )
    if basis == "calendar_days":
        preview = await hr_leave_rollover.process_leave_rollover(
            block_context.session, payload, block_context.reviewer,
        )
        assert (preview.carried_days, preview.expired_days) == (Decimal("0.00"), Decimal("10.00"))
        assert preview.receipt_id is None and preview.digest
    else:
        with pytest.raises(AppException) as blocked:
            await hr_leave_rollover.process_leave_rollover(
                block_context.session, payload, block_context.reviewer,
            )
        assert (blocked.value.status_code, blocked.value.error_code) == (
            409, "LEAVE_ANNUAL_BLOCK_REQUIRED",
        )
    assert await assess(block_context, basis) == expected


async def test_pending_foreign_and_other_year_requests_do_not_satisfy_block(
    block_context: BlockContext,
) -> None:
    request = await add_request(block_context, date(2025, 1, 6), date(2025, 1, 15))
    for field, value in [
        ("status", "submitted"), ("status", "rejected"),
        ("start_date", date(2024, 12, 31)), ("end_date", date(2026, 1, 1)),
    ]:
        original = getattr(request, field)
        setattr(request, field, value)
        await block_context.session.flush()
        for basis in ("calendar_days", "chargeable_workdays"):
            assert await assess(block_context, basis) == "outstanding"
        setattr(request, field, original)
    # A different employee's approved leave and debit cannot satisfy this employee.
    foreign = HrEmployee(
        id=uuid4(), employee_code=f"CFG04-{uuid4().hex[:12]}",
        first_name="Synthetic", last_name="Foreign", full_name="Synthetic CFG04 Foreign",
        employment_status="active", employment_category="permanent", join_date=date(2022, 1, 1),
    )
    block_context.session.add(foreign)
    request.employee_id = foreign.id
    await block_context.session.flush()
    for basis in ("calendar_days", "chargeable_workdays"):
        assert await assess(block_context, basis) == "outstanding"
