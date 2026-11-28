"""CE-03: private HR findings and source-reviewed corrections on synthetic PostgreSQL."""

from collections.abc import AsyncIterator
from datetime import date, timedelta
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal, check_database, engine, get_db
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.hr import HrEmployee, HrEmployeePrivate, HrEmploymentPeriod, HrOffboardingCase
from app.models.user import User
from app.services.hr_service import HrService
from app.utils.exceptions import PermissionDeniedException
from app.utils.permissions import BUSINESS_ROLES
from app.utils.security import create_access_token, utc_now
from app.utils.time import business_today

PATH = "/api/v1/hr/employee-data-quality"
pytestmark = pytest.mark.asyncio


@pytest.fixture
async def quality_client() -> AsyncIterator[tuple[httpx.AsyncClient, AsyncSession, User]]:
    await engine.dispose()
    if not await check_database():
        pytest.skip("PostgreSQL is not available")
    # The real request-audit middleware uses its own connection. Persist only
    # the synthetic actor so its FK is visible there; employee writes roll back.
    async with AsyncSessionLocal() as seed_session:
        seeded_actor = User(
            email=f"ce03-{uuid4().hex}@example.com",
            full_name="CE03 Synthetic HR Reviewer",
            role="hr_manager",
            is_active=True,
            must_change_password=False,
        )
        seed_session.add(seeded_actor)
        await seed_session.commit()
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
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
                headers={"Authorization": f"Bearer {token}"},
            ) as client:
                yield client, session, actor
            await session.rollback()
    await engine.dispose()


async def employee(session: AsyncSession, **fields) -> HrEmployee:
    row = HrEmployee(
        employee_code=f"CE03-{uuid4().hex[:12]}",
        first_name="Synthetic",
        last_name="Source",
        full_name="CE03 Synthetic Source",
        employment_status="active",
        join_date=business_today() - timedelta(days=90),
    )
    for key, value in fields.items():
        setattr(row, key, value)
    session.add(row)
    await session.flush()
    session.add(HrEmployeePrivate(employee_id=row.id, date_of_birth=date(1996, 2, 29)))
    await session.flush()
    return row


async def closed_period(
    session: AsyncSession, row: HrEmployee, start: date | None, end: date
) -> None:
    separation = HrOffboardingCase(
        employee_id=row.id, separation_type="resignation", last_working_date=end
    )
    session.add(separation)
    await session.flush()
    session.add(
        HrEmploymentPeriod(
            employee_id=row.id, started_on=start, ended_on=end, separation_case_id=separation.id
        )
    )
    await session.flush()


@pytest.mark.parametrize("issue", ["mismatch", "missing_history", "overlap"])
async def test_review_finds_inconsistent_service_history(quality_client, issue: str) -> None:
    client, session, _ = quality_client
    row = await employee(session)
    assert row.join_date is not None
    session.add(HrEmploymentPeriod(employee_id=row.id, started_on=row.join_date))
    if issue == "mismatch":
        row.join_date += timedelta(days=1)
    else:
        await closed_period(
            session,
            row,
            None if issue == "missing_history" else row.join_date - timedelta(days=30),
            row.join_date - timedelta(days=1) if issue == "missing_history" else row.join_date,
        )
    await session.flush()
    revision = row.record_revision
    response = await client.get(PATH, params={"limit": 100})
    assert response.status_code == 200, response.text
    findings = {item["employee_id"]: item for item in response.json()["items"]}
    assert str(row.id) in findings, f"Missing {issue} service-history finding"
    assert findings[str(row.id)]["issue_codes"] == ["employment_start_unverified"]
    assert row.record_revision == revision  # Review never repairs or guesses a source date.


async def test_review_counts_are_sanitized_stable_and_independent_of_page(quality_client) -> None:
    client, session, _ = quality_client
    baseline = (await client.get(PATH)).json()
    missing = await employee(session, join_date=None)
    private = await session.scalar(
        select(HrEmployeePrivate).where(HrEmployeePrivate.employee_id == missing.id)
    )
    await session.delete(private)
    future = await employee(session, join_date=business_today() + timedelta(days=1))
    private = await session.scalar(
        select(HrEmployeePrivate).where(HrEmployeePrivate.employee_id == future.id)
    )
    private.date_of_birth = business_today() + timedelta(days=1)
    await employee(session)  # Valid legacy employee with no period rows is not an issue.
    await employee(session, join_date=None, deleted_at=utc_now())
    await session.flush()

    response = await client.get(PATH, params={"limit": 1})
    assert response.status_code == 200
    page = response.json()
    assert page["total"] == baseline["total"] + 2
    assert page["issue_counts"] == {
        "missing_birth_date": baseline["issue_counts"]["missing_birth_date"] + 1,
        "future_birth_date": baseline["issue_counts"]["future_birth_date"] + 1,
        "employment_start_unverified": baseline["issue_counts"]["employment_start_unverified"] + 2,
    }
    ids: list[str] = []
    for offset in range(min(page["total"], 2)):
        part = await client.get(PATH, params={"limit": 1, "offset": offset})
        assert part.headers["cache-control"] == "no-store"
        body = part.json()
        assert body["issue_counts"] == page["issue_counts"]
        assert (
            body["items"]
            == (await client.get(PATH, params={"limit": 1, "offset": offset})).json()["items"]
        )
        ids.extend(item["employee_id"] for item in body["items"])
        for item in body["items"]:
            assert set(item) == {
                "employee_id",
                "employee_code",
                "full_name",
                "issue_codes",
                "required_correction",
            }
            assert "1996-02-29" not in str(item)
    assert len(ids) == len(set(ids)) == min(page["total"], 2)
    empty = (await client.get(PATH, params={"offset": page["total"]})).json()
    assert empty["items"] == [] and empty["issue_counts"] == page["issue_counts"]
    for params in ({"limit": 101}, {"limit": 0}, {"offset": -1}):
        assert (await client.get(PATH, params=params)).status_code == 422


async def test_valid_rehire_and_completed_separation_do_not_need_start_correction(quality_client):
    client, session, _ = quality_client
    row = await employee(session)
    assert row.join_date is not None
    await closed_period(
        session, row, row.join_date - timedelta(days=200), row.join_date - timedelta(days=10)
    )
    session.add(HrEmploymentPeriod(employee_id=row.id, started_on=row.join_date))
    former = await employee(
        session, employment_status="resigned", termination_date=business_today() - timedelta(days=5)
    )
    await closed_period(session, former, former.join_date, former.termination_date)
    await session.flush()
    result = (await client.get(PATH, params={"limit": 100})).json()
    assert {str(row.id), str(former.id)}.isdisjoint(item["employee_id"] for item in result["items"])


async def test_completed_separation_still_reports_a_conflicting_last_service_start(quality_client):
    client, session, _ = quality_client
    row = await employee(
        session, employment_status="resigned", termination_date=business_today() - timedelta(days=5)
    )
    assert row.join_date is not None
    await closed_period(session, row, row.join_date - timedelta(days=1), row.termination_date)
    result = (await client.get(PATH, params={"limit": 100})).json()
    findings = {item["employee_id"]: item for item in result["items"]}
    assert str(row.id) in findings
    assert findings[str(row.id)]["issue_codes"] == ["employment_start_unverified"]


@pytest.mark.parametrize("role", sorted((BUSINESS_ROLES - {"hr_manager"}) | {"super_admin"}))
async def test_only_existing_sensitive_hr_permission_can_review_or_correct(quality_client, role):
    client, session, actor = quality_client
    row = await employee(session)
    actor.role = role
    await session.flush()
    denied = await client.get(PATH)
    assert denied.status_code == (401 if role == "super_admin" else 403)
    with pytest.raises(PermissionDeniedException):
        await HrService(session).list_employee_data_quality_issues(20, 0, actor)
    correction = await client.put(
        f"/api/v1/hr/employees/{row.id}/private",
        json={"expected_revision": row.record_revision, "date_of_birth": "1996-02-29"},
    )
    assert correction.status_code == denied.status_code


@pytest.mark.parametrize("state", ["anonymous", "disabled", "deleted"])
async def test_review_requires_a_current_authenticated_actor(quality_client, state):
    client, session, actor = quality_client
    if state == "anonymous":
        client.headers.pop("Authorization")
    elif state == "disabled":
        actor.is_active = False
    else:
        actor.deleted_at = utc_now()
    await session.flush()
    assert (await client.get(PATH)).status_code == 401


async def test_private_source_correction_rejects_future_and_stale_dates(quality_client):
    client, session, actor = quality_client
    row = await employee(session)
    revision = row.record_revision
    url = f"/api/v1/hr/employees/{row.id}/private"
    future = await client.put(
        url,
        json={
            "expected_revision": revision,
            "date_of_birth": (business_today() + timedelta(days=1)).isoformat(),
        },
    )
    assert future.status_code == 422
    assert row.record_revision == revision
    valid = await client.put(
        url, json={"expected_revision": revision, "date_of_birth": "1992-02-29"}
    )
    assert valid.status_code == 200, valid.text
    assert valid.json()["date_of_birth"] == "1992-02-29"
    assert valid.json()["record_revision"] == revision + 1
    stale = await client.put(
        url, json={"expected_revision": revision, "date_of_birth": "1990-01-01"}
    )
    assert stale.status_code == 409 and stale.json()["error_code"] == "REVISION_CONFLICT"
    await session.refresh(row)
    assert row.record_revision == revision + 1 and row.updated_by_id == actor.id
    logs = list(
        await session.scalars(
            select(ActivityLog).where(
                ActivityLog.entity_id == row.id, ActivityLog.action == "hr.employee_private.updated"
            )
        )
    )
    assert len(logs) == 1
    assert logs[0].new_values == {
        "updated_fields": ["date_of_birth"],
        "record_revision": revision + 1,
    }
    assert "1992-02-29" not in str(logs[0].new_values)
