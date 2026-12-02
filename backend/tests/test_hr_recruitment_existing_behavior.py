"""GARR-80 / 60-finding HR-08: ordinary recruitment, with policy unchanged.

All records are disposable. Distinct fixed business users exercise existing
roles through password/OTP authentication. This does not test or establish a
new maker/checker policy; no self-approval scenario or permission override runs.
"""

import asyncio
import io
import json
from collections.abc import AsyncIterator
from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import database
from app.config import get_settings
from app.middleware import audit
from app.models.activity_log import ActivityLog
from app.models.hr import (
    HrApplication,
    HrCandidate,
    HrCandidateCorrespondence,
    HrDocumentVersion,
    HrEmployee,
    HrEmploymentHistory,
    HrOffer,
    HrOnboardingCase,
    HrOnboardingTask,
    HrRequisition,
)
from app.models.user import User
from app.services.hr_workforce_service import HrWorkforceService
from app.utils.permissions import ROLE_PERMISSIONS
from scripts import garrisonctl
from tests.password_fixtures import hash_fixture_password
from tests.test_hr import _auth, _client, _create_portal_user, _login
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool
from tests.test_rbac_action_projections import count_queries

BASE = "/api/v1/hr"
PASSWORD = "Synthetic-HR08-only!"


@pytest.fixture
async def recruitment_context(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[SimpleNamespace]:
    assert await database.check_database(), "HR-08 requires disposable PostgreSQL"
    assert get_settings().log_purge_enabled is False
    permissions = deepcopy(ROLE_PERMISSIONS)
    clock = SimpleNamespace(today=date(2026, 11, 29))
    monkeypatch.setattr("app.services.hr_workforce_service.business_today", lambda: clock.today)
    async with database.engine.connect() as connection:
        transaction = await connection.begin()
        factory = async_sessionmaker(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        monkeypatch.setattr(database, "AsyncSessionLocal", factory)
        monkeypatch.setattr(audit, "AsyncSessionLocal", factory)
        try:
            async with factory() as session, _client() as client:
                users = {
                    label: User(
                        id=uuid4(),
                        email=f"hr08-{uuid4().hex}@example.com",
                        full_name=f"Synthetic HR08 {label}",
                        role="quantity_surveyor" if label == "unrelated" else "hr_manager",
                        is_active=True,
                        must_change_password=False,
                        password_hash=hash_fixture_password(PASSWORD),
                    )
                    for label in ("maker", "submitter", "reviewer", "unrelated")
                }
                session.add_all(users.values())
                await session.flush()
                session.add_all(
                    HrEmployee(
                        user_id=user.id,
                        employee_code=f"SYN-HR08-{uuid4().hex[:12]}",
                        first_name="Synthetic",
                        last_name=label,
                        full_name=user.full_name,
                        employment_status="active",
                    )
                    for label, user in users.items()
                )
                await session.commit()
                tokens = {
                    label: await _login(client, user.email, PASSWORD)
                    for label, user in users.items()
                }
                yield SimpleNamespace(
                    session=session,
                    client=client,
                    users=users,
                    tokens=tokens,
                    headers={label: _auth(token) for label, token in tokens.items()},
                    clock=clock,
                )
        finally:
            await transaction.rollback()
            assert ROLE_PERMISSIONS == permissions


async def _request(context, method, path, payload=None, *, who="maker", status=201) -> dict:
    response = await context.client.request(
        method, f"{BASE}/{path}", json=payload, headers=context.headers[who]
    )
    assert response.status_code == status
    return response.json()


async def _requisition(context, *, opened=False) -> dict:
    row = await _request(
        context,
        "POST",
        "requisitions",
        {
            "requisition_code": f"HR08-REQ-{uuid4().hex[:12]}",
            "title": "Synthetic HR08 Planner",
            "headcount_requested": 1,
        },
    )
    if opened:
        for state, actor in (
            ("submitted", "submitter"),
            ("approved", "reviewer"),
            ("open", "reviewer"),
        ):
            row = await _req_decision(context, row, state, who=actor)
    return row


async def _req_decision(context, row, state, *, who="reviewer", status=200, **values) -> dict:
    return await _request(
        context,
        "POST",
        f"requisitions/{row['id']}/decision",
        {"status": state, "expected_updated_at": row["updated_at"], **values},
        who=who,
        status=status,
    )


async def _application(context, requisition=None) -> dict:
    requisition = requisition or await _requisition(context, opened=True)
    candidate = await _request(
        context,
        "POST",
        "candidates",
        {"candidate_code": f"HR08-CAN-{uuid4().hex[:12]}", "full_name": "Synthetic HR08 Candidate"},
    )
    row = await _request(
        context,
        "POST",
        "applications",
        {
            "candidate_id": candidate["id"],
            "requisition_id": requisition["id"],
            "expected_requisition_updated_at": requisition["updated_at"],
        },
    )
    for stage in ("screening", "shortlisted", "interview"):
        row = await _request(
            context, "PATCH", f"applications/{row['id']}/stage", {"stage": stage}, status=200
        )
    interview = await _request(context, "POST", "interviews", {"application_id": row["id"]})
    await _request(
        context,
        "PATCH",
        f"interviews/{interview['id']}",
        {"status": "completed"},
        status=200,
    )
    return await _request(
        context, "PATCH", f"applications/{row['id']}/stage", {"stage": "evaluation"}, status=200
    )


async def _offer(context, application=None) -> dict:
    application = application or await _application(context)
    return await _request(
        context,
        "POST",
        "offers",
        {
            "offer_code": f"HR08-OFR-{uuid4().hex[:12]}",
            "application_id": application["id"],
            "expected_application_updated_at": application["updated_at"],
            "proposed_title": "Synthetic HR08 Planner",
            "proposed_join_date": context.clock.today.isoformat(),
            "valid_until": context.clock.today.isoformat(),
        },
    )


async def _offer_decision(context, row, state, *, who="reviewer", status=200, **values) -> dict:
    return await _request(
        context,
        "POST",
        f"offers/{row['id']}/decision",
        {
            "status": state,
            "expected_updated_at": row["updated_at"],
            "expected_version_number": row["version_number"],
            **values,
        },
        who=who,
        status=status,
    )


async def _issued_offer(context, application=None) -> dict:
    row = await _offer(context, application)
    for state, actor in (
        ("pending_approval", "submitter"),
        ("approved", "reviewer"),
        ("issued", "maker"),
    ):
        row = await _offer_decision(context, row, state, who=actor)
    return row


async def _reissue(context, row, *, who="maker", status=201, **values) -> dict:
    return await _request(
        context,
        "POST",
        f"offers/{row['id']}/reissue",
        {
            "offer_code": f"HR08-NEW-{uuid4().hex[:12]}",
            "proposed_title": "Synthetic revised planner",
            "expected_updated_at": row["updated_at"],
            **values,
        },
        who=who,
        status=status,
    )


async def _events(session: AsyncSession, entity_id: str) -> list[tuple]:
    return [
        tuple(row)
        for row in await session.execute(
            select(ActivityLog.action, ActivityLog.user_id)
            .where(ActivityLog.entity_id == UUID(entity_id), ActivityLog.action.like("hr.%"))
            .order_by(ActivityLog.action, ActivityLog.id)
        )
    ]


async def _stored(context, model, entity_id: str) -> tuple:
    return tuple(
        (
            await context.session.execute(
                select(model.__table__).where(model.id == UUID(entity_id))
            )
        ).one()
    )


async def _offer_effects(context, application_id: str) -> tuple:
    offers = (
        await context.session.execute(
            select(HrOffer.__table__)
            .where(HrOffer.application_id == UUID(application_id))
            .order_by(HrOffer.id)
        )
    ).all()
    counts = [
        await context.session.scalar(select(func.count()).select_from(model))
        for model in (HrDocumentVersion, HrEmployee, HrEmploymentHistory, HrOnboardingCase)
    ]
    successful_reissues = await context.session.scalar(
        select(func.count())
        .select_from(ActivityLog)
        .where(ActivityLog.action == "hr.offer.reissued")
    )
    return offers, counts, successful_reissues


async def test_hr08_requisition_records_actual_creator_submitter_and_ordinary_review(
    recruitment_context,
):
    context = recruitment_context
    row = await _requisition(context)
    assert row["requested_by_id"] == str(context.users["maker"].id)
    assert row["approved_by_id"] is None
    row = await _req_decision(context, row, "submitted", who="submitter")
    assert row["approved_by_id"] is None
    row = await _req_decision(context, row, "approved")
    assert row["approved_by_id"] == str(context.users["reviewer"].id)
    assert row["approved_at"] is not None
    row = await _req_decision(context, row, "open")
    assert row["requested_by_id"] == str(context.users["maker"].id)
    assert await _events(context.session, row["id"]) == sorted(
        [
            ("hr.requisition.created", context.users["maker"].id),
            ("hr.requisition.submitted", context.users["submitter"].id),
            ("hr.requisition.approved", context.users["reviewer"].id),
            ("hr.requisition.open", context.users["reviewer"].id),
        ]
    )
    detail = await context.client.get(
        f"{BASE}/requisitions/{row['id']}", headers=context.headers["reviewer"]
    )
    assert detail.status_code == 200 and detail.headers["cache-control"] == "no-store"
    listing = await context.client.get(
        f"{BASE}/requisitions",
        headers=context.headers["reviewer"],
        params={"code": row["requisition_code"], "req_status": "open", "limit": 1},
    )
    assert listing.status_code == 200 and listing.json()["items"] == [row]


async def test_hr08_requisition_reason_validation_and_rejection(recruitment_context):
    context = recruitment_context
    row = await _req_decision(context, await _requisition(context), "submitted", who="submitter")
    before = await _stored(context, HrRequisition, row["id"])
    events = await _events(context.session, row["id"])
    await _req_decision(context, row, "rejected", notes="   ", status=422)
    assert await _stored(context, HrRequisition, row["id"]) == before
    assert await _events(context.session, row["id"]) == events
    row = await _req_decision(context, row, "rejected", notes="Synthetic current budget review")
    assert row["status"] == "rejected"
    assert row["rejection_reason"] == "Synthetic current budget review"
    assert row["approved_by_id"] is None


async def test_hr08_requisition_supplied_mismatching_timestamp_refused(recruitment_context):
    context = recruitment_context
    row = await _req_decision(context, await _requisition(context), "submitted", who="submitter")
    before = await _stored(context, HrRequisition, row["id"])
    events = await _events(context.session, row["id"])
    stale = (datetime.fromisoformat(row["updated_at"]) - timedelta(seconds=1)).isoformat()
    await _req_decision(context, row, "approved", expected_updated_at=stale, status=409)
    assert await _stored(context, HrRequisition, row["id"]) == before
    assert await _events(context.session, row["id"]) == events
    assert (await _req_decision(context, row, "approved"))["status"] == "approved"


async def test_hr08_ordinary_hire_preserves_terms_capacity_and_exact_replay(recruitment_context):
    context = recruitment_context
    requisition = await _requisition(context, opened=True)
    result = await _req_decision(context, requisition, "filled", status=409)
    assert result["error_code"] == "REQUISITION_VACANCIES_REMAIN"
    offers = []
    for _ in range(2):
        offer = await _issued_offer(context, await _application(context, requisition))
        assert offer["approved_by_id"] == str(context.users["reviewer"].id)
        assert offer["issued_at"] and offer["version_number"] == 1
        terms = {
            key: offer[key]
            for key in ("proposed_title", "proposed_join_date", "valid_until", "currency")
        }
        accepted = await _offer_decision(context, offer, "accepted", who="maker")
        assert {key: accepted[key] for key in terms} == terms
        assert accepted["allowed_actions"] == ["convert", "reissue"]
        offers.append(accepted)
    code = f"SYN-HR08-HIRE-{uuid4().hex[:8]}"
    path = f"offers/{offers[0]['id']}/convert"
    payload = {"employee_code": code, "join_date": context.clock.today.isoformat()}
    hired = await _request(context, "POST", path, payload, status=200)
    assert await _request(context, "POST", path, payload, status=200) == hired
    other_code = f"SYN-HR08-HIRE-{uuid4().hex[:8]}"
    denied = await _request(
        context,
        "POST",
        f"offers/{offers[1]['id']}/convert",
        {"employee_code": other_code},
        status=409,
    )
    assert denied["error_code"] == "REQUISITION_CAPACITY_REACHED"
    still_accepted = await _request(context, "GET", f"offers/{offers[1]['id']}", status=200)
    assert still_accepted["status"] == "accepted"
    assert still_accepted["allowed_actions"] == ["reissue"]
    assert (
        await context.session.scalar(
            select(func.count())
            .select_from(HrEmployee)
            .where(HrEmployee.employee_code == other_code)
        )
        == 0
    )
    assert (
        await context.session.scalar(
            select(func.count())
            .select_from(HrOnboardingCase)
            .where(HrOnboardingCase.offer_id == UUID(offers[0]["id"]))
        )
        == 1
    )
    assert (
        await context.session.scalar(
            select(func.count())
            .select_from(HrEmploymentHistory)
            .where(HrEmploymentHistory.employee_id == UUID(hired["employee_id"]))
        )
        == 1
    )
    employee = await context.session.get(HrEmployee, UUID(hired["employee_id"]))
    assert employee and employee.employment_status == "onboarding" and employee.user_id is None
    readback = await _request(context, "GET", f"requisitions/{requisition['id']}", status=200)
    assert readback["status"] == "filled"


@pytest.mark.parametrize("precondition", ("timestamp", "version"))
async def test_hr08_offer_supplied_stale_preconditions_refused(recruitment_context, precondition):
    context = recruitment_context
    row = await _offer_decision(context, await _offer(context), "pending_approval", who="submitter")
    before = await _stored(context, HrOffer, row["id"])
    events = await _events(context.session, row["id"])
    stale = (
        {"expected_version_number": row["version_number"] + 1}
        if precondition == "version"
        else {
            "expected_updated_at": (
                datetime.fromisoformat(row["updated_at"]) - timedelta(seconds=1)
            ).isoformat()
        }
    )
    error = await _offer_decision(context, row, "approved", status=409, **stale)
    assert error["error_code"] == (
        "OFFER_VERSION_CONFLICT" if precondition == "version" else "APP_ERROR"
    )
    assert await _stored(context, HrOffer, row["id"]) == before
    assert await _events(context.session, row["id"]) == events
    row = await _offer_decision(context, row, "approved")
    assert row["approved_by_id"] == str(context.users["reviewer"].id)
    assert await _events(context.session, row["id"]) == sorted(
        [
            ("hr.offer.created", context.users["maker"].id),
            ("hr.offer.pending_approval", context.users["submitter"].id),
            ("hr.offer.approved", context.users["reviewer"].id),
        ]
    )


async def test_hr08_expiry_changes_only_current_status_after_deadline(recruitment_context):
    context = recruitment_context
    row = await _issued_offer(context)
    assert row["allowed_actions"] == ["accepted", "declined", "withdrawn", "reissue"]
    before = await _stored(context, HrOffer, row["id"])
    events = await _events(context.session, row["id"])
    error = await _offer_decision(context, row, "expired", status=409)
    assert error["error_code"] == "OFFER_NOT_EXPIRED"
    assert await _stored(context, HrOffer, row["id"]) == before
    context.clock.today += timedelta(days=1)
    reloaded = await _request(context, "GET", f"offers/{row['id']}", status=200)
    assert reloaded["allowed_actions"] == ["declined", "expired", "withdrawn", "reissue"]
    error = await _offer_decision(context, row, "accepted", status=409)
    assert error["error_code"] == "OFFER_EXPIRED"
    assert await _stored(context, HrOffer, row["id"]) == before
    assert await _events(context.session, row["id"]) == events
    expired = await _offer_decision(context, row, "expired")
    assert expired["status"] == "expired" and expired["responded_at"] is not None
    assert expired["allowed_actions"] == ["reissue"]
    for key in (
        "valid_until",
        "proposed_title",
        "currency",
        "version_number",
        "approved_by_id",
        "issued_at",
    ):
        assert expired[key] == row[key]


@pytest.mark.parametrize("competitor", ("draft", "accepted"))
async def test_hr08_reissue_requires_no_competing_current_offer(recruitment_context, competitor):
    context = recruitment_context
    application = await _application(context)
    prior = await _offer_decision(context, await _issued_offer(context, application), "declined")
    if competitor == "accepted":
        current = await _offer_decision(
            context, await _issued_offer(context, application), "accepted"
        )
    else:
        current = await _offer(context, application)
    before = [await _stored(context, HrOffer, row["id"]) for row in (prior, current)]
    events = await _events(context.session, prior["id"])

    blocked = await _request(context, "GET", f"offers/{prior['id']}", status=200)
    assert blocked["status"] == "declined" and blocked["allowed_actions"] == []
    error = await _reissue(context, blocked, status=409)
    assert (error["error_code"], error["detail"]) == (
        "APP_ERROR",
        "This application already has an open or accepted offer.",
    )
    assert [await _stored(context, HrOffer, row["id"]) for row in (prior, current)] == before
    assert await _events(context.session, prior["id"]) == events
    listing = await context.client.get(
        f"{BASE}/offers", headers=context.headers["maker"],
        params={"application_id": application["id"], "offer_status": "declined"},
    )
    assert listing.status_code == 200
    assert listing.json() == {"total": 1, "items": [blocked]}

    if competitor == "accepted":
        return
    await _offer_decision(context, current, "withdrawn")
    reopened = await _request(context, "GET", f"offers/{prior['id']}", status=200)
    replacement = await _reissue(context, reopened)
    assert replacement["version_number"] == 3 and replacement["supersedes_offer_id"] == prior["id"]
    stored_prior = await _request(context, "GET", f"offers/{prior['id']}", status=200)
    assert stored_prior["status"] == "superseded"
    assert stored_prior["superseded_by_id"] == replacement["id"]
    assert await _events(context.session, replacement["id"]) == [
        ("hr.offer.reissued", context.users["maker"].id)
    ]
    assert reopened["allowed_actions"] == ["reissue"]
    assert replacement["allowed_actions"] == ["pending_approval", "withdrawn", "reissue"]
    assert stored_prior["allowed_actions"] == []


@pytest.mark.parametrize("stage", ("withdrawn", "rejected"))
async def test_hr08_reissue_refuses_closed_application(recruitment_context, stage):
    context = recruitment_context
    application = await _application(context)
    prior = await _offer_decision(context, await _issued_offer(context, application), "declined")
    closure = {"stage": stage, "rejection_reason": "Synthetic policy rejection"}
    if stage == "withdrawn":
        closure = {
            "stage": stage,
            "withdrawal": {
                "expected_stage": "evaluation",
                "reason": "Synthetic candidate withdrawal",
                "retention_decision": "policy_review_required",
            },
        }
    closed = await _request(
        context, "PATCH", f"applications/{application['id']}/stage", closure, status=200
    )
    assert closed["stage"] == stage
    before = await _offer_effects(context, application["id"])
    row = await _request(context, "GET", f"offers/{prior['id']}", status=200)
    assert row["status"] == "declined" and row["allowed_actions"] == []
    denied = await _reissue(context, row, status=409)
    assert denied["error_code"] == f"APPLICATION_{stage.upper()}"
    assert await _offer_effects(context, application["id"]) == before


@pytest.mark.parametrize(
    ("boundary", "code"),
    (
        ("converted", "OFFER_ALREADY_CONVERTED"),
        ("converted-link", "OFFER_ALREADY_CONVERTED"),
        ("superseded", "OFFER_SUPERSEDED"),
        ("superseded-link", "OFFER_SUPERSEDED"),
        ("withdrawn", "OFFER_SUPERSEDED"),
    ),
)
async def test_hr08_reissue_refuses_final_or_legacy_linked_offer(
    recruitment_context, boundary, code
):
    context = recruitment_context
    prior = await _offer(context)
    if boundary.startswith("converted"):
        for status in ("pending_approval", "approved", "issued", "accepted"):
            prior = await _offer_decision(context, prior, status)
        await _request(
            context,
            "POST",
            f"offers/{prior['id']}/convert",
            {"employee_code": f"SYN-{uuid4().hex[:10]}"},
            status=200,
        )
    elif boundary.startswith("superseded"):
        await _reissue(context, prior)
    else:
        await _offer_decision(context, prior, "withdrawn")
    if boundary.endswith("-link"):
        # Simulate a historical status label that did not track its retained link.
        stored = await context.session.get_one(HrOffer, UUID(prior["id"]), populate_existing=True)
        assert stored.converted_employee_id or stored.superseded_by_id
        stored.status = "declined"
        await context.session.commit()
    before = await _offer_effects(context, prior["application_id"])
    row = await _request(context, "GET", f"offers/{prior['id']}", status=200)
    assert row["allowed_actions"] == []
    assert (await _reissue(context, row, status=409))["error_code"] == code
    assert await _offer_effects(context, prior["application_id"]) == before


async def test_hr08_reissue_refuses_unrelated_actor_and_stale_timestamp(recruitment_context):
    context = recruitment_context
    row = await _offer(context)
    before = await _offer_effects(context, row["application_id"])
    assert row["allowed_actions"] == ["pending_approval", "withdrawn", "reissue"]
    assert (await _reissue(context, row, who="unrelated", status=403))["error_code"] == (
        "PERMISSION_DENIED"
    )
    stale = (datetime.fromisoformat(row["updated_at"]) - timedelta(seconds=1)).isoformat()
    denied = await _reissue(context, row, expected_updated_at=stale, status=409)
    assert (denied["error_code"], denied["detail"]) == (
        "APP_ERROR", "Review the current offer before reissuing."
    )
    assert await _offer_effects(context, row["application_id"]) == before
    # Existing clients may omit the timestamp; it remains optional on the server.
    replaced = await _reissue(context, row, expected_updated_at=None)
    assert replaced["supersedes_offer_id"] == row["id"] and replaced["version_number"] == 2
    assert await _request(context, "GET", f"offers/{replaced['id']}", status=200) == replaced


async def test_hr08_concurrent_reissues_commit_one_success(monkeypatch):
    assert await database.check_database(), "HR-08 requires disposable PostgreSQL"
    accounts = {
        name: await _create_portal_user("hr_manager", PASSWORD)
        for name in ("maker", "submitter", "reviewer")
    }
    async with database.AsyncSessionLocal() as session, _client() as client:
        context = SimpleNamespace(
            client=client,
            session=session,
            headers={
                name: _auth(await _login(client, email, password))
                for name, (_, email, password) in accounts.items()
            },
            clock=SimpleNamespace(today=date(2026, 11, 29)),
        )
        monkeypatch.setattr(
            "app.services.hr_workforce_service.business_today", lambda: context.clock.today
        )
        original = await _offer(context)
        application_id = UUID(original["application_id"])
        barrier = asyncio.Barrier(2)
        get_application = HrWorkforceService.get_application

        async def before_lock(service, target, *, lock=False):
            if lock and target == application_id:
                await barrier.wait()
            return await get_application(service, target, lock=lock)

        actors = ("maker", "reviewer")
        payloads = [
            {
                "offer_code": f"HR08-{uuid4().hex[:10]}",
                "proposed_title": "Synthetic revision",
                "expected_updated_at": original["updated_at"],
            }
            for _ in range(2)
        ]
        path = f"{BASE}/offers/{original['id']}/reissue"
        with monkeypatch.context() as synchronized:
            synchronized.setattr(HrWorkforceService, "get_application", before_lock)
            responses = await asyncio.wait_for(
                asyncio.gather(*(
                    client.post(path, headers=context.headers[actor], json=payload)
                    for actor, payload in zip(actors, payloads, strict=True)
                )),
                timeout=10,
            )
        assert sorted(response.status_code for response in responses) == [201, 409]
        winner = next(i for i, response in enumerate(responses) if response.status_code == 201)
        revised = responses[winner].json()
        assert responses[1 - winner].json()["error_code"] == "APP_ERROR"
        assert revised["version_number"] == 2 and revised["supersedes_offer_id"] == original["id"]
        prior = await _request(context, "GET", f"offers/{original['id']}", status=200)
        assert prior["status"] == "superseded" and prior["superseded_by_id"] == revised["id"]
        assert await _events(session, revised["id"]) == [
            ("hr.offer.reissued", UUID(accounts[actors[winner]][0]))
        ]
        count = await session.scalar(
            select(func.count())
            .select_from(HrOffer)
            .where(HrOffer.application_id == application_id)
        )
        assert count == 2
        before = await _offer_effects(context, original["application_id"])
        replay = await client.post(
            path, headers=context.headers[actors[winner]], json=payloads[winner]
        )
        assert replay.status_code == 409 and replay.json()["error_code"] == "APP_ERROR"
        assert await _offer_effects(context, original["application_id"]) == before


async def test_onboarding_completion_projection_denies_linked_subject(recruitment_context):
    context = recruitment_context
    employee = await context.session.scalar(
        select(HrEmployee).where(HrEmployee.user_id == context.users["maker"].id)
    )
    assert employee is not None
    employee.employment_status = "draft"
    await context.session.commit()
    created = await _request(
        context, "POST", "onboarding",
        {"employee_id": str(employee.id), "start_date": context.clock.today.isoformat()},
    )
    task = created["tasks"][0]
    before = await _stored(context, HrOnboardingTask, task["id"])
    payload = {
        "status": "completed",
        "evidence_notes": "Synthetic independent checklist review",
        "expected_updated_at": task["updated_at"],
    }
    denied = await _request(
        context, "PATCH", f"onboarding/tasks/{task['id']}", payload, status=403
    )
    assert denied["error_code"] == "APP_ERROR"
    assert denied["detail"] == "Employees cannot approve their own onboarding tasks."
    assert await _stored(context, HrOnboardingTask, task["id"]) == before
    assert await _events(context.session, task["id"]) == []

    assert created.get("can_complete_tasks") is False
    reviewed = await _request(
        context, "GET", f"onboarding/{created['id']}", who="reviewer", status=200
    )
    assert reviewed["can_complete_tasks"] is True
    listing = await context.client.get(
        f"{BASE}/onboarding", headers=context.headers["reviewer"],
        params={"employee_id": str(employee.id)},
    )
    assert listing.status_code == 200 and listing.json() == {"items": [reviewed], "total": 1}
    updated = await _request(
        context, "PATCH", f"onboarding/tasks/{task['id']}", payload, who="reviewer", status=200
    )
    new_task = next(item for item in updated["tasks"] if item["id"] == task["id"])
    assert new_task["status"] == "completed"
    assert new_task["completed_by_id"] == str(context.users["reviewer"].id)
    assert await _events(context.session, task["id"]) == [
        ("hr.onboarding_task.updated", context.users["reviewer"].id)
    ]

    # Mix current and closed cases on a full page with distinct employee records.
    employees = [
        HrEmployee(
            id=uuid4(),
            employee_code=f"SYN-ONBOARD-{uuid4().hex[:8]}",
            first_name="Synthetic",
            last_name=f"Reviewer fixture {index}",
            full_name=f"Synthetic reviewer fixture {index}",
            employment_status="active" if index % 2 else "draft",
        )
        for index in range(99)
    ]
    context.session.add_all(employees)
    await context.session.flush()
    cases = [
        HrOnboardingCase(
            id=uuid4(),
            employee_id=subject.id,
            start_date=context.clock.today,
            status="completed" if index % 2 else "open",
            completed_at=datetime.fromisoformat(task["updated_at"]) if index % 2 else None,
        )
        for index, subject in enumerate(employees)
    ]
    context.session.add_all(cases)
    await context.session.flush()
    context.session.add_all(
        HrOnboardingTask(
            onboarding_case_id=case.id,
            code=template["code"],
            title=template["title"],
            assignee_role=template["assignee_role"],
            is_mandatory=template["is_mandatory"],
            status="completed" if case.completed_at else "pending",
            evidence_notes="Synthetic retained checklist" if case.completed_at else None,
            completed_at=case.completed_at,
            completed_by_id=context.users["reviewer"].id if case.completed_at else None,
        )
        for case in cases
        for template in reviewed["tasks"]
    )
    await context.session.commit()
    expected = {str(case.id): index % 2 == 0 for index, case in enumerate(cases)}
    expected[created["id"]] = False
    with count_queries() as one:
        first = await context.client.get(
            f"{BASE}/onboarding", headers=context.headers["maker"], params={"limit": 1}
        )
    with count_queries() as full:
        page = await context.client.get(
            f"{BASE}/onboarding", headers=context.headers["maker"], params={"limit": 100}
        )
    assert first.status_code == page.status_code == 200
    items = page.json()["items"]
    assert len(items) == 100
    assert {row["id"]: row["can_complete_tasks"] for row in items} == expected
    assert all(len(row["tasks"]) == len(reviewed["tasks"]) for row in items)
    assert items[0] == first.json()["items"][0]
    assert one["count"] == full["count"]


async def test_hr08_offer_actions_match_detail_and_full_page_without_extra_queries(
    recruitment_context,
):
    context = recruitment_context
    requisition = await _requisition(context, opened=True)
    requisition_id = UUID(requisition["id"])
    # Distinct application records for the same open requisition, with no hire yet.
    candidates = [
        HrCandidate(id=uuid4(), candidate_code=f"SYN-{uuid4().hex[:12]}", full_name="Candidate")
        for _ in range(100)
    ]
    context.session.add_all(candidates)
    await context.session.flush()
    applications = [
        HrApplication(
            id=uuid4(), candidate_id=candidate.id, requisition_id=requisition_id, stage="offer"
        )
        for candidate in candidates
    ]
    context.session.add_all(applications)
    await context.session.flush()
    offers = [
        HrOffer(
            id=uuid4(),
            offer_code=f"SYN-{uuid4().hex[:12]}",
            application_id=application.id,
            proposed_title="Synthetic planner",
            status="accepted",
            valid_until=context.clock.today,
        )
        for application in applications
    ]
    context.session.add_all(offers)
    await context.session.commit()
    offered_ids = {str(offer.id) for offer in offers}
    headers = context.headers["reviewer"]
    with count_queries() as one:
        first = await context.client.get(f"{BASE}/offers", headers=headers, params={"limit": 1})
    with count_queries() as full:
        page = await context.client.get(f"{BASE}/offers", headers=headers, params={"limit": 100})
    assert first.status_code == page.status_code == 200
    assert len(page.json()["items"]) == 100
    assert {row["id"] for row in page.json()["items"]} == offered_ids
    assert all(row["allowed_actions"] == ["convert", "reissue"] for row in page.json()["items"])
    assert one["count"] == full["count"]
    row = first.json()["items"][0]
    assert row == page.json()["items"][0]
    assert await _request(context, "GET", f"offers/{row['id']}", status=200) == row


@pytest.mark.parametrize("operation", ("draft", "reissue"))
async def test_hr08_existing_recruitment_compensation_gate(recruitment_context, operation):
    context = recruitment_context
    application = await _application(context)
    row = await _offer(context, application) if operation == "reissue" else None
    before = await _stored(context, HrOffer, row["id"]) if row else None
    payload = {
        "offer_code": f"HR08-PAY-{uuid4().hex[:12]}",
        "proposed_title": "Synthetic HR08 Planner",
        "proposed_salary": "1000.00",
    }
    if row:
        path = f"offers/{row['id']}/reissue"
        payload["expected_updated_at"] = row["updated_at"]
    else:
        path = "offers"
        payload["application_id"] = application["id"]
    error = await _request(context, "POST", path, payload, status=403)
    assert error["error_code"] == "PERMISSION_DENIED"
    assert (
        await context.session.scalar(
            select(func.count())
            .select_from(HrOffer)
            .where(HrOffer.offer_code == payload["offer_code"])
        )
        == 0
    )
    if row:
        assert await _stored(context, HrOffer, row["id"]) == before


async def test_hr08_draft_validation_and_existing_open_offer_conflict(recruitment_context):
    context = recruitment_context
    application = await _application(context)
    payload = {
        "offer_code": f"HR08-VALID-{uuid4().hex[:12]}",
        "application_id": application["id"],
        "proposed_title": "Synthetic HR08 Planner",
        "valid_until": (context.clock.today - timedelta(days=1)).isoformat(),
    }
    await _request(context, "POST", "offers", payload, status=422)
    row = await _offer(context, application)
    before = await _stored(context, HrOffer, row["id"])
    payload["valid_until"] = context.clock.today.isoformat()
    await _request(context, "POST", "offers", payload, status=409)
    assert await _stored(context, HrOffer, row["id"]) == before
    assert (
        await context.session.scalar(
            select(func.count())
            .select_from(HrOffer)
            .where(HrOffer.application_id == UUID(application["id"]))
        )
        == 1
    )


async def test_hr08_unrelated_business_user_and_anonymous_access_denied(recruitment_context):
    context = recruitment_context
    row = await _offer(context)
    application = await _request(
        context, "GET", f"applications/{row['application_id']}", status=200
    )
    for model, path, identity in (
        (HrOffer, "offers", row["id"]),
        (HrRequisition, "requisitions", application["requisition_id"]),
    ):
        before = await _stored(context, model, identity)
        events = await _events(context.session, identity)
        await _request(context, "GET", f"{path}/{identity}", who="unrelated", status=403)
        error = await _request(
            context,
            "POST",
            f"{path}/{identity}/decision",
            {"status": "pending_approval" if model is HrOffer else "submitted"},
            who="unrelated",
            status=403,
        )
        assert error["error_code"] == "PERMISSION_DENIED"
        anonymous = await context.client.get(f"{BASE}/{path}/{identity}")
        assert anonymous.status_code == 401
        assert await _stored(context, model, identity) == before
        assert await _events(context.session, identity) == events


async def test_hr08_existing_correspondence_digest_and_frozen_content(recruitment_context):
    context = recruitment_context
    application = await _application(context)
    await _request(
        context,
        "PATCH",
        f"applications/{application['id']}/stage",
        {"stage": "rejected", "rejection_reason": "Synthetic current decision"},
        status=200,
    )
    template = await _request(
        context,
        "POST",
        "letter-templates",
        {
            "code": f"HR08-CORR-{uuid4().hex[:12]}",
            "name": "Synthetic HR08 correspondence",
            "letter_type": "candidate_rejection",
            "subject_template": "Application for {position_title}",
            "body_template": "Dear {candidate_name}, thank you for your time.",
        },
    )
    path = f"applications/{application['id']}/correspondence"
    row = await _request(
        context, "POST", path, {"draft_id": str(uuid4()), "template_id": template["id"]}
    )
    before = await _stored(context, HrCandidateCorrespondence, row["id"])
    events = await _events(context.session, row["id"])
    await _request(
        context,
        "POST",
        f"{path}/{row['id']}/decision",
        {"decision": "approved", "expected_digest": "0" * 64},
        who="reviewer",
        status=409,
    )
    assert await _stored(context, HrCandidateCorrespondence, row["id"]) == before
    assert await _events(context.session, row["id"]) == events
    approved = await _request(
        context,
        "POST",
        f"{path}/{row['id']}/decision",
        {"decision": "approved", "expected_digest": row["digest"]},
        who="reviewer",
        status=200,
    )
    assert approved["status"] == "approved"
    assert all(approved[key] == row[key] for key in ("subject", "body", "digest"))
    stored = await context.session.get(
        HrCandidateCorrespondence, UUID(row["id"]), populate_existing=True
    )
    assert stored and stored.prepared_by == context.users["maker"].id
    assert stored.decided_by == context.users["reviewer"].id
    assert row["body"] not in stored.content_encrypted


async def test_hr08_cli_read_and_current_independent_reviewer_preview_only(
    recruitment_context, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    context = recruitment_context
    row = await _offer_decision(context, await _offer(context), "pending_approval", who="submitter")
    application = await _request(
        context, "GET", f"applications/{row['application_id']}", status=200
    )
    # Keep this CLI check read-only; the same real ASGI auth/API serves all reads.
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", context.tokens["reviewer"])
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)
    private = tmp_path / "decision.json"
    private.touch(mode=0o600)
    private.write_text(json.dumps({"status": "approved"}))
    loop = asyncio.get_running_loop()
    methods = []

    async def send(request: httpx.Request) -> httpx.Response:
        methods.append(request.method)
        return await context.client.request(
            request.method,
            request.url.raw_path.decode("ascii"),
            headers=request.headers,
            content=request.content,
        )

    def transport(request: httpx.Request) -> httpx.Response:
        result = asyncio.run_coroutine_threadsafe(send(request), loop).result(timeout=10)
        return httpx.Response(result.status_code, headers=result.headers, content=result.content)

    async def invoke(*args) -> dict:
        stdout, stderr = io.StringIO(), io.StringIO()
        code = await asyncio.to_thread(
            garrisonctl.run,
            ["hr", *args, "--json"],
            transport=httpx.MockTransport(transport),
            stdout=stdout,
            stderr=stderr,
        )
        assert code == 0 and not stderr.getvalue()
        return json.loads(stdout.getvalue())["data"]

    assert (await invoke("offers", "status", "--offer-id", row["id"]))["id"] == row["id"]
    req = await invoke("requisitions", "status", "--requisition-id", application["requisition_id"])
    assert req["status"] == "open"
    preview = await invoke(
        "offers", "decide", "--offer-id", row["id"], "--file", str(private), "--dry-run"
    )
    assert preview["offer"]["updated_at"] == row["updated_at"]
    assert preview["offer"]["version_number"] == row["version_number"]
    assert preview["status"] == "approved" and preview["plan_sha256"]
    assert methods and set(methods) == {"GET"}
    assert (await _request(context, "GET", f"offers/{row['id']}", status=200))[
        "status"
    ] == "pending_approval"
