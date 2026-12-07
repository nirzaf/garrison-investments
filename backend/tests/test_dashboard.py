from collections.abc import AsyncIterator
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal, engine, get_db
from app.main import create_app
from app.models.document import Document, DocumentVersion
from app.models.hr import HrEmployee, HrEmployeePrivate, HrEmploymentPeriod, HrOffboardingCase
from app.models.user import User
from app.services.auth_service import TECHNICAL_ACCESS_TOKEN
from app.utils.permissions import BUSINESS_ROLES
from app.utils.security import create_access_token, utc_now
from app.utils.time import business_today
from tests.test_daily_reports import (
    create_test_client,
    create_user,
    login_for_token,
    project_payload,
    report_payload,
    setup_project_team,
    skip_if_database_unavailable,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


async def test_dashboard_summary_counts_pending_reports_and_notifications() -> None:
    await skip_if_database_unavailable()

    async with create_test_client() as client:
        setup = await setup_project_team(client)
        report = (
            await client.post(
                "/api/v1/reports",
                json={
                    **report_payload(setup["project_id"], setup["supervisor_update_id"]),
                    "material_consumption": [],
                },
                headers={"Authorization": f"Bearer {setup['engineer_token']}"},
            )
        ).json()
        await client.post(
            f"/api/v1/reports/{report['id']}/submit",
            headers={"Authorization": f"Bearer {setup['engineer_token']}"},
        )

        response = await client.get(
            "/api/v1/dashboard/summary",
            headers={"Authorization": f"Bearer {setup['manager_token']}"},
        )

        assert response.status_code == 200
        summary = response.json()
        assert summary["active_projects"] == 1
        assert summary["pending_reports"] == 1
        assert summary["approved_reports"] == 0
        assert summary["unread_notifications"] >= 1

        manager = {"Authorization": f"Bearer {setup['manager_token']}"}
        approved = await client.post(
            f"/api/v1/reports/{report['id']}/approve",
            json={"comments": "Synthetic progress verified.", "target_covered": True},
            headers=manager,
        )
        assert approved.status_code == 200, approved.text
        updated = await client.get("/api/v1/dashboard/summary", headers=manager)
        assert updated.status_code == 200, updated.text
        assert updated.json()["pending_reports"] == 0
        assert updated.json()["approved_reports"] == 1


async def test_dashboard_pending_document_count_uses_document_scope_and_classification() -> None:
    await skip_if_database_unavailable()

    async with create_test_client() as client:
        setup = await setup_project_team(client)
        quantity_surveyor_email, quantity_surveyor_password = await create_user(
            "quantity_surveyor"
        )
        quantity_surveyor_token = await login_for_token(
            client, quantity_surveyor_email, quantity_surveyor_password
        )
        quantity_surveyor_headers = {"Authorization": f"Bearer {quantity_surveyor_token}"}
        quantity_surveyor_before = await client.get(
            "/api/v1/dashboard/summary", headers=quantity_surveyor_headers
        )
        assert quantity_surveyor_before.status_code == 200, quantity_surveyor_before.text
        foreign_project = await client.post(
            "/api/v1/projects",
            json={**project_payload(), "status": "active"},
            headers={"Authorization": f"Bearer {setup['op_token']}"},
        )
        assert foreign_project.status_code == 201, foreign_project.text
        director_email, director_password = await create_user("managing_director")
        director_token = await login_for_token(client, director_email, director_password)
        company_before = await client.get(
            "/api/v1/dashboard/summary",
            headers={"Authorization": f"Bearer {director_token}"},
        )
        assert company_before.status_code == 200, company_before.text

        async with AsyncSessionLocal() as session:
            operational = Document(
                title="Synthetic operational project document",
                document_type="specification",
                classification="operational",
                project_id=UUID(setup["project_id"]),
                status="pending_approval",
                metadata_json={},
            )
            restricted = [
                Document(
                    title=f"Synthetic restricted {kind}",
                    document_type=document_type,
                    classification=classification,
                    project_id=UUID(setup["project_id"]),
                    status="pending_approval",
                    metadata_json={},
                )
                for kind, document_type, classification in [
                    ("unclassified", "specification", "unclassified"),
                    ("financial", "specification", "financial"),
                    ("invoice", " InVoice ", "operational"),
                ]
            ]
            version_restricted = Document(
                title="Synthetic version-restricted document",
                document_type="specification",
                classification="operational",
                project_id=UUID(setup["project_id"]),
                status="pending_approval",
                metadata_json={},
            )
            foreign_operational = Document(
                title="Synthetic foreign project document",
                document_type="specification",
                classification="operational",
                project_id=UUID(foreign_project.json()["id"]),
                status="pending_approval",
                metadata_json={},
            )
            company_operational = Document(
                title="Synthetic company document",
                document_type="specification",
                classification="operational",
                project_id=None,
                status="pending_approval",
                metadata_json={},
            )
            deleted = Document(
                title="Synthetic deleted document",
                document_type="specification",
                classification="operational",
                project_id=UUID(setup["project_id"]),
                status="pending_approval",
                metadata_json={},
            )
            deleted.deleted_at = datetime.now().astimezone()
            approved = Document(
                title="Synthetic approved document",
                document_type="specification",
                classification="operational",
                project_id=UUID(setup["project_id"]),
                status="active",
                metadata_json={},
            )
            session.add_all(
                [
                    operational,
                    *restricted,
                    version_restricted,
                    foreign_operational,
                    company_operational,
                    deleted,
                    approved,
                ]
            )
            await session.flush()
            session.add(
                DocumentVersion(
                    document_id=version_restricted.id,
                    version=1,
                    status="pending_approval",
                    classification="unclassified",
                    storage_path=f"synthetic/{version_restricted.id}/v1",
                    original_name="reviewed.pdf",
                    mime_type="application/pdf",
                    size_bytes=1,
                )
            )
            await session.commit()

        scoped = await client.get(
            "/api/v1/dashboard/summary",
            headers={"Authorization": f"Bearer {setup['supervisor_token']}"},
        )
        company = await client.get(
            "/api/v1/dashboard/summary",
            headers={"Authorization": f"Bearer {director_token}"},
        )
        assert scoped.status_code == 200, scoped.text
        assert company.status_code == 200, company.text
        assert scoped.json()["pending_documents"] == 1
        quantity_surveyor = await client.get(
            "/api/v1/dashboard/summary", headers=quantity_surveyor_headers
        )
        assert quantity_surveyor.status_code == 200, quantity_surveyor.text
        assert quantity_surveyor.json()["active_projects"] == (
            quantity_surveyor_before.json()["active_projects"] + 1
        )
        assert quantity_surveyor.json()["pending_documents"] == (
            quantity_surveyor_before.json()["pending_documents"] + 2
        )
        # The shared disposable test DB may already contain synthetic documents
        # from earlier modules. Assert only this test's visible contribution.
        assert company.json()["pending_documents"] == company_before.json()[
            "pending_documents"
        ] + 7


async def test_celebration_cards_are_minimal_paginated_and_business_role_scoped() -> None:
    await skip_if_database_unavailable()
    today = business_today()
    birthday_in_window = today + timedelta(days=6)
    birthday_outside = today + timedelta(days=7)
    anniversary_outside = today + timedelta(days=30)
    birthday_after_termination = today + timedelta(days=2)

    async with AsyncSessionLocal() as session:
        birthday_employee = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Upcoming",
            last_name="Birthday",
            full_name="Upcoming Birthday Synthetic",
            employment_status="active",
            join_date=today - timedelta(days=365 * 5),
        )
        birthday_outside_employee = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Outside",
            last_name="Birthday",
            full_name="Outside Birthday Synthetic",
            employment_status="active",
            join_date=today - timedelta(days=365 * 5),
        )
        anniversary_employee = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Upcoming",
            last_name="Anniversary",
            full_name="Upcoming Anniversary Synthetic",
            employment_status="active",
            join_date=date(today.year - 3, today.month, today.day),
        )
        anniversary_outside_employee = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Outside",
            last_name="Anniversary",
            full_name="Outside Anniversary Synthetic",
            employment_status="active",
            join_date=date(
                anniversary_outside.year - 2,
                anniversary_outside.month,
                anniversary_outside.day,
            ),
        )
        future_dob_employee = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Future",
            last_name="DOB",
            full_name="Future DOB Synthetic",
            employment_status="active",
            join_date=today - timedelta(days=365),
        )
        future_join_employee = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Future",
            last_name="Join",
            full_name="Future Join Synthetic",
            employment_status="active",
            join_date=today + timedelta(days=1),
        )
        departed_before_birthday = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Departed",
            last_name="Birthday",
            full_name="Departed Before Birthday Synthetic",
            employment_status="active",
            join_date=today - timedelta(days=365),
            termination_date=birthday_after_termination - timedelta(days=1),
        )
        departed_before_anniversary = HrEmployee(
            employee_code=f"CE-{uuid4().hex[:10]}",
            first_name="Departed",
            last_name="Anniversary",
            full_name="Departed Before Anniversary Synthetic",
            employment_status="active",
            join_date=date(
                birthday_after_termination.year - 2,
                birthday_after_termination.month,
                birthday_after_termination.day,
            ),
            termination_date=birthday_after_termination - timedelta(days=1),
        )
        session.add_all(
            [
                birthday_employee,
                birthday_outside_employee,
                anniversary_employee,
                anniversary_outside_employee,
                future_dob_employee,
                future_join_employee,
                departed_before_birthday,
                departed_before_anniversary,
            ]
        )
        await session.flush()
        session.add_all(
            [
                HrEmployeePrivate(
                    employee_id=birthday_employee.id,
                    date_of_birth=date(1980, birthday_in_window.month, birthday_in_window.day),
                ),
                HrEmployeePrivate(
                    employee_id=birthday_outside_employee.id,
                    date_of_birth=date(1980, birthday_outside.month, birthday_outside.day),
                ),
                HrEmployeePrivate(
                    employee_id=future_dob_employee.id,
                    date_of_birth=date(
                        today.year + 1, birthday_in_window.month, birthday_in_window.day
                    ),
                ),
                HrEmployeePrivate(
                    employee_id=future_join_employee.id,
                    date_of_birth=date(1980, birthday_in_window.month, birthday_in_window.day),
                ),
                HrEmployeePrivate(
                    employee_id=departed_before_birthday.id,
                    date_of_birth=date(
                        1980, birthday_after_termination.month, birthday_after_termination.day
                    ),
                ),
            ]
        )
        await session.commit()

    async with create_test_client() as client:
        for role in sorted(BUSINESS_ROLES):
            email, password = await create_user(role)
            token = await login_for_token(client, email, password)
            headers = {"Authorization": f"Bearer {token}"}
            birthdays = await client.get("/api/v1/dashboard/birthdays", headers=headers)
            anniversaries = await client.get("/api/v1/dashboard/anniversaries", headers=headers)
            assert birthdays.status_code == 200, birthdays.text
            assert anniversaries.status_code == 200, anniversaries.text
            assert birthdays.headers["cache-control"] == "private, no-store"
            birthday_names = {item["name"] for item in birthdays.json()["items"]}
            assert "Upcoming Birthday Synthetic" in birthday_names
            assert "Outside Birthday Synthetic" not in birthday_names
            assert "Future DOB Synthetic" not in birthday_names
            assert "Future Join Synthetic" not in birthday_names
            assert "Departed Before Birthday Synthetic" not in birthday_names
            birthday_item = next(
                item
                for item in birthdays.json()["items"]
                if item["name"] == "Upcoming Birthday Synthetic"
            )
            assert set(birthday_item) == {"name", "day", "month"}
            anniversary_names = {item["name"] for item in anniversaries.json()["items"]}
            assert "Upcoming Anniversary Synthetic" in anniversary_names
            assert "Outside Anniversary Synthetic" not in anniversary_names
            assert "Departed Before Anniversary Synthetic" not in anniversary_names
            anniversary_item = next(
                item
                for item in anniversaries.json()["items"]
                if item["name"] == "Upcoming Anniversary Synthetic"
            )
            assert anniversary_item["completed_years"] == 3
            assert set(anniversary_item) == {"name", "day", "month", "completed_years"}
            page = await client.get("/api/v1/dashboard/birthdays?limit=1&offset=0", headers=headers)
            assert page.status_code == 200
            assert page.json()["limit"] == 1 and page.json()["offset"] == 0
        assert (await client.get("/api/v1/dashboard/birthdays")).status_code == 401
        assert (await client.get("/api/v1/dashboard/anniversaries")).status_code == 401


async def test_employee_data_quality_review_is_private_and_does_not_return_source_dates() -> None:
    await skip_if_database_unavailable()
    today = business_today()
    async with AsyncSessionLocal() as session:
        missing = HrEmployee(
            employee_code=f"DQ-{uuid4().hex[:10]}",
            first_name="Missing",
            last_name="Birthdate",
            full_name="Missing Birthdate Synthetic",
            employment_status="active",
            join_date=today - timedelta(days=90),
        )
        future = HrEmployee(
            employee_code=f"DQ-{uuid4().hex[:10]}",
            first_name="Future",
            last_name="Source",
            full_name="Future Source Synthetic",
            employment_status="active",
            join_date=today + timedelta(days=1),
        )
        session.add_all([missing, future])
        await session.flush()
        session.add(
            HrEmployeePrivate(
                employee_id=future.id,
                date_of_birth=today + timedelta(days=1),
            )
        )
        await session.commit()

    async with create_test_client() as client:
        hr_email, hr_password = await create_user("hr_manager")
        supervisor_email, supervisor_password = await create_user("site_supervisor")
        hr_headers = {
            "Authorization": f"Bearer {await login_for_token(client, hr_email, hr_password)}"
        }
        supervisor_headers = {
            "Authorization": (
                f"Bearer {await login_for_token(client, supervisor_email, supervisor_password)}"
            )
        }
        path = "/api/v1/hr/employee-data-quality"
        response = await client.get(path, params={"limit": 100}, headers=hr_headers)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        by_name = {item["full_name"]: item for item in response.json()["items"]}
        assert "missing_birth_date" in by_name["Missing Birthdate Synthetic"]["issue_codes"]
        assert "employment_start_unverified" in by_name["Future Source Synthetic"]["issue_codes"]
        assert "future_birth_date" in by_name["Future Source Synthetic"]["issue_codes"]
        assert not (
            {"date_of_birth", "join_date", "birth_year"} & set(by_name["Future Source Synthetic"])
        )
        first_page = await client.get(path, params={"limit": 1, "offset": 0}, headers=hr_headers)
        assert first_page.status_code == 200
        assert len(first_page.json()["items"]) == 1
        assert first_page.json()["total"] >= 2
        empty_page = await client.get(
            path,
            params={"limit": 1, "offset": first_page.json()["total"]},
            headers=hr_headers,
        )
        assert empty_page.status_code == 200
        assert empty_page.json()["items"] == []
        assert (await client.get(path, headers=supervisor_headers)).status_code == 403


@pytest.fixture
async def celebration_client() -> AsyncIterator[tuple[httpx.AsyncClient, AsyncSession, User]]:
    """Use real authentication/SQL with rollback-only synthetic employee records."""
    await skip_if_database_unavailable()
    async with AsyncSessionLocal() as session:
        actor = User(
            id=uuid4(),
            email=f"ce02-{uuid4().hex}@example.com",
            full_name="CE02 Synthetic Manager",
            role="group_project_manager",
            is_active=True,
            must_change_password=False,
        )
        session.add(actor)
        await session.flush()
        token, _ = create_access_token(actor.id, actor.role)

        async def test_session() -> AsyncIterator[AsyncSession]:
            yield session

        app = create_app()
        app.dependency_overrides[get_db] = test_session
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
            headers={"Authorization": f"Bearer {token}"},
        ) as client:
            yield client, session, actor
        await session.rollback()


async def _celebration_employee(
    session: AsyncSession,
    name: str,
    *,
    join_date: date | None,
    birth_date: date | None = None,
    employment_status: str = "active",
    termination_date: date | None = None,
    deleted: bool = False,
) -> HrEmployee:
    employee = HrEmployee(
        id=uuid4(),
        employee_code=f"CE02-{uuid4().hex[:10]}",
        first_name="Synthetic",
        last_name="Celebration",
        full_name=name,
        employment_status=employment_status,
        join_date=join_date,
        termination_date=termination_date,
        deleted_at=utc_now() if deleted else None,
    )
    session.add(employee)
    await session.flush()
    session.add(HrEmployeePrivate(employee_id=employee.id, date_of_birth=birth_date))
    await session.flush()
    return employee


@pytest.mark.parametrize(
    ("today", "expected_dates"),
    [
        (date(2027, 2, 28), [("Feb 28", 2, 28), ("Feb 29", 2, 28), ("Mar 1", 3, 1)]),
        (date(2027, 3, 1), [("Mar 1", 3, 1)]),
        (date(2028, 2, 28), [("Feb 28", 2, 28), ("Feb 29", 2, 29), ("Mar 1", 3, 1)]),
        (date(2028, 2, 29), [("Feb 29", 2, 29), ("Mar 1", 3, 1)]),
        (date(2028, 3, 1), [("Mar 1", 3, 1)]),
        (date(2100, 2, 28), [("Feb 28", 2, 28), ("Feb 29", 2, 28), ("Mar 1", 3, 1)]),
        (date(2000, 2, 28), [("Feb 28", 2, 28), ("Feb 29", 2, 29), ("Mar 1", 3, 1)]),
        (date(2027, 12, 31), [("Dec 31", 12, 31), ("Jan 1", 1, 1)]),
        (date(2028, 1, 1), [("Jan 1", 1, 1)]),
    ],
)
async def test_celebration_calendar_boundaries(
    celebration_client: tuple[httpx.AsyncClient, AsyncSession, User],
    monkeypatch: pytest.MonkeyPatch,
    today: date,
    expected_dates: list[tuple[str, int, int]],
) -> None:
    client, session, _ = celebration_client
    monkeypatch.setattr("app.services.dashboard_service.business_today", lambda: today)
    prefix = f"CE02-{uuid4().hex} "
    for label, month, day in [
        ("Feb 28", 2, 28),
        ("Feb 29", 2, 29),
        ("Mar 1", 3, 1),
        ("Dec 31", 12, 31),
        ("Jan 1", 1, 1),
    ]:
        await _celebration_employee(
            session,
            prefix + label,
            join_date=date(1996, month, day),
            birth_date=date(1988, month, day),
        )
    for kind in ("birthdays", "anniversaries"):
        response = await client.get(f"/api/v1/dashboard/{kind}", params={"limit": 100})
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "private, no-store"
        expected = []
        for label, month, day in expected_dates:
            item = {"name": prefix + label, "day": day, "month": month}
            if kind == "anniversaries":
                occurrence_year = today.year + (month < today.month)
                item["completed_years"] = occurrence_year - 1996
            expected.append(item)
        assert [
            item for item in response.json()["items"] if item["name"].startswith(prefix)
        ] == expected


async def test_celebrations_employment_dates_status_and_termination_boundaries(
    celebration_client: tuple[httpx.AsyncClient, AsyncSession, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, session, _ = celebration_client
    today = date(2027, 6, 1)
    monkeypatch.setattr("app.services.dashboard_service.business_today", lambda: today)
    prefix = f"CE02-{uuid4().hex} "
    common: dict = {"join_date": date(2023, 6, 4), "birth_date": date(1988, 6, 4)}
    cases: list[tuple[str, dict, bool, int | None]] = [
        ("Active", {}, True, 4),
        ("Probation", {"employment_status": "on_probation"}, True, 4),
        ("On leave", {"employment_status": "on_leave"}, True, 4),
        ("Notice", {"employment_status": "notice_period"}, True, 4),
        ("Inactive", {"employment_status": "inactive"}, False, None),
        ("Draft", {"employment_status": "draft"}, False, None),
        ("Terminated", {"employment_status": "terminated"}, False, None),
        ("Deleted", {"deleted": True}, False, None),
        ("Null join", {"join_date": None}, False, None),
        ("Future join", {"join_date": date(2027, 6, 4)}, False, None),
        ("Null DOB", {"birth_date": None}, False, 4),
        ("Future DOB", {"birth_date": date(2028, 6, 4)}, False, 4),
        ("First anniversary", {"join_date": date(2026, 6, 4)}, True, 1),
        ("Joined today", {"join_date": today}, True, None),
        ("Inconsistent dates", {"termination_date": date(2023, 6, 3)}, False, None),
        ("Terminates before", {"termination_date": date(2027, 6, 3)}, False, None),
        ("Terminates on", {"termination_date": date(2027, 6, 4)}, True, 4),
        ("Terminates after", {"termination_date": date(2027, 6, 5)}, True, 4),
    ]
    for label, overrides, _, _ in cases:
        await _celebration_employee(session, prefix + label, **{**common, **overrides})
    for kind in ("birthdays", "anniversaries"):
        response = await client.get(f"/api/v1/dashboard/{kind}", params={"limit": 100})
        assert response.status_code == 200, response.text
        items = [item for item in response.json()["items"] if item["name"].startswith(prefix)]
        expected: list[dict] = []
        for label, _, birthday_visible, completed_years in cases:
            if birthday_visible if kind == "birthdays" else completed_years is not None:
                item = {"name": prefix + label, "day": 4, "month": 6}
                if kind == "anniversaries":
                    item["completed_years"] = completed_years
                expected.append(item)
        assert items == sorted(expected, key=lambda item: item["name"].lower())


async def test_celebrations_use_current_rehire_period_and_fail_closed_without_one(
    celebration_client: tuple[httpx.AsyncClient, AsyncSession, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, session, _ = celebration_client
    monkeypatch.setattr("app.services.dashboard_service.business_today", lambda: date(2027, 6, 1))
    prefix = f"CE02-{uuid4().hex} "
    for label, current_start in [
        ("Rehired", date(2026, 6, 5)),
        ("New rehire", date(2027, 5, 1)),
        ("Future rehire", date(2027, 6, 2)),
        ("Closed only", None),
    ]:
        employee = await _celebration_employee(
            session,
            prefix + label,
            join_date=date(2020, 6, 4),
            birth_date=date(1988, 6, 4),
        )
        case = HrOffboardingCase(
            employee_id=employee.id,
            separation_type="resignation",
            last_working_date=date(2025, 12, 31),
            status="completed",
        )
        session.add(case)
        await session.flush()
        session.add(
            HrEmploymentPeriod(
                employee_id=employee.id,
                started_on=employee.join_date,
                ended_on=case.last_working_date,
                separation_case_id=case.id,
            )
        )
        if current_start is not None:
            session.add(HrEmploymentPeriod(employee_id=employee.id, started_on=current_start))
    await session.flush()
    birthdays = await client.get("/api/v1/dashboard/birthdays", params={"limit": 100})
    anniversaries = await client.get("/api/v1/dashboard/anniversaries", params={"limit": 100})
    assert birthdays.status_code == anniversaries.status_code == 200
    assert [item for item in birthdays.json()["items"] if item["name"].startswith(prefix)] == [
        {"name": prefix + "New rehire", "day": 4, "month": 6},
        {"name": prefix + "Rehired", "day": 4, "month": 6},
    ]
    assert [item for item in anniversaries.json()["items"] if item["name"].startswith(prefix)] == [
        {"name": prefix + "Rehired", "day": 5, "month": 6, "completed_years": 1},
    ]


@pytest.mark.parametrize(("kind", "days"), [("birthdays", 7), ("anniversaries", 30)])
async def test_celebration_windows_order_pagination_and_summary_are_stable(
    celebration_client: tuple[httpx.AsyncClient, AsyncSession, User],
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
    days: int,
) -> None:
    client, session, _ = celebration_client
    today = date(2027, 6, 1)
    monkeypatch.setattr("app.services.dashboard_service.business_today", lambda: today)
    path = f"/api/v1/dashboard/{kind}"
    before = (await client.get(path, params={"limit": 100})).json()
    summary_before = (await client.get("/api/v1/dashboard/summary")).json()
    prefix = f"CE02-{uuid4().hex} "
    expected = []
    for label, delta, years in [
        ("Yesterday", -1, 4),
        ("Zulu", 0, 4),
        ("alpha", 0, 4),
        ("Duplicate", 0, 2),
        ("Duplicate", 0, 5),
        ("Last day", days - 1, 1),
        ("Outside", days, 4),
    ]:
        occurrence = today + timedelta(days=delta)
        employee = await _celebration_employee(
            session,
            prefix + label,
            join_date=occurrence.replace(year=2027 - years),
            birth_date=occurrence.replace(year=1988),
        )
        if 0 <= delta < days:
            item = {"name": employee.full_name, "day": occurrence.day, "month": occurrence.month}
            if kind == "anniversaries":
                item["completed_years"] = years
            expected.append((occurrence, employee.full_name.lower(), employee.id, item))
    full_response = await client.get(path, params={"limit": 100})
    assert full_response.status_code == 200, full_response.text
    full = full_response.json()
    assert set(full) == {"items", "total", "offset", "limit"}
    assert full["total"] == before["total"] + len(expected) < 100
    assert [item for item in full["items"] if item["name"].startswith(prefix)] == [
        row[3] for row in sorted(expected)
    ]
    paginated = []
    for offset in range(0, full["total"], 2):
        response = await client.get(path, params={"limit": 2, "offset": offset})
        assert response.status_code == 200, response.text
        page = response.json()
        assert page == {
            "items": full["items"][offset : offset + 2],
            "total": full["total"],
            "offset": offset,
            "limit": 2,
        }
        assert (await client.get(path, params={"limit": 2, "offset": offset})).json() == page
        paginated.extend(page["items"])
    assert paginated == full["items"]
    for offset in (full["total"], full["total"] + 1):
        assert (await client.get(path, params={"limit": 1, "offset": offset})).json() == {
            "items": [],
            "total": full["total"],
            "offset": offset,
            "limit": 1,
        }
    assert (await client.get("/api/v1/dashboard/summary")).json() == summary_before
    assert summary_before["site_operations"] is not None


@pytest.mark.parametrize("kind", ["birthdays", "anniversaries"])
@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"offset": "bad"}]
)
async def test_celebration_pagination_rejects_invalid_bounds(
    celebration_client: tuple[httpx.AsyncClient, AsyncSession, User],
    kind: str,
    params: dict,
) -> None:
    client, _, _ = celebration_client
    response = await client.get(f"/api/v1/dashboard/{kind}", params=params)
    assert response.status_code == 422
    assert response.json()["error_code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    "identity", ["anonymous", "technical", "technical_legacy", "disabled", "deleted"]
)
async def test_celebration_authentication_denies_nonbusiness_or_inactive_identities(
    celebration_client: tuple[httpx.AsyncClient, AsyncSession, User],
    identity: str,
) -> None:
    client, session, actor = celebration_client
    if identity.startswith("technical"):
        actor.role = "super_admin"
    elif identity == "disabled":
        actor.is_active = False
    elif identity == "deleted":
        actor.deleted_at = utc_now()
    await session.flush()
    token, _ = create_access_token(
        actor.id,
        actor.role,
        token_type=TECHNICAL_ACCESS_TOKEN if identity == "technical" else "access",
    )
    headers = {"Authorization": "" if identity == "anonymous" else f"Bearer {token}"}
    for kind in ("birthdays", "anniversaries"):
        response = await client.get(f"/api/v1/dashboard/{kind}", headers=headers)
        assert response.status_code == 401, response.text
        assert response.json()["error_code"] == (
            "AUTH_REQUIRED" if identity == "anonymous" else "INVALID_TOKEN"
        )
        assert "items" not in response.json()
