"""CFG-02 convention evidence only; synthetic values are not HR policy approval.

These tests use an in-memory session double and never post leave entries.
"""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hr import HrEmployee, HrLeaveAccrual, HrLeavePolicy
from app.schemas.hr import (
    GarrisonsAnnualLeaveRules,
    GarrisonsCasualLeaveRules,
    LeaveAccrualRequest,
)
from app.services import hr_leave_accrual
from app.utils.exceptions import AppException


@pytest.fixture
def read_only_session() -> Iterator[AsyncMock]:
    session = AsyncMock(spec_set=AsyncSession)
    session.scalars.return_value = []
    session.execute.return_value = []
    yield session
    session.add.assert_not_called()
    session.add_all.assert_not_called()
    session.delete.assert_not_awaited()
    session.flush.assert_not_awaited()
    session.commit.assert_not_awaited()


def synthetic_policy(profile: str) -> HrLeavePolicy:
    rules: dict = {
        "profile": profile,
        "source_reference": "SYNTHETIC-CFG02/rev-1; test only, not HR-approved evidence",
        "calendar_year_basis": "calendar_join_year",
        "service_start_rule": "current_continuous_employment_only",
        "rehire_rule": "current_period_only",
        "completed_month_rule": "clamp_from_original_start",
    }
    validated: GarrisonsAnnualLeaveRules | GarrisonsCasualLeaveRules
    if profile == "garrisons_annual_v1":
        rules.update({
            "seven_day_block_basis": "calendar_days",
            "second_year_brackets": [
                dict(from_month=1, from_day=1, through_month=11, through_day=30, days="8.50"),
                dict(from_month=12, from_day=1, through_month=12, through_day=31, days="4.25"),
            ],
        })
        validated = GarrisonsAnnualLeaveRules.model_validate(rules)
        entitlement, frequency = Decimal("14.00"), "annual"
    else:
        validated = GarrisonsCasualLeaveRules.model_validate(rules)
        entitlement, frequency = Decimal("7.00"), "monthly"
    policy = HrLeavePolicy(
        id=uuid4(),
        leave_type_id=uuid4(),
        annual_entitlement_days=entitlement,
        accrual_frequency=frequency,
        prorate_by_calendar_day=False,
        max_carry_forward_days=Decimal("0.00"),
        expire_excess_on_rollover=True,
        allow_negative_balance=False,
        entitlement_rules=validated.model_dump(mode="json"),
    )
    hr_leave_accrual._validate_managed_policy(policy)
    return policy


def synthetic_employee(service_start: date) -> HrEmployee:
    return HrEmployee(
        id=uuid4(),
        join_date=service_start,
        employment_status="active",
        employment_category="permanent",
        record_revision=1,
    )


@pytest.mark.parametrize(
    "service_start,as_of,days,band",
    [
        (date(2025, 1, 31), date(2025, 12, 31), "0.00", 1),
        (date(2025, 1, 31), date(2026, 1, 1), "8.50", 2),
        (date(2025, 1, 31), date(2026, 1, 30), "8.50", 2),
        (date(2025, 1, 31), date(2026, 1, 31), "8.50", 2),
        (date(2025, 1, 31), date(2026, 12, 31), "8.50", 2),
        (date(2025, 1, 31), date(2027, 1, 1), "14.00", 3),
        (date(2025, 12, 31), date(2025, 12, 31), "0.00", 1),
        (date(2025, 12, 31), date(2026, 1, 1), "4.25", 2),
        (date(2025, 12, 31), date(2026, 12, 30), "4.25", 2),
        (date(2025, 12, 31), date(2026, 12, 31), "4.25", 2),
        (date(2025, 12, 31), date(2027, 1, 1), "14.00", 3),
        (date(2025, 1, 1), date(2026, 1, 1), "8.50", 2),
        (date(2024, 2, 29), date(2025, 1, 1), "8.50", 2),
    ],
)
async def test_annual_calendar_year_boundary_precedes_completed_anniversary(
    read_only_session: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
    service_start: date,
    as_of: date,
    days: str,
    band: int,
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: as_of)
    employee = synthetic_employee(service_start)
    policy = synthetic_policy("garrisons_annual_v1")
    payload = LeaveAccrualRequest(
        employee_id=employee.id, leave_type_id=policy.leave_type_id, year=as_of.year
    )
    start, end = hr_leave_accrual._period(payload)

    quote, digest = await hr_leave_accrual._plan_managed_leave_accrual(
        read_only_session, payload, employee, policy, None, start, end
    )

    assert (quote.period_start, quote.period_end) == (
        date(as_of.year, 1, 1), date(as_of.year, 12, 31)
    )
    assert quote.service_year_band == band
    assert quote.days == Decimal(days)
    assert quote.due_date == date(as_of.year, 1, 1)
    assert quote.outcome == ("not_due" if band == 1 else "preview")
    assert quote.digest == digest
    assert bool(digest) == (band >= 2)
    assert quote.ledger_entry_id is None
    assert hr_leave_accrual._possible_managed_due_dates(policy, service_start, as_of.year) == (
        set() if band == 1 else {date(as_of.year, 1, 1)}
    )


@pytest.mark.parametrize(
    "service_start,as_of,month,days,due,band",
    [
        (date(2025, 1, 31), date(2025, 1, 31), 1, "0.00", None, 1),
        (date(2025, 1, 31), date(2025, 2, 27), 2, "0.00", date(2025, 2, 28), 1),
        (date(2025, 1, 31), date(2025, 2, 28), 2, "0.50", date(2025, 2, 28), 1),
        (date(2025, 1, 31), date(2025, 3, 30), 3, "0.00", date(2025, 3, 31), 1),
        (date(2025, 1, 31), date(2025, 3, 31), 3, "0.50", date(2025, 3, 31), 1),
        (date(2025, 1, 31), date(2025, 12, 31), 12, "0.50", date(2025, 12, 31), 1),
        (date(2025, 1, 31), date(2026, 1, 1), None, "7.00", date(2026, 1, 1), 2),
        (date(2025, 1, 31), date(2026, 1, 31), 1, "0.00", None, 2),
        (date(2025, 12, 31), date(2025, 12, 31), 12, "0.00", None, 1),
        (date(2025, 12, 31), date(2026, 1, 1), None, "7.00", date(2026, 1, 1), 2),
        (date(2025, 12, 31), date(2026, 1, 31), 1, "0.00", None, 2),
        (date(2025, 12, 31), date(2026, 12, 31), None, "7.00", date(2026, 1, 1), 2),
        (date(2025, 12, 31), date(2027, 1, 1), None, "7.00", date(2027, 1, 1), 3),
        (date(2024, 1, 31), date(2024, 2, 28), 2, "0.00", date(2024, 2, 29), 1),
        (date(2024, 1, 31), date(2024, 2, 29), 2, "0.50", date(2024, 2, 29), 1),
        (date(2024, 2, 29), date(2024, 3, 28), 3, "0.00", date(2024, 3, 29), 1),
        (date(2024, 2, 29), date(2024, 3, 29), 3, "0.50", date(2024, 3, 29), 1),
        (date(2024, 2, 29), date(2025, 1, 1), None, "7.00", date(2025, 1, 1), 2),
    ],
)
async def test_casual_calendar_year_boundary_preserves_completed_month_due_dates(
    read_only_session: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
    service_start: date,
    as_of: date,
    month: int | None,
    days: str,
    due: date | None,
    band: int,
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: as_of)
    employee = synthetic_employee(service_start)
    policy = synthetic_policy("garrisons_casual_v1")
    payload = LeaveAccrualRequest(
        employee_id=employee.id,
        leave_type_id=policy.leave_type_id,
        year=as_of.year,
        month=month,
    )
    start, end = hr_leave_accrual._period(payload)

    quote, digest = await hr_leave_accrual._plan_managed_leave_accrual(
        read_only_session, payload, employee, policy, None, start, end
    )

    assert quote.service_year_band == band
    assert quote.days == Decimal(days)
    assert quote.due_date == due
    assert quote.outcome == ("preview" if Decimal(days) > 0 else "not_due")
    assert quote.digest == digest
    assert bool(digest) == (Decimal(days) > 0)
    assert quote.ledger_entry_id is None
    if due is not None:
        assert due in hr_leave_accrual._possible_managed_due_dates(
            policy, service_start, as_of.year
        )


@pytest.mark.parametrize("profile", ["garrisons_annual_v1", "garrisons_casual_v1"])
@pytest.mark.parametrize("basis", [None, "anniversary_year"])
def test_v1_year_basis_cannot_be_omitted_or_relabelled(profile: str, basis: str | None) -> None:
    policy = synthetic_policy(profile)
    assert policy.entitlement_rules is not None
    rules = dict(policy.entitlement_rules)
    if basis is None:
        rules.pop("calendar_year_basis")
    else:
        rules["calendar_year_basis"] = basis
    schema = GarrisonsAnnualLeaveRules if profile == "garrisons_annual_v1" else (
        GarrisonsCasualLeaveRules
    )

    with pytest.raises(ValidationError) as validation:
        schema.model_validate(rules)
    assert validation.value.errors()[0]["loc"] == ("calendar_year_basis",)

    policy.entitlement_rules = rules
    with pytest.raises(AppException) as failure:
        hr_leave_accrual._validate_managed_policy(policy)
    assert failure.value.status_code == 409
    assert failure.value.error_code == "LEAVE_POLICY_CONFIGURATION_INCOMPLETE"


@pytest.mark.parametrize("service_start", [date(2025, 1, 31), date(2025, 12, 31)])
async def test_existing_receipt_preview_does_not_recalculate_year_basis(
    read_only_session: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
    service_start: date,
) -> None:
    monkeypatch.setattr(hr_leave_accrual, "business_today", lambda: date(2027, 1, 1))
    employee = synthetic_employee(service_start)
    payload = LeaveAccrualRequest(
        employee_id=employee.id, leave_type_id=uuid4(), year=2026
    )
    original = HrLeaveAccrual(
        id=uuid4(),
        employee_id=employee.id,
        leave_type_id=payload.leave_type_id,
        policy_id=uuid4(),
        ledger_id=uuid4(),
        period_start=date(2026, 1, 1),
        period_end=date(2026, 12, 31),
        due_date=date(2026, 1, 1),
        plan_digest="a" * 64,
    )
    # A stored historical amount is returned as recorded, even if different
    # from the current synthetic bracket fixture. No real receipt is created.
    stored_days = Decimal("6.25")
    read_only_session.scalar.return_value = employee
    read_only_session.execute.return_value = Mock(
        first=Mock(return_value=(original, stored_days, uuid4()))
    )
    recalculate = AsyncMock(side_effect=AssertionError("Do not reinterpret an existing receipt"))
    monkeypatch.setattr(hr_leave_accrual, "_plan_managed_leave_accrual", recalculate)

    quote, digest, _ = await hr_leave_accrual._plan_leave_accrual(
        read_only_session, payload, None, lock=False
    )

    assert quote.outcome == "already_posted"
    assert quote.days == stored_days
    assert quote.ledger_entry_id == original.ledger_id
    assert quote.policy_id == original.policy_id
    assert quote.due_date == original.due_date
    assert (quote.period_start, quote.period_end) == (original.period_start, original.period_end)
    assert digest == original.plan_digest
    assert read_only_session.scalar.await_count == 1
    assert read_only_session.execute.await_count == 1
    read_only_session.scalars.assert_not_awaited()
    recalculate.assert_not_awaited()
