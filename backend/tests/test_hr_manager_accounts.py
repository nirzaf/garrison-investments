"""CFG-07 manager/account review uses synthetic data in disposable PostgreSQL."""

from collections.abc import AsyncIterator
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal, check_database, engine, get_db
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.hr import HrEmployee, HrLeaveRequest, HrLeaveType
from app.models.project_member import ProjectMember
from app.models.user import User
from app.services.hr_service import HrService
from app.services.hr_workforce_service import HrWorkforceService
from app.utils.exceptions import AppException, PermissionDeniedException
from app.utils.permissions import BUSINESS_ROLES
from app.utils.security import create_access_token, utc_now
from app.utils.time import business_today

REVIEW = "/api/v1/hr/manager-account-review"
pytestmark = pytest.mark.asyncio


@pytest.fixture
async def manager_client() -> AsyncIterator[tuple[httpx.AsyncClient, AsyncSession, User]]:
    await engine.dispose()
    if not await check_database():
        pytest.skip("PostgreSQL is not available")
    async with AsyncSessionLocal() as seed:
        seeded_actor = User(
            email=f"cfg07-{uuid4().hex}@example.com", full_name="Synthetic HR Reviewer",
            role="hr_manager", is_active=True, must_change_password=False,
        )
        seed.add(seeded_actor)
        await seed.commit()
        actor_id = seeded_actor.id
    async with engine.connect() as connection, connection.begin():
        async with AsyncSession(
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            actor = await session.get(User, actor_id)
            assert actor is not None

            async def test_session() -> AsyncIterator[AsyncSession]:
                yield session

            app = create_app()
            app.dependency_overrides[get_db] = test_session
            token, _ = create_access_token(actor.id, actor.role)
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver",
                headers={"Authorization": f"Bearer {token}"},
            ) as client:
                yield client, session, actor
            await session.rollback()
    await engine.dispose()


async def employee(session: AsyncSession, **fields) -> HrEmployee:
    row = HrEmployee(
        employee_code=f"CFG07-{uuid4().hex[:12]}", first_name="Synthetic",
        last_name="Employee", full_name="Synthetic Employee", employment_status="active",
    )
    for key, value in fields.items():
        setattr(row, key, value)
    session.add(row)
    await session.flush()
    return row


async def test_cycle_after_the_old_depth_limit_is_rejected(manager_client) -> None:
    _, session, _ = manager_client
    subject = await employee(session)
    cursor = subject
    # The proposed manager chain returns to the subject after more than 200 links.
    for _ in range(205):
        cursor = await employee(session, manager_employee_id=cursor.id)
    with pytest.raises(AppException) as failure:
        await HrService(session)._validate_manager_assignment(subject.id, cursor.id)
    assert failure.value.status_code == 422
    assert failure.value.error_code == "MANAGER_CYCLE_DETECTED"


async def test_review_returns_mapping_and_unresolved_counts_without_private_data(
    manager_client,
) -> None:
    client, session, actor = manager_client
    manager = await employee(session, user_id=actor.id, work_email=actor.email)
    report = await employee(session, manager_employee_id=manager.id)
    response = await client.get(REVIEW, params={"employee_id": str(report.id)})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["total"] == 1
    assert body["unresolved"] == 1
    rows = {row["employee_id"]: row for row in body["items"]}
    assert rows[str(report.id)]["manager_user_id"] == str(actor.id)
    assert rows[str(report.id)]["manager_account_role"] == "hr_manager"
    assert rows[str(report.id)]["issue_codes"] == ["account_unlinked"]
    assert body["issue_counts"]["manager_missing"] == 0
    assert body["issue_counts"]["account_unlinked"] == 1
    assert actor.email not in response.text
    assert "work_email" not in response.text and "join_date" not in response.text
    assert manager.line_manager_reviewer_id is None
    assert report.line_manager_reviewer_id is None


async def account(session: AsyncSession, **fields) -> User:
    row = User(
        email=f"cfg07-{uuid4().hex}@example.com", full_name="Synthetic Account",
        role="quantity_surveyor", is_active=True, must_change_password=False,
    )
    for key, value in fields.items():
        setattr(row, key, value)
    session.add(row)
    await session.flush()
    return row


@pytest.mark.parametrize("case,code", [
    ("manager_missing", "manager_missing"),
    ("manager_separated", "manager_ineligible"),
    ("manager_deleted", "manager_ineligible"),
    ("manager_unlinked", "manager_account_unlinked"),
    ("manager_inactive", "manager_account_inactive"),
    ("manager_account_deleted", "manager_account_inactive"),
    ("manager_technical", "manager_account_role_ineligible"),
    ("manager_retired", "manager_account_role_ineligible"),
    ("manager_identity", "manager_account_identity_mismatch"),
    ("subject_unlinked", "account_unlinked"),
    ("subject_inactive", "account_inactive"),
    ("subject_account_deleted", "account_inactive"),
    ("subject_technical", "account_role_ineligible"),
    ("subject_identity", "account_identity_mismatch"),
    ("cycle", "reporting_cycle"),
    ("self", "reviewer_conflict"),
    ("maker", "reviewer_conflict"),
])
async def test_review_detects_current_manager_and_account_gaps(manager_client, case, code) -> None:
    client, session, actor = manager_client
    manager_user = await account(session)
    worker = await account(session)
    manager = await employee(session, user_id=manager_user.id, work_email=manager_user.email)
    subject = await employee(
        session, user_id=worker.id, work_email=worker.email, manager_employee_id=manager.id,
    )
    if case == "manager_missing":
        subject.manager_employee_id = None
    elif case == "manager_separated":
        manager.employment_status = "resigned"
    elif case == "manager_deleted":
        manager.deleted_at = utc_now()
    elif case == "manager_unlinked":
        manager.user_id = None
    elif case == "manager_inactive":
        manager_user.is_active = False
    elif case == "manager_account_deleted":
        manager_user.deleted_at = utc_now()
    elif case == "manager_technical":
        manager_user.role = "super_admin"
    elif case == "manager_retired":
        manager_user.role = "project_manager"
    elif case == "manager_identity":
        manager.work_email = "different-synthetic@example.com"
    elif case == "subject_unlinked":
        subject.user_id = None
    elif case == "subject_inactive":
        worker.is_active = False
    elif case == "subject_account_deleted":
        worker.deleted_at = utc_now()
    elif case == "subject_technical":
        worker.role = "super_admin"
    elif case == "subject_identity":
        subject.work_email = None
    elif case == "cycle":
        manager.manager_employee_id = subject.id
    elif case == "self":
        subject.manager_employee_id = subject.id
    elif case == "maker":
        leave_type = HrLeaveType(code=f"CFG07-{uuid4().hex[:12]}", name="Synthetic private type")
        session.add(leave_type)
        await session.flush()
        day = business_today() + timedelta(days=10)
        session.add(HrLeaveRequest(
            employee_id=subject.id, leave_type_id=leave_type.id, start_date=day, end_date=day,
            days_requested=Decimal("1"), status="submitted", requested_by_id=manager_user.id,
            reason="Synthetic confidential reason",
        ))
    await session.flush()
    revisions = (subject.record_revision, manager.record_revision)
    memberships = await session.scalar(select(func.count()).select_from(ProjectMember))
    domain_audits = select(func.count()).select_from(ActivityLog).where(
        ActivityLog.action.like("hr.%"),
    )
    audits = await session.scalar(domain_audits)
    response = await client.get(REVIEW, params={"employee_id": str(subject.id)})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == body["unresolved"] == 1
    assert body["issue_counts"][code] == 1
    assert code in body["items"][0]["issue_codes"]
    assert body["items"][0]["pending_maker_conflicts"] == (1 if case == "maker" else 0)
    assert (subject.record_revision, manager.record_revision) == revisions
    assert subject.line_manager_reviewer_id is None and manager.line_manager_reviewer_id is None
    assert await session.scalar(select(func.count()).select_from(ProjectMember)) == memberships
    # The ordinary API access audit remains enabled; the review writes no HR domain changes.
    assert await session.scalar(domain_audits) == audits
    for private in (worker.email, manager_user.email, "Synthetic confidential reason", "join_date"):
        assert private not in response.text
    assert actor.role == "hr_manager"


async def test_review_pagination_empty_counts_and_query_budget(manager_client) -> None:
    client, session, _ = manager_client
    manager = await employee(session)
    await employee(session, manager_employee_id=manager.id)
    # Count service SQL, excluding the authentication and separate request-audit connections.
    statements = []

    def capture(conn, cursor, statement, parameters, context, many):
        if "manager_account_findings" in statement:
            statements.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        first = (await client.get(REVIEW, params={"limit": 1})).json()
        second = (await client.get(REVIEW, params={"limit": 1, "offset": 1})).json()
        empty = (await client.get(REVIEW, params={"limit": 1, "offset": first["total"]})).json()
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)
    assert len(statements) == 3
    assert first["total"] >= 2 and len(first["items"]) == len(second["items"]) == 1
    assert first["items"][0]["employee_id"] != second["items"][0]["employee_id"]
    assert empty["items"] == []
    for key in ("total", "unresolved", "issue_counts"):
        assert first[key] == second[key] == empty[key]
    absent = (await client.get(REVIEW, params={"employee_id": str(uuid4())})).json()
    assert absent["total"] == absent["unresolved"] == 0 and absent["items"] == []
    assert all(count == 0 for count in absent["issue_counts"].values())


@pytest.mark.parametrize("role", sorted(BUSINESS_ROLES | {"super_admin", "project_manager"}))
async def test_review_is_sensitive_hr_only_at_endpoint_and_service(manager_client, role) -> None:
    client, session, actor = manager_client
    actor.role = role
    await session.flush()
    response = await client.get(REVIEW)
    if role == "hr_manager":
        assert response.status_code == 200, response.text
    else:
        assert response.status_code in {401, 403}
        with pytest.raises(AppException):
            await HrService(session).review_manager_accounts(1, 0, actor)


@pytest.mark.parametrize("state", ["inactive", "deleted"])
async def test_disabled_hr_actor_cannot_read_review(manager_client, state) -> None:
    client, session, actor = manager_client
    if state == "inactive":
        actor.is_active = False
    else:
        actor.deleted_at = utc_now()
    await session.flush()
    assert (await client.get(REVIEW)).status_code == 401
    with pytest.raises(PermissionDeniedException):
        await HrService(session).review_manager_accounts(1, 0, actor)


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 101}, {"offset": -1}, {"employee_id": "bad"},
])
async def test_review_rejects_invalid_bounds(manager_client, params) -> None:
    client, _, _ = manager_client
    assert (await client.get(REVIEW, params=params)).status_code == 422


@pytest.mark.parametrize("role", sorted(BUSINESS_ROLES))
async def test_direct_manager_routing_uses_current_business_account_without_advisory(
    manager_client, role,
) -> None:
    _, session, actor = manager_client
    manager_user = await account(session, role=role)
    worker = await account(session)
    manager = await employee(session, user_id=manager_user.id, work_email=manager_user.email)
    subject = await employee(
        session, user_id=worker.id, work_email=worker.email, manager_employee_id=manager.id,
    )
    route = await HrWorkforceService(session)._resolve_leave_route(subject, actor.id)
    assert route == ("supervisor", manager_user.id, None, None)
    reviewed = await HrService(session).review_manager_accounts(1, 0, actor, employee_id=subject.id)
    assert reviewed.unresolved == 0 and reviewed.items[0].issue_codes == []
    assert subject.line_manager_reviewer_id is None
    # A manager who made the request cannot decide it; current routing falls back to HR.
    conflict = await HrWorkforceService(session)._resolve_leave_route(subject, manager_user.id)
    assert conflict[:3] == ("hr_fallback", None, "manager_ineligible")


async def test_existing_cycle_is_detected_for_new_employees_and_descendants(manager_client) -> None:
    client, session, _ = manager_client
    first = await employee(session)
    second = await employee(session, manager_employee_id=first.id)
    first.manager_employee_id = second.id
    descendant = await employee(session, manager_employee_id=first.id)
    await session.flush()
    with pytest.raises(AppException) as failure:
        await HrService(session)._validate_manager_assignment(None, first.id)
    assert failure.value.error_code == "MANAGER_CYCLE_DETECTED"
    response = await client.get(REVIEW, params={"employee_id": str(descendant.id)})
    assert response.status_code == 200
    assert "reporting_cycle" in response.json()["items"][0]["issue_codes"]
