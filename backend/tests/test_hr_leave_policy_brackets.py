"""CFG-01 uses synthetic rules only; these values are not HR policy evidence."""

from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine
from app.models.activity_log import ActivityLog
from app.models.hr import HrLeaveAccrual, HrLeaveLedger, HrLeavePolicy, HrLeaveType
from app.models.user import User
from app.schemas.hr import GarrisonsAnnualLeaveRules, LeavePolicyDecisionRequest
from app.services.hr_leave_accrual import _bracket_days
from app.services.hr_workforce_service import HrWorkforceService
from app.utils.exceptions import AppException
from tests.test_hr import _auth, _client, _create_portal_user, _login


def synthetic_rules() -> dict:
    return {
        "profile": "garrisons_annual_v1",
        "source_reference": "SYNTHETIC-CFG01/rev-1; test only, not HR-approved evidence",
        "calendar_year_basis": "calendar_join_year",
        "service_start_rule": "current_continuous_employment_only",
        "rehire_rule": "current_period_only",
        "completed_month_rule": "clamp_from_original_start",
        "seven_day_block_basis": "calendar_days",
        "second_year_brackets": [
            dict(from_month=1, from_day=1, through_month=2, through_day=28, days="4.00"),
            dict(from_month=2, from_day=29, through_month=2, through_day=29, days="8.25"),
            dict(from_month=3, from_day=1, through_month=12, through_day=31, days="14.00"),
        ],
    }


def invalid_rules(case: str) -> dict:
    rules = synthetic_rules()
    brackets = rules["second_year_brackets"]
    if case == "missing":
        del rules["second_year_brackets"]
    elif case == "empty":
        rules["second_year_brackets"] = []
    elif case == "leap_gap":
        brackets.pop(1)
    elif case == "overlap":
        brackets[0]["through_day"] = 29
    elif case == "duplicate":
        brackets.append(deepcopy(brackets[1]))
    elif case == "year_end_gap":
        brackets[-1]["through_day"] = 30
    elif case == "invalid_from":
        brackets[1]["from_day"] = 30
    elif case == "invalid_through":
        brackets[0]["through_day"] = 30
    elif case == "missing_source":
        del rules["source_reference"]
    elif case == "blank_source":
        rules["source_reference"] = "   "
    elif case == "out_of_range":
        brackets[1]["days"] = "14.01"
    else:
        raise AssertionError(f"Unknown synthetic corruption: {case}")
    return rules


@pytest.mark.parametrize(
    "case",
    [
        "missing", "empty", "leap_gap", "overlap", "duplicate", "year_end_gap",
        "invalid_from", "invalid_through", "missing_source", "blank_source", "out_of_range",
    ],
)
def test_annual_bracket_contract_rejects_incomplete_or_ambiguous_rules(case: str) -> None:
    with pytest.raises(ValidationError):
        GarrisonsAnnualLeaveRules.model_validate(invalid_rules(case))


@pytest.mark.parametrize("days", ["3.99", "14.01", "8.251", "NaN", "Infinity", None])
def test_annual_bracket_contract_rejects_invalid_entitlements(days: str | None) -> None:
    rules = synthetic_rules()
    rules["second_year_brackets"][1]["days"] = days
    with pytest.raises(ValidationError):
        GarrisonsAnnualLeaveRules.model_validate(rules)


def test_exact_synthetic_lookup_covers_all_366_dates_and_inclusive_boundaries() -> None:
    rules = GarrisonsAnnualLeaveRules.model_validate(synthetic_rules()).model_dump(mode="json")
    for offset in range(366):
        day = date(2000, 1, 1) + timedelta(days=offset)
        expected = (
            Decimal("4.00") if day < date(2000, 2, 29)
            else Decimal("8.25") if day == date(2000, 2, 29)
            else Decimal("14.00")
        )
        assert _bracket_days(rules, day) == expected, day
    assert _bracket_days(rules, date(2025, 2, 28)) == Decimal("4.00")
    assert _bracket_days(rules, date(2025, 3, 1)) == Decimal("14.00")


def test_wrapped_and_single_date_brackets_preserve_exact_synthetic_values() -> None:
    rules = synthetic_rules()
    rules["second_year_brackets"] = [
        dict(from_month=3, from_day=1, through_month=2, through_day=28, days="4.01"),
        dict(from_month=2, from_day=29, through_month=2, through_day=29, days="13.99"),
    ]
    validated = GarrisonsAnnualLeaveRules.model_validate(rules).model_dump(mode="json")
    for day in (date(2000, 1, 1), date(2000, 2, 28), date(2000, 3, 1), date(2000, 12, 31)):
        assert _bracket_days(validated, day) == Decimal("4.01")
    assert _bracket_days(validated, date(2000, 2, 29)) == Decimal("13.99")


def test_bracket_contract_accepts_366_explicit_single_date_entries() -> None:
    rules = synthetic_rules()
    rules["second_year_brackets"] = [
        dict(
            from_month=day.month, from_day=day.day,
            through_month=day.month, through_day=day.day, days="8.25",
        )
        for offset in range(366)
        for day in [date(2000, 1, 1) + timedelta(days=offset)]
    ]
    assert len(GarrisonsAnnualLeaveRules.model_validate(rules).second_year_brackets) == 366


@pytest.fixture(autouse=True)
async def isolated_pool():
    await engine.dispose()
    yield
    await engine.dispose()


@pytest.fixture
async def policy_context():
    url = make_url(get_settings().database_url)
    assert url.host in {"127.0.0.1", "localhost"}
    assert url.database and (
        "test" in url.database or url.database.startswith("garrison_cfg01_synthetic_")
    ), "Use an isolated synthetic test database."
    assert await check_database(), "The synthetic PostgreSQL database must be available."
    maker_id, maker_email, password = await _create_portal_user("hr_manager")
    reviewer_id, reviewer_email, _ = await _create_portal_user("hr_manager", password)
    async with _client() as client:
        maker = _auth(await _login(client, maker_email, password))
        reviewer = _auth(await _login(client, reviewer_email, password))
        response = await client.post(
            "/api/v1/hr/leave/types", headers=maker,
            json={"code": f"CFG01-{uuid4().hex[:10]}", "name": "Synthetic CFG-01 annual"},
        )
        assert response.status_code == 201, response.text
        assert response.json()["is_active"] is False
        type_id = response.json()["id"]
        proposal = {
            "code": f"CFG01-{uuid4().hex[:10]}", "name": "Synthetic CFG-01 proposal",
            "leave_type_id": type_id, "annual_entitlement_days": "14.00",
            "accrual_frequency": "annual", "max_carry_forward_days": "0.00",
            "expire_excess_on_rollover": True, "effective_from": "2025-01-01",
            "effective_to": "2026-12-31", "entitlement_rules": synthetic_rules(),
        }
        yield client, maker, reviewer, UUID(maker_id), UUID(reviewer_id), proposal


async def assert_unposted(type_id: UUID) -> None:
    async with AsyncSessionLocal() as session:
        for model in (HrLeaveLedger, HrLeaveAccrual):
            assert await session.scalar(
                select(func.count()).select_from(model).where(model.leave_type_id == type_id)
            ) == 0


@pytest.mark.parametrize(
    "case", ["leap_gap", "overlap", "missing", "blank_source", "duplicate", "out_of_range"],
)
async def test_policy_review_revalidates_persisted_brackets_before_activation(
    policy_context, case: str,
) -> None:
    client, maker, _, _, reviewer_id, proposal = policy_context
    created = await client.post("/api/v1/hr/leave/policies", headers=maker, json=proposal)
    assert created.status_code == 201, created.text
    policy_id = UUID(created.json()["id"])
    type_id = UUID(proposal["leave_type_id"])
    async with AsyncSessionLocal() as session:
        policy = await session.get(HrLeavePolicy, policy_id)
        assert policy is not None
        # Model an incomplete historical/stored draft, not an authorized policy edit.
        policy.entitlement_rules = invalid_rules(case)
        await session.flush()
        reviewer = await session.get(User, reviewer_id)
        assert reviewer is not None
        with pytest.raises(AppException) as blocked:
            await HrWorkforceService(session).decide_leave_policy(
                policy_id, LeavePolicyDecisionRequest(decision="approved"), reviewer,
            )
        assert blocked.value.status_code == 409
        assert blocked.value.error_code == "LEAVE_POLICY_CONFIGURATION_INCOMPLETE"
        await session.rollback()
    async with AsyncSessionLocal() as session:
        policy = await session.get(HrLeavePolicy, policy_id)
        leave_type = await session.get(HrLeaveType, type_id)
        assert policy and policy.status == "draft" and policy.is_active is False
        assert policy.approved_by_id is None and policy.approved_at is None
        assert leave_type and leave_type.is_active is False
        assert await session.scalar(select(func.count(ActivityLog.id)).where(
            ActivityLog.entity_id == policy_id, ActivityLog.action == "hr.leave_policy.approved",
        )) == 0
    await assert_unposted(type_id)


async def test_annual_policy_api_requires_valid_inputs_and_independent_review(
    policy_context,
) -> None:
    client, maker, reviewer, maker_id, reviewer_id, proposal = policy_context
    type_id = UUID(proposal["leave_type_id"])
    for field in ("effective_from", "effective_to"):
        malformed = deepcopy(proposal)
        del malformed[field]
        response = await client.post("/api/v1/hr/leave/policies", headers=maker, json=malformed)
        assert response.status_code == 422, response.text
    for case in ("leap_gap", "overlap", "blank_source", "missing"):
        malformed = {**proposal, "entitlement_rules": invalid_rules(case)}
        response = await client.post("/api/v1/hr/leave/policies", headers=maker, json=malformed)
        assert response.status_code == 422, response.text
    for changes in (
        {"approve_immediately": True},
        {"effective_to": "2024-12-31"},
        {"max_carry_forward_days": "1.00"},
        {"allow_negative_balance": True},
    ):
        response = await client.post(
            "/api/v1/hr/leave/policies", headers=maker, json={**proposal, **changes},
        )
        assert response.status_code == 422, response.text
    async with AsyncSessionLocal() as session:
        assert await session.scalar(select(func.count(HrLeavePolicy.id)).where(
            HrLeavePolicy.leave_type_id == type_id,
        )) == 0
    created = await client.post("/api/v1/hr/leave/policies", headers=maker, json=proposal)
    assert created.status_code == 201, created.text
    draft = created.json()
    assert draft["status"] == "draft" and draft["is_active"] is False
    assert draft["created_by_id"] == str(maker_id)
    assert draft["approved_by_id"] is None and draft["approved_at"] is None
    assert draft["entitlement_rules"] == synthetic_rules()
    decision_url = f"/api/v1/hr/leave/policies/{draft['id']}/decision"
    denied = await client.post(decision_url, headers=maker, json={"decision": "approved"})
    assert denied.status_code == 403, denied.text
    await assert_unposted(type_id)
    async with AsyncSessionLocal() as session:
        draft_type = await session.get(HrLeaveType, type_id)
        assert draft_type and draft_type.is_active is False
    accepted = await client.post(decision_url, headers=reviewer, json={"decision": "approved"})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["approved_by_id"] == str(reviewer_id)
    assert accepted.json()["status"] == "approved" and accepted.json()["is_active"] is True
    repeated = await client.post(decision_url, headers=reviewer, json={"decision": "approved"})
    assert repeated.status_code == 409, repeated.text
    await assert_unposted(type_id)  # Review itself must never post any entitlement.


async def test_rejected_annual_proposal_keeps_type_inactive_and_unposted(policy_context) -> None:
    client, maker, reviewer, _, _, proposal = policy_context
    created = await client.post("/api/v1/hr/leave/policies", headers=maker, json=proposal)
    assert created.status_code == 201, created.text
    rejected = await client.post(
        f"/api/v1/hr/leave/policies/{created.json()['id']}/decision", headers=reviewer,
        json={"decision": "rejected", "reason": "Synthetic review: no approved input evidence"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected" and rejected.json()["is_active"] is False
    async with AsyncSessionLocal() as session:
        leave_type = await session.get(HrLeaveType, UUID(proposal["leave_type_id"]))
        assert leave_type and leave_type.is_active is False
    await assert_unposted(UUID(proposal["leave_type_id"]))


async def test_draft_annual_policy_cannot_preview_or_post_credit(policy_context) -> None:
    client, maker, _, _, _, proposal = policy_context
    employee = await client.post(
        "/api/v1/hr/employees", headers=maker,
        json={
            "employee_code": f"CFG01-{uuid4().hex[:10]}", "first_name": "Synthetic",
            "last_name": "CFG01", "join_date": "2025-06-30", "employment_status": "active",
        },
    )
    assert employee.status_code == 201, employee.text
    created = await client.post("/api/v1/hr/leave/policies", headers=maker, json=proposal)
    assert created.status_code == 201, created.text
    selection = {
        "employee_id": employee.json()["id"], "leave_type_id": proposal["leave_type_id"],
        "year": 2026,
    }
    preview = await client.post(
        "/api/v1/hr/leave/accrual/preview", headers=maker, json=selection,
    )
    assert preview.status_code == 404, preview.text
    applied = await client.post(
        "/api/v1/hr/leave/accrual/apply", headers=maker,
        json={**selection, "expected_digest": "a" * 64},
    )
    assert applied.status_code == 404, applied.text
    await assert_unposted(UUID(proposal["leave_type_id"]))
