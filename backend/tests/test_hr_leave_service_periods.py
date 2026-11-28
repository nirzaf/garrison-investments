"""CFG-03 synthetic convention evidence; these fixtures are not HR approval."""

from collections.abc import AsyncIterator, Iterator
from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine
from app.models.hr import (
    HrEmployee,
    HrEmploymentHistory,
    HrEmploymentPeriod,
    HrLeaveAccrual,
    HrLeaveLedger,
    HrLeavePolicy,
    HrLeaveType,
    HrOffboardingCase,
)
from app.models.user import User
from app.schemas.hr import (
    GarrisonsAnnualLeaveRules,
    GarrisonsCasualLeaveRules,
    LeaveAccrualRequest,
    LeaveEntitlementBaselineRequest,
)
from app.services import hr_leave_accrual, hr_workforce_service
from app.utils.exceptions import AppException

CURRENT_START = date(2026, 7, 15)
TODAY = date(2026, 8, 15)
PRIOR_START = date(2024, 1, 31)
PRIOR_END = date(2025, 12, 31)


@pytest.fixture
def read_only_session() -> Iterator[AsyncMock]:
    session = AsyncMock(spec_set=AsyncSession)
    session.scalars.return_value = []
    session.execute.return_value = []
    yield session
    session.add.assert_not_called()
    session.add_all.assert_not_called()
    session.flush.assert_not_awaited()
    session.commit.assert_not_awaited()
    session.delete.assert_not_awaited()


def synthetic_employee(join_date: date | None = CURRENT_START) -> HrEmployee:
    return HrEmployee(
        id=uuid4(), join_date=join_date, employment_status="active",
        employment_category="permanent", record_revision=1,
    )


def synthetic_periods(
    employee: HrEmployee, specs: list[tuple[date | None, date | None]]
) -> list[HrEmploymentPeriod]:
    return [
        HrEmploymentPeriod(id=uuid4(), employee_id=employee.id, started_on=start, ended_on=end)
        for start, end in specs
    ]


def synthetic_policy(profile: str) -> HrLeavePolicy:
    rules: dict = {
        "profile": profile,
        "source_reference": "SYNTHETIC-CFG03/rev-1; not approved company policy",
        "calendar_year_basis": "calendar_join_year",
        "service_start_rule": "current_continuous_employment_only",
        "rehire_rule": "current_period_only",
        "completed_month_rule": "clamp_from_original_start",
    }
    if profile == "garrisons_annual_v1":
        rules.update({
            "seven_day_block_basis": "calendar_days",
            "second_year_brackets": [
                dict(from_month=1, from_day=1, through_month=12, through_day=31, days="8.50")
            ],
        })
    return HrLeavePolicy(
        id=uuid4(), leave_type_id=uuid4(), entitlement_rules=rules,
        annual_entitlement_days=Decimal("14.00" if profile == "garrisons_annual_v1" else "7.00"),
        accrual_frequency="annual" if profile == "garrisons_annual_v1" else "monthly",
        prorate_by_calendar_day=False, max_carry_forward_days=Decimal("0.00"),
        expire_excess_on_rollover=True, allow_negative_balance=False,
    )


@pytest.mark.parametrize(
    "periods,join_date",
    [
        pytest.param([], None, id="no-verified-start"),
        pytest.param([(None, None)], CURRENT_START, id="open-start-missing"),
        pytest.param([(CURRENT_START, None)], None, id="profile-start-missing"),
        pytest.param([(PRIOR_START, None)], CURRENT_START, id="profile-period-mismatch"),
        pytest.param([(CURRENT_START, None)] * 2, CURRENT_START, id="two-open-periods"),
        pytest.param([(PRIOR_START, PRIOR_END)], CURRENT_START, id="no-open-period"),
        pytest.param(
            [(None, PRIOR_END), (CURRENT_START, None)], CURRENT_START,
            id="unknown-prior-start",
        ),
        pytest.param(
            [(PRIOR_START, CURRENT_START), (CURRENT_START, None)], CURRENT_START,
            id="rehire-on-prior-last-day",
        ),
        pytest.param(
            [(PRIOR_START, date(2026, 7, 16)), (CURRENT_START, None)], CURRENT_START,
            id="overlapping-current-period",
        ),
        pytest.param(
            [(PRIOR_START, PRIOR_END), (date(2025, 6, 1), date(2026, 6, 30)),
             (CURRENT_START, None)], CURRENT_START, id="overlapping-prior-periods",
        ),
        pytest.param(
            [(PRIOR_START, date(2023, 12, 31)), (CURRENT_START, None)], CURRENT_START,
            id="reversed-prior-period",
        ),
    ],
)
async def test_ambiguous_employment_history_stays_unresolved(
    read_only_session: AsyncMock, monkeypatch: pytest.MonkeyPatch,
    periods: list[tuple[date | None, date | None]], join_date: date | None,
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: TODAY)
    employee = synthetic_employee(join_date)
    read_only_session.scalars.return_value = synthetic_periods(employee, periods)

    with pytest.raises(AppException) as failure:
        await hr_leave_accrual._managed_service_start(read_only_session, employee)
    assert failure.value.status_code == 409
    assert failure.value.error_code == "LEAVE_ACCRUAL_EMPLOYMENT_PERIOD"


@pytest.mark.parametrize(
    "periods",
    [
        pytest.param([], id="first-employment-profile-start"),
        pytest.param([(CURRENT_START, None)], id="one-current-period"),
        pytest.param([(PRIOR_START, PRIOR_END), (CURRENT_START, None)], id="rehire-with-gap"),
        pytest.param(
            [(PRIOR_START, date(2026, 7, 14)), (CURRENT_START, None)],
            id="rehire-day-after-last-working-day",
        ),
        pytest.param(
            [(PRIOR_START, PRIOR_START), (CURRENT_START, None)], id="one-day-prior-period",
        ),
    ],
)
async def test_verified_current_start_never_combines_prior_service(
    read_only_session: AsyncMock, monkeypatch: pytest.MonkeyPatch,
    periods: list[tuple[date | None, date | None]],
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: TODAY)
    employee = synthetic_employee()
    read_only_session.scalars.return_value = synthetic_periods(employee, periods)
    assert await hr_leave_accrual._managed_service_start(
        read_only_session, employee
    ) == CURRENT_START


@pytest.mark.parametrize(
    "as_of,status,termination,allowed",
    [
        (date(2026, 7, 14), "active", None, False),
        (CURRENT_START, "active", None, True),
        (TODAY, "active", date(2026, 8, 16), True),
        (TODAY, "active", TODAY, False),
        (TODAY, "active", date(2026, 8, 14), False),
        (TODAY, "on_probation", None, True),
        (TODAY, "on_leave", None, True),
        (TODAY, "onboarding", None, False),
        (TODAY, "terminated", None, False),
        (TODAY, "resigned", None, False),
    ],
)
async def test_current_start_and_termination_boundaries(
    read_only_session: AsyncMock, monkeypatch: pytest.MonkeyPatch,
    as_of: date, status: str, termination: date | None, allowed: bool,
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: as_of)
    employee = synthetic_employee()
    employee.employment_status = status
    employee.termination_date = termination
    read_only_session.scalars.return_value = synthetic_periods(employee, [(CURRENT_START, None)])
    if allowed:
        assert await hr_leave_accrual._managed_service_start(
            read_only_session, employee
        ) == CURRENT_START
    else:
        with pytest.raises(AppException) as failure:
            await hr_leave_accrual._managed_service_start(read_only_session, employee)
        assert failure.value.error_code == "LEAVE_ACCRUAL_EMPLOYMENT_PERIOD"


@pytest.mark.parametrize(
    "start,offset,expected",
    [
        (date(2025, 1, 31), 1, date(2025, 2, 28)),
        (date(2025, 1, 31), 2, date(2025, 3, 31)),
        (date(2024, 1, 31), 1, date(2024, 2, 29)),
        (date(2024, 1, 31), 2, date(2024, 3, 31)),
        (date(2024, 2, 29), 1, date(2024, 3, 29)),
        (date(2024, 2, 29), 12, date(2025, 2, 28)),
        (date(2024, 2, 29), 13, date(2025, 3, 29)),
        (CURRENT_START, 1, date(2026, 8, 15)),
        (CURRENT_START, 2, date(2026, 9, 15)),
    ],
)
def test_completed_month_clamps_from_original_start(
    start: date, offset: int, expected: date,
) -> None:
    assert hr_leave_accrual._add_service_month(start, offset) == expected


@pytest.mark.parametrize("rehired", [False, True])
@pytest.mark.parametrize(
    "profile,as_of,month,days,due",
    [
        ("garrisons_annual_v1", TODAY, None, "0.00", date(2026, 1, 1)),
        ("garrisons_casual_v1", CURRENT_START, 7, "0.00", None),
        ("garrisons_casual_v1", date(2026, 8, 14), 8, "0.00", TODAY),
        ("garrisons_casual_v1", TODAY, 8, "0.50", TODAY),
        ("garrisons_casual_v1", date(2026, 9, 15), 9, "0.50", date(2026, 9, 15)),
    ],
)
async def test_midyear_hire_and_rehire_reset_managed_credits(
    read_only_session: AsyncMock, monkeypatch: pytest.MonkeyPatch, rehired: bool,
    profile: str, as_of: date, month: int | None, days: str, due: date | None,
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: as_of)
    employee = synthetic_employee()
    periods = [(PRIOR_START, PRIOR_END)] if rehired else []
    read_only_session.scalars.return_value = synthetic_periods(
        employee, [*periods, (CURRENT_START, None)]
    )
    policy = synthetic_policy(profile)
    hr_leave_accrual._validate_managed_policy(policy)
    payload = LeaveAccrualRequest(
        employee_id=employee.id, leave_type_id=policy.leave_type_id, year=2026, month=month,
    )
    start, end = hr_leave_accrual._period(payload)

    quote, digest = await hr_leave_accrual._plan_managed_leave_accrual(
        read_only_session, payload, employee, policy, None, start, end
    )

    assert quote.service_year_band == 1
    assert quote.days == Decimal(days)
    assert quote.due_date == due
    assert quote.outcome == ("preview" if days == "0.50" else "not_due")
    assert bool(digest) == (days == "0.50")
    assert quote.ledger_entry_id is None


@pytest.mark.parametrize("profile", ["garrisons_annual_v1", "garrisons_casual_v1"])
@pytest.mark.parametrize(
    "rule,unsupported",
    [("service_start_rule", "original_join_date"), ("rehire_rule", "combine_periods"),
     ("completed_month_rule", "clamp_from_previous_month")],
)
@pytest.mark.parametrize("omitted", [False, True])
def test_v1_service_conventions_require_explicit_versioned_rules(
    profile: str, rule: str, unsupported: str, omitted: bool,
) -> None:
    policy = synthetic_policy(profile)
    assert policy.entitlement_rules is not None
    if omitted:
        policy.entitlement_rules.pop(rule)
    else:
        policy.entitlement_rules[rule] = unsupported
    schema = GarrisonsAnnualLeaveRules if profile == "garrisons_annual_v1" else (
        GarrisonsCasualLeaveRules
    )
    with pytest.raises(ValidationError) as invalid:
        schema.model_validate(policy.entitlement_rules)
    assert invalid.value.errors()[0]["loc"] == (rule,)
    with pytest.raises(AppException) as incomplete:
        hr_leave_accrual._validate_managed_policy(policy)
    assert incomplete.value.error_code == "LEAVE_POLICY_CONFIGURATION_INCOMPLETE"


@pytest.fixture
async def synthetic_database() -> AsyncIterator[None]:
    url = make_url(get_settings().database_url)
    assert url.host in {"127.0.0.1", "localhost"} and url.database and "test" in url.database, (
        "Use a dedicated local synthetic test database."
    )
    await engine.dispose()
    assert await check_database(), "The synthetic PostgreSQL database must be available."
    try:
        yield
    finally:
        await engine.dispose()


@pytest.mark.parametrize(
    "prior_start,prior_end,profile_start,valid",
    [
        pytest.param(PRIOR_START, PRIOR_END, CURRENT_START, True, id="verified-rehire"),
        pytest.param(
            PRIOR_START, date(2026, 7, 14), CURRENT_START, True, id="next-day-rehire",
        ),
        pytest.param(PRIOR_START, CURRENT_START, CURRENT_START, False, id="same-day-rehire"),
        pytest.param(
            PRIOR_START, date(2026, 7, 16), CURRENT_START, False, id="overlap",
        ),
        pytest.param(None, PRIOR_END, CURRENT_START, False, id="unresolved-prior-start"),
        pytest.param(PRIOR_START, PRIOR_END, PRIOR_START, False, id="inconsistent-profile"),
        pytest.param(PRIOR_START, PRIOR_END, None, False, id="missing-profile-start"),
    ],
)
async def test_recorded_period_and_category_history_in_postgresql(
    synthetic_database: None, monkeypatch: pytest.MonkeyPatch,
    prior_start: date | None, prior_end: date, profile_start: date | None, valid: bool,
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: TODAY)
    async with AsyncSessionLocal() as session:
        # All fixture rows, including simulated policy approvals, roll back.
        try:
            employee = synthetic_employee(profile_start)
            employee.employee_code = f"CFG03-{uuid4().hex[:12]}"
            employee.first_name = "Synthetic"
            employee.last_name = "Service period"
            employee.full_name = "Synthetic CFG03 service period"
            session.add(employee)
            await session.flush()
            separation = HrOffboardingCase(
                id=uuid4(), employee_id=employee.id, separation_type="resignation",
                last_working_date=prior_end, status="completed", rehire_eligible=True,
            )
            session.add(separation)
            await session.flush()
            prior, current = synthetic_periods(
                employee, [(prior_start, prior_end), (CURRENT_START, None)]
            )
            prior.separation_case_id = separation.id
            # Insert in reverse chronological order to exercise the actual SQL ordering.
            session.add_all([current, prior])
            for day, status, category in [
                (PRIOR_START, "active", "contract"),
                (prior_end, "terminated", "contract"),
                (CURRENT_START, "active", "permanent"),
                (date(2026, 9, 1), "active", "contract"),
            ]:
                session.add(HrEmploymentHistory(
                    employee_id=employee.id, change_type="synthetic_cfg03", effective_date=day,
                    new_snapshot={"employment_status": status, "employment_category": category},
                ))
            await session.flush()
            policy = synthetic_policy("garrisons_casual_v1")
            payload = LeaveAccrualRequest(
                employee_id=employee.id, leave_type_id=policy.leave_type_id, year=2026, month=8,
            )
            start, end = hr_leave_accrual._period(payload)
            if valid:
                assert await hr_leave_accrual._managed_service_start(
                    session, employee
                ) == CURRENT_START
                for day, expected in [
                    (PRIOR_START, "contract"), (CURRENT_START, "permanent"),
                    (TODAY, "permanent"), (date(2026, 9, 1), "contract"),
                ]:
                    assert await hr_leave_accrual._managed_category_at(
                        session, employee, day
                    ) == expected
                with pytest.raises(AppException) as separated:
                    await hr_leave_accrual._managed_category_at(session, employee, prior_end)
                assert separated.value.error_code == "LEAVE_ACCRUAL_EMPLOYMENT_PERIOD"
                quote, digest = await hr_leave_accrual._plan_managed_leave_accrual(
                    session, payload, employee, policy, None, start, end
                )
                assert quote.service_year_band == 1
                assert quote.days == Decimal("0.50")
                assert quote.due_date == TODAY
                assert quote.outcome == "preview" and digest
                for profile, month in [("garrisons_annual_v1", None),
                                       ("garrisons_casual_v1", 7)]:
                    reset_policy = synthetic_policy(profile)
                    reset_payload = LeaveAccrualRequest(
                        employee_id=employee.id, leave_type_id=reset_policy.leave_type_id,
                        year=2026, month=month,
                    )
                    reset_start, reset_end = hr_leave_accrual._period(reset_payload)
                    reset_quote, reset_digest = await hr_leave_accrual._plan_managed_leave_accrual(
                        session, reset_payload, employee, reset_policy, None, reset_start, reset_end
                    )
                    assert reset_quote.service_year_band == 1
                    assert reset_quote.days == Decimal("0.00")
                    assert reset_quote.outcome == "not_due" and reset_digest is None

                maker, reviewer = [
                    User(
                        id=uuid4(), full_name="Synthetic CFG03 reviewer",
                        email=f"cfg03-{uuid4().hex}@example.test", role="hr_manager",
                    ) for _ in range(2)
                ]
                session.add_all([maker, reviewer])
                await session.flush()
                annual = synthetic_policy("garrisons_annual_v1")
                leave_type = HrLeaveType(
                    id=annual.leave_type_id, code=f"CFG03-{uuid4().hex[:12]}",
                    name="Synthetic CFG03 annual", is_paid=True, is_active=True,
                    policy_required=True,
                )
                session.add(leave_type)
                await session.flush()
                annual.code = f"CFG03-{uuid4().hex[:12]}"
                annual.name = "Synthetic CFG03 approved-state fixture"
                annual.employment_category = "permanent"
                annual.effective_from = date(2026, 1, 1)
                annual.effective_to = date(2026, 12, 31)
                annual.status = "approved"
                annual.is_active = True
                annual.created_by_id = maker.id
                annual.approved_by_id = reviewer.id
                annual.approved_at = datetime(2026, 8, 15, tzinfo=UTC)
                session.add(annual)
                await session.flush()
                monkeypatch.setattr(hr_workforce_service, "business_today", lambda: TODAY)
                service = hr_workforce_service.HrWorkforceService(session)
                entitlement = await service._managed_leave_entitlement(
                    employee, annual.leave_type_id, 2026
                )
                block = await service._annual_block_status(
                    employee, annual.leave_type_id, 2026, Decimal("0.00")
                )
                with pytest.raises(AppException) as unnecessary_baseline:
                    await service._plan_leave_entitlement_baseline(
                        LeaveEntitlementBaselineRequest(
                            employee_id=employee.id, leave_type_id=annual.leave_type_id,
                            year=2026, as_of_date=TODAY, verified_balance=Decimal("0.00"),
                            supporting_reference="SYNTHETIC-CFG03; not HR evidence",
                        ), maker, lock=False,
                    )
                assert (entitlement, block, unnecessary_baseline.value.error_code) == (
                    ("configured", Decimal("0.00")), "not_applicable",
                    "LEAVE_ENTITLEMENT_BASELINE_NOT_REQUIRED",
                )
            else:
                with pytest.raises(AppException) as unresolved:
                    await hr_leave_accrual._plan_managed_leave_accrual(
                        session, payload, employee, policy, None, start, end
                    )
                assert unresolved.value.status_code == 409
                assert unresolved.value.error_code == "LEAVE_ACCRUAL_EMPLOYMENT_PERIOD"
                assert await hr_workforce_service.HrWorkforceService(
                    session
                )._managed_leave_entitlement(
                    employee, policy.leave_type_id, 2026
                ) == ("unverified", None)
            for model in (HrLeaveAccrual, HrLeaveLedger):
                assert await session.scalar(
                    select(func.count()).select_from(model).where(model.employee_id == employee.id)
                ) == 0
        finally:
            await session.rollback()
