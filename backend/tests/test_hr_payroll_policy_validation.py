"""CFG-10: synthetic arithmetic and validation, without DB access or policy approval.

Amounts, rates, currency and source references below are test inputs only. They
are not company rules, statutory rates, business approvals or operator assignments.
"""

from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal, FloatOperation, localcontext
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.hr import HrPayrollPolicy
from app.schemas.hr import PayrollControlledPolicyRecord, PayrollPolicyWorkedExample
from app.services.hr_payroll_snapshot import (
    ADJUSTED_BASIS,
    _payroll_amounts,
    _policy_rules,
    validate_payroll_policy,
    validate_payroll_rules,
)
from app.utils.exceptions import AppException
from app.utils.permissions import (
    PERMISSION_HR_PAYROLL_APPROVE,
    PERMISSION_HR_PAYROLL_PREPARE,
    PERMISSION_HR_PAYROLL_SENSITIVE,
    roles_with_permission,
)


def _rules(**changes: Any) -> dict[str, Any]:
    return {
        "calculation_basis": "base_salary_only",
        "currency": "XXX",
        "rounding": "half_even",
        "pay_frequency": "monthly",
        "employee_deduction_rate": "0.10",
        **changes,
    }


def _example(**changes: Any) -> dict[str, Any]:
    return {
        "base_salary": "100.05",
        "earnings": "0.00",
        "extra_deductions": "0.00",
        "expected_gross": "100.05",
        "expected_deductions": "10.00",
        "expected_net": "90.05",
        **changes,
    }


def _policy(rules: dict[str, Any], *examples: dict[str, Any]) -> HrPayrollPolicy:
    return HrPayrollPolicy(
        code="SYNTHETIC-CFG10",
        name="Synthetic validation only",
        rules_json=rules,
        controlled_record={
            "document_reference": "SYNTHETIC-CFG10-NOT-APPROVED",
            "version": "fixture-v1",
            "effective_from": "2097-01-01",
            "approval_reference": "SYNTHETIC-NO-BUSINESS-APPROVAL",
            "worked_examples": list(examples),
        },
        is_approved=False,
    )


@pytest.mark.parametrize(
    "base,rate,rounding,earnings,extra,gross,deductions,net",
    [
        ("0.00", "0", "half_even", "0.00", "0.00", "0.00", "0.00", "0.00"),
        ("0.30", "0.10", "half_even", "0.00", "0.00", "0.30", "0.03", "0.27"),
        ("100.05", "0.10", "half_even", "0.00", "0.00", "100.05", "10.00", "90.05"),
        ("100.05", "0.10", "half_up", "0.00", "0.00", "100.05", "10.01", "90.04"),
        ("100.15", "0.10", "half_even", "0.00", "0.00", "100.15", "10.02", "90.13"),
        ("100.15", "0.10", "half_up", "0.00", "0.00", "100.15", "10.02", "90.13"),
        ("100.04", "0.10", "half_up", "0.00", "0.00", "100.04", "10.00", "90.04"),
        ("100.06", "0.10", "half_even", "0.00", "0.00", "100.06", "10.01", "90.05"),
        ("12345.67", "0.12345678", "half_even", "0.00", "0.00",
         "12345.67", "1524.16", "10821.51"),
        ("100.05", "0.10", "half_even", "12.34", "0.99", "112.39", "10.99", "101.40"),
        ("100.05", "0.10", "half_up", "12.34", "0.99", "112.39", "11.00", "101.39"),
        ("100.00", "1", "half_even", "3.00", "3.00", "103.00", "103.00", "0.00"),
        ("9999999999999999.99", "0.99999999", "half_even", "0.00", "0.00",
         "9999999999999999.99", "9999999899999999.99", "100000000.00"),
        ("0.01", "0.50", "half_even", "0.00", "0.00", "0.01", "0.00", "0.01"),
        ("0.01", "0.50", "half_up", "0.00", "0.00", "0.01", "0.01", "0.00"),
    ],
)
def test_synthetic_worked_examples_are_exact_decimal_without_activating_policy(
    base: str, rate: str, rounding: str, earnings: str, extra: str,
    gross: str, deductions: str, net: str,
) -> None:
    basis = ADJUSTED_BASIS if (Decimal(earnings) or Decimal(extra)) else "base_salary_only"
    policy = _policy(
        _rules(calculation_basis=basis, employee_deduction_rate=rate, rounding=rounding),
        _example(
            base_salary=base, earnings=earnings, extra_deductions=extra,
            expected_gross=gross, expected_deductions=deductions, expected_net=net,
        ),
    )
    original = deepcopy((policy.rules_json, policy.controlled_record))
    with localcontext() as context:
        context.traps[FloatOperation] = True
        currency, method, fraction = validate_payroll_policy(policy)
        amounts = _payroll_amounts(
            Decimal(base), fraction, method, Decimal(earnings), Decimal(extra)
        )
    assert (currency, method, fraction) == ("XXX", rounding, Decimal(rate))
    assert amounts == (Decimal(gross), Decimal(deductions), Decimal(net))
    assert all(isinstance(amount, Decimal) for amount in amounts)
    assert (policy.rules_json, policy.controlled_record) == original
    assert policy.is_approved is False
    assert policy.approved_by_id is policy.second_approved_by_id is policy.approved_at is None


@pytest.mark.parametrize("position", [0, 1])
@pytest.mark.parametrize("field", ["expected_gross", "expected_deductions", "expected_net"])
def test_each_worked_example_rejects_a_one_cent_mismatch(position: int, field: str) -> None:
    examples = [_example(), _example()]
    examples[position][field] = str(Decimal(examples[position][field]) + Decimal("0.01"))
    policy = _policy(_rules(), *examples)
    with pytest.raises(AppException) as failure:
        validate_payroll_policy(policy)
    assert failure.value.status_code == 422
    assert failure.value.error_code == "PAYROLL_EXAMPLE_MISMATCH"
    assert f"example {position + 1}" in failure.value.message
    assert policy.is_approved is False


@pytest.mark.parametrize("field", ["earnings", "extra_deductions"])
def test_base_only_policy_rejects_adjustments_in_examples(field: str) -> None:
    with pytest.raises(AppException) as failure:
        validate_payroll_policy(_policy(_rules(), _example(**{field: "0.01"})))
    assert failure.value.status_code == 422
    assert failure.value.error_code == "PAYROLL_EXAMPLE_MISMATCH"


@pytest.mark.parametrize(
    "example,rate",
    [
        (_example(base_salary="9999999999999999.99", earnings="0.01"), "0"),
        (_example(base_salary="100.00", earnings="3.00", extra_deductions="3.01"), "1"),
    ],
    ids=["gross-over-numeric-limit", "deductions-over-gross"],
)
def test_worked_examples_reject_out_of_bounds_totals(example: dict[str, Any], rate: str) -> None:
    policy = _policy(
        _rules(calculation_basis=ADJUSTED_BASIS, employee_deduction_rate=rate), example
    )
    with pytest.raises(AppException) as failure:
        validate_payroll_policy(policy)
    assert failure.value.status_code == 422


@pytest.mark.parametrize(
    "rate",
    [None, 0.1, 1, "NaN", "sNaN", "Infinity", "-0.01", "1.00000001", "0.123456789", "invalid"],
)
def test_rule_validation_rejects_non_decimal_or_unsupported_rates(rate: Any) -> None:
    with pytest.raises(AppException) as failure:
        validate_payroll_rules(_rules(employee_deduction_rate=rate))
    assert failure.value.status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"overtime_multiplier": "1.50"},
        {"no_pay_daily_rate": "1.00"},
        {"proration_basis": "calendar_days"},
        {"employer_contribution_rate": "0.01"},
        {"employee_deduction_cap": "1.00"},
        {"pay_frequency": "weekly"},
        {"calculation_basis": "gross_percentage"},
        {"rounding": "half_down"},
        {"rounding": None},
        {"currency": "xxx"},
        {"currency": "XXXX"},
        {"currency": "X1X"},
        {"currency": "\u00c9UR"},
    ],
)
def test_rules_outside_existing_supported_calculation_are_refused(changes: dict[str, Any]) -> None:
    with pytest.raises(AppException) as failure:
        validate_payroll_rules(_rules(**changes))
    assert failure.value.status_code == 422


@pytest.mark.parametrize(
    "field",
    ["calculation_basis", "currency", "rounding", "pay_frequency", "employee_deduction_rate"],
)
def test_required_rules_are_not_inferred(field: str) -> None:
    rules = _rules()
    del rules[field]
    with pytest.raises(AppException) as failure:
        validate_payroll_rules(rules)
    assert failure.value.status_code == 422


@pytest.mark.parametrize(
    "base", [None, "NaN", "Infinity", "-0.01", "0.001", "10000000000000000.00"]
)
def test_worked_example_schema_refuses_unknown_or_invalid_amounts(base: Any) -> None:
    with pytest.raises(ValidationError):
        PayrollPolicyWorkedExample.model_validate(_example(base_salary=base))


@pytest.mark.parametrize(
    "field",
    ["document_reference", "version", "effective_from", "approval_reference", "worked_examples"],
)
def test_controlled_source_fields_cannot_be_inferred(field: str) -> None:
    record = deepcopy(_policy(_rules(), _example()).controlled_record)
    assert record is not None
    del record[field]
    with pytest.raises(ValidationError):
        PayrollControlledPolicyRecord.model_validate(record)


@pytest.mark.parametrize("field", ["document_reference", "version", "approval_reference"])
def test_controlled_references_reject_urls(field: str) -> None:
    record = deepcopy(_policy(_rules(), _example()).controlled_record)
    assert record is not None
    record[field] = "https://example.invalid/private-policy"
    with pytest.raises(ValidationError):
        PayrollControlledPolicyRecord.model_validate(record)


def test_legacy_unbound_policy_validation_is_compatible_but_does_not_approve() -> None:
    policy = _policy(_rules(), _example())
    policy.controlled_record = None
    assert validate_payroll_policy(policy) == ("XXX", "half_even", Decimal("0.10000000"))
    assert policy.is_approved is False
    with pytest.raises(AppException) as failure:
        _policy_rules(policy)
    assert failure.value.status_code == 409
    assert failure.value.error_code == "POLICY_NOT_APPROVED"


@pytest.mark.parametrize(
    "missing",
    ["is_approved", "approved_by_id", "second_approved_by_id", "approved_at", "independence"],
)
def test_calculation_guard_rejects_incomplete_or_nonindependent_review(missing: str) -> None:
    policy = _policy(_rules(), _example())
    # In-memory negative fixtures only; no approval API, session, grant or write.
    policy.is_approved = True
    policy.approved_by_id = uuid4()
    policy.second_approved_by_id = uuid4()
    policy.approved_at = datetime(2097, 1, 1, tzinfo=UTC)
    if missing == "independence":
        policy.second_approved_by_id = policy.approved_by_id
    elif missing == "is_approved":
        policy.is_approved = False
    else:
        setattr(policy, missing, None)
    with pytest.raises(AppException) as failure:
        _policy_rules(policy)
    assert failure.value.status_code == 409
    assert failure.value.error_code == "POLICY_NOT_APPROVED"


@pytest.mark.parametrize(
    "permission",
    [PERMISSION_HR_PAYROLL_PREPARE, PERMISSION_HR_PAYROLL_APPROVE, PERMISSION_HR_PAYROLL_SENSITIVE],
)
def test_payroll_permissions_remain_unassigned_to_every_current_role(permission: str) -> None:
    assert roles_with_permission(permission) == set()
