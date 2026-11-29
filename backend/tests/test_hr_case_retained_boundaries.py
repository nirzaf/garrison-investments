"""GARR-78 / 60-finding HR-06: retain the existing dormant opener workflow.

Only synthetic normal create/read/direct-close requests are exercised. Exact
fixture capabilities are not grants, assignments or approved case authority.
Investigation, independent decisions, evidence and appeals remain policy gated.
"""

from collections.abc import AsyncIterator
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app import database
from app.config import get_settings
from app.middleware import audit
from app.models.activity_log import ActivityLog
from app.models.hr import HrCase, HrEmployee
from app.models.user import User
from app.schemas.hr import HrCaseResponse
from app.services.hr_crypto import encrypt_hr_value
from app.utils.security import utc_now
from tests.password_fixtures import hash_fixture_password
from tests.test_cfg15_case_boundaries import case_probe as case_probe
from tests.test_hr import _auth, _client, _login
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool

CASES = "/api/v1/hr/cases"
DETAIL = "synthetic-hr06-private-narrative"
NOTE = "synthetic-hr06-private-resolution"


@pytest.fixture
async def case_context(
    monkeypatch: pytest.MonkeyPatch, case_probe
) -> AsyncIterator[SimpleNamespace]:
    assert await database.check_database(), "HR-06 requires disposable PostgreSQL"
    owner = User(
        id=uuid4(),
        email=f"hr06-{uuid4().hex}@example.com",
        full_name="Synthetic HR06 opener",
        role="hr_manager",
        is_active=True,
        must_change_password=False,
        password_hash=hash_fixture_password("synthetic-hr06-only"),
    )
    employee = HrEmployee(
        id=uuid4(),
        employee_code=f"SYN-HR06-{uuid4().hex[:12]}",
        first_name="Synthetic",
        last_name="Subject",
        full_name="Synthetic Subject",
        employment_status="active",
    )
    owner_employee = HrEmployee(
        id=uuid4(),
        user_id=owner.id,
        employee_code=f"SYN-HR06-OPENER-{uuid4().hex[:8]}",
        first_name="Synthetic",
        last_name="Opener",
        full_name="Synthetic Opener",
        employment_status="active",
    )
    case_probe.add(owner.id)
    async with database.engine.connect() as connection:
        transaction = await connection.begin()
        factory = async_sessionmaker(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        # Preserve normal HTTP authentication and audits inside a disposable
        # outer transaction; only session construction is replaced.
        monkeypatch.setattr(database, "AsyncSessionLocal", factory)
        monkeypatch.setattr(audit, "AsyncSessionLocal", factory)
        try:
            async with factory() as session:
                session.add(owner)
                await session.flush()
                session.add_all([employee, owner_employee])
                await session.commit()
                yield SimpleNamespace(session=session, owner=owner, employee=employee)
        finally:
            await transaction.rollback()


def request_for(context: SimpleNamespace, *, linked: bool = True) -> dict:
    return {
        "case_code": f"SYN-HR06-{uuid4().hex[:12]}",
        "employee_id": str(context.employee.id) if linked else None,
        "case_type": "grievance",
        "title": "Synthetic private HR06 case",
        "details": DETAIL,
    }


async def stored_case(session: AsyncSession, case_id: UUID) -> tuple:
    """Compare every stored column without decrypting or printing its contents."""
    return tuple(
        (await session.execute(select(HrCase.__table__).where(HrCase.id == case_id))).one()
    )


async def domain_events(session: AsyncSession, case_id: UUID) -> list[ActivityLog]:
    return list(
        await session.scalars(
            select(ActivityLog).where(
                ActivityLog.entity_type == "hr_cases",
                ActivityLog.entity_id == case_id,
            )
        )
    )


@pytest.mark.parametrize("linked", (False, True), ids=("without-subject", "linked-subject"))
async def test_hr06_normal_create_read_and_direct_close_remain_private(
    case_context, linked, caplog, capsys
):
    context = case_context
    request = request_for(context, linked=linked)
    async with _client() as client:
        headers = _auth(await _login(client, context.owner.email, "synthetic-hr06-only"))
        opened = await client.post(CASES, json=request, headers=headers)
        assert opened.status_code == 201
        case_id = UUID(opened.json()["id"])
        path = f"{CASES}/{case_id}"
        before = await context.session.get(HrCase, case_id)
        assert before is not None
        original_ciphertext = before.details_encrypted
        assert original_ciphertext and DETAIL not in original_ciphertext
        assert before.status == "open" and before.opened_by_id == context.owner.id
        detail = await client.get(path, headers=headers)
        assert detail.status_code == 200
        assert detail.json()["details_plain"] == DETAIL
        digest = detail.headers["x-hr-case-review"]
        assert digest == HrCaseResponse.model_validate(detail.json()).reviewed_state_sha256()
        closed = await client.post(
            f"{path}/close",
            headers=headers,
            json={"status": "closed", "resolution_notes": NOTE, "expected_state_sha256": digest},
        )
        assert closed.status_code == 200
        assert closed.json()["closed_by_id"] == str(context.owner.id)
        assert closed.json()["closed_at"] is not None
        assert closed.json()["details_plain"] == DETAIL
        assert closed.json()["resolution_notes"] == NOTE
        listing = await client.get(CASES, headers=headers, params={"limit": 1, "offset": 0})
        assert listing.status_code == 200 and listing.json()["total"] == 1
        assert listing.json()["items"][0]["id"] == str(case_id)
        assert listing.json()["items"][0]["details_plain"] is None
        assert listing.json()["items"][0]["resolution_notes"] is None
        assert DETAIL not in listing.text and NOTE not in listing.text
        for response in (opened, detail, closed, listing):
            assert response.headers["cache-control"] == "no-store"
        await context.session.refresh(before)
        assert before.details_encrypted == original_ciphertext
        assert before.resolution_notes.startswith("hr-case-fernet-v1:")
        assert NOTE not in before.resolution_notes
        frozen = await stored_case(context.session, case_id)
        repeated = await client.post(
            f"{path}/close",
            headers=headers,
            json={
                "status": "closed",
                "resolution_notes": "Synthetic later note",
                "expected_state_sha256": HrCaseResponse.model_validate(
                    closed.json()
                ).reviewed_state_sha256(),
            },
        )
        assert repeated.status_code == 409
        assert repeated.json()["error_code"] == "HR_CASE_CLOSED"
        assert await stored_case(context.session, case_id) == frozen
    events = await domain_events(context.session, case_id)
    assert sorted(event.action for event in events) == [
        "hr.case.closed",
        "hr.case.opened",
        "hr.case.read",
    ]
    audit_values = repr(
        [
            (event.old_values, event.new_values, event.comments, event.context_payload)
            for event in events
        ]
    )
    captured = capsys.readouterr()
    assert all(
        value not in audit_values + caplog.text + captured.out + captured.err
        for value in (DETAIL, NOTE, request["title"], request["case_code"])
    )


@pytest.mark.parametrize("note_format", ("plaintext", "encrypted", "absent"))
async def test_hr06_legacy_closed_read_retains_all_original_columns(case_context, note_format):
    context = case_context
    notes = {
        "plaintext": NOTE,
        "encrypted": "hr-case-fernet-v1:" + (encrypt_hr_value(NOTE) or ""),
        "absent": None,
    }
    case = HrCase(
        id=uuid4(),
        **{key: value for key, value in request_for(context).items() if key != "details"},
        details_encrypted=encrypt_hr_value(DETAIL),
        status="closed",
        opened_by_id=context.owner.id,
        closed_by_id=context.owner.id,
        closed_at=utc_now(),
        resolution_notes=notes[note_format],
    )
    # Fixture-only historical row; no live case or historical workflow is edited.
    case.employee_id = context.employee.id
    context.session.add(case)
    await context.session.commit()
    frozen = await stored_case(context.session, case.id)
    async with _client() as client:
        headers = _auth(await _login(client, context.owner.email, "synthetic-hr06-only"))
        detail = await client.get(f"{CASES}/{case.id}", headers=headers)
        assert detail.status_code == 200
        assert detail.json()["resolution_notes"] == (None if note_format == "absent" else NOTE)
        listing = await client.get(CASES, headers=headers)
        assert listing.status_code == 200
        assert listing.json()["items"][0]["resolution_notes"] is None
        assert DETAIL not in listing.text and NOTE not in listing.text
        for response in (detail, listing):
            assert response.headers["cache-control"] == "no-store"
    assert await stored_case(context.session, case.id) == frozen
    assert [event.action for event in await domain_events(context.session, case.id)] == [
        "hr.case.read"
    ]


@pytest.mark.parametrize(
    ("digest", "status", "error"),
    ((None, 422, None), ("invalid", 422, None), ("0" * 64, 409, "HR_CASE_REVIEW_STALE")),
    ids=("missing-review", "malformed-review", "stale-review"),
)
async def test_hr06_rejected_direct_close_preserves_case_and_domain_audit(
    case_context, digest, status, error
):
    context = case_context
    async with _client() as client:
        headers = _auth(await _login(client, context.owner.email, "synthetic-hr06-only"))
        opened = await client.post(CASES, json=request_for(context), headers=headers)
        assert opened.status_code == 201
        case_id = UUID(opened.json()["id"])
        frozen = await stored_case(context.session, case_id)
        event_ids = {event.id for event in await domain_events(context.session, case_id)}
        payload = {"status": "closed"}
        if digest is not None:
            payload["expected_state_sha256"] = digest
        rejected = await client.post(f"{CASES}/{case_id}/close", json=payload, headers=headers)
        assert rejected.status_code == status
        if error:
            assert rejected.json()["error_code"] == error
        assert rejected.headers["cache-control"] == "no-store"
        assert DETAIL not in rejected.text
    assert await stored_case(context.session, case_id) == frozen
    assert {event.id for event in await domain_events(context.session, case_id)} == event_ids


async def test_hr06_duplicate_create_keeps_original_ciphertext_and_single_open_audit(case_context):
    context = case_context
    request = request_for(context)
    async with _client() as client:
        headers = _auth(await _login(client, context.owner.email, "synthetic-hr06-only"))
        opened = await client.post(CASES, json=request, headers=headers)
        assert opened.status_code == 201
        case_id = UUID(opened.json()["id"])
        frozen = await stored_case(context.session, case_id)
        duplicate = await client.post(CASES, json=request, headers=headers)
        assert duplicate.status_code == 409
        assert duplicate.json()["error_code"] == "CASE_EXISTS"
        assert duplicate.headers["cache-control"] == "no-store"
        assert DETAIL not in duplicate.text and request["case_code"] not in duplicate.text
    assert await stored_case(context.session, case_id) == frozen
    assert (
        await context.session.scalar(
            select(func.count()).select_from(HrCase).where(HrCase.case_code == request["case_code"])
        )
        == 1
    )
    assert [event.action for event in await domain_events(context.session, case_id)] == [
        "hr.case.opened"
    ]


async def test_hr06_missing_vault_key_creates_no_case_or_domain_audit(case_context, monkeypatch):
    context = case_context
    request = request_for(context)
    async with _client() as client:
        headers = _auth(await _login(client, context.owner.email, "synthetic-hr06-only"))
        monkeypatch.setenv("HR_ENCRYPTION_KEY", "")
        get_settings.cache_clear()
        rejected = await client.post(CASES, json=request, headers=headers)
        assert rejected.status_code == 503
        assert rejected.json()["error_code"] == "HR_ENCRYPTION_UNAVAILABLE"
        assert rejected.headers["cache-control"] == "no-store"
        assert DETAIL not in rejected.text
    assert (
        await context.session.scalar(
            select(func.count()).select_from(HrCase).where(HrCase.case_code == request["case_code"])
        )
        == 0
    )
    assert (
        await context.session.scalar(
            select(func.count())
            .select_from(ActivityLog)
            .where(ActivityLog.entity_type == "hr_cases", ActivityLog.user_id == context.owner.id)
        )
        == 0
    )
