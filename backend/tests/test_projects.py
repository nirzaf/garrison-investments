import asyncio
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.boq_item import BoqItem
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.project_milestone import ProjectMilestone
from app.models.project_task import ProjectTask
from app.models.user import User
from app.repositories.project_repository import ProjectRepository
from app.repositories.user_repository import UserRepository
from app.schemas.projects import (
    BoqItemCreateRequest,
    ProjectTaskUpdateRequest,
    ProjectUpdateRequest,
)
from app.services.import_service import ImportService
from app.services.project_service import ProjectService
from tests.concurrency_helpers import error_codes, race, race_sessions, status_counts
from tests.password_fixtures import hash_fixture_password

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


async def skip_if_database_unavailable() -> None:
    if not await check_database():
        pytest.skip("database is not available")


async def create_user(role: str, password: str = "Start123!") -> tuple[str, str]:
    email = f"{role}-{uuid4().hex}@example.com"
    async with AsyncSessionLocal() as session:
        await UserRepository(session).add(
            User(
                email=email,
                full_name=f"{role} User",
                role=role,
                employee_code=f"PRJ-{uuid4().hex[:8]}",
                phone="+97455550000",
                designation=role.replace("_", " ").title(),
                password_hash=hash_fixture_password(password),
                must_change_password=False,
            )
        )
        await session.commit()
    return email, password


def create_test_client() -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=create_app())
    return httpx.AsyncClient(transport=transport, base_url="http://testserver")


async def login_for_token(client: httpx.AsyncClient, email: str, password: str) -> str:
    login_response = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    challenge = login_response.json()
    verify_response = await client.post(
        "/api/v1/auth/verify-otp",
        json={"challenge_id": challenge["challenge_id"], "otp": challenge["dev_otp"]},
    )
    return str(verify_response.json()["access_token"])


async def test_parallel_project_creates_allocate_distinct_codes(monkeypatch) -> None:
    await skip_if_database_unavailable()
    first = await create_user("managing_director")
    second = await create_user("operations_director")
    barrier = asyncio.Barrier(2)
    allocate = ProjectService._generate_project_code

    async def simultaneous_allocation(service: ProjectService, name: str) -> str:
        code = await allocate(service, name)
        await asyncio.wait_for(barrier.wait(), timeout=5)
        return code

    async with create_test_client() as client:
        headers = [
            {"Authorization": f"Bearer {await login_for_token(client, *actor)}"}
            for actor in (first, second)
        ]
        monkeypatch.setattr(ProjectService, "_generate_project_code", simultaneous_allocation)
        results = await asyncio.gather(*(
            client.post("/api/v1/projects", json=project_payload(), headers=auth)
            for auth in headers
        ))
        assert sorted(response.status_code for response in results) == [201, 201]
        assert len({response.json()["code"] for response in results}) == 2


async def test_project_create_retries_only_a_concurrent_explicit_code_collision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await skip_if_database_unavailable()
    creator = await create_user("managing_director")
    importer = await create_user("operations_director")
    historic_check = ProjectRepository.has_project_code
    imported_code: str | None = None

    async def insert_explicit_import_after_check(repository: ProjectRepository, code: str) -> bool:
        nonlocal imported_code
        exists = await historic_check(repository, code)
        if imported_code is not None or exists:
            return exists
        imported_code = code
        async with AsyncSessionLocal() as importing:
            actor = await importing.scalar(select(User).where(User.email == importer[0]))
            assert actor is not None
            row = {
                "code": code, "name": "Historical import", "scope_of_work": "Import fixture",
                "status": "completed", "budget_amount": None, "start_date": None,
                "target_end_date": date(2027, 1, 31),
            }
            service = ImportService(importing)
            assert await service._import_projects([row], actor) == 1
            assert await service._import_projects([row], actor) == 0
            await importing.commit()
        return False

    monkeypatch.setattr(ProjectRepository, "has_project_code", insert_explicit_import_after_check)
    async with create_test_client() as client:
        token = await login_for_token(client, *creator)
        created = await client.post(
            "/api/v1/projects", json=project_payload(),
            headers={"Authorization": f"Bearer {token}"},
        )
    assert created.status_code == 201, created.text
    assert imported_code and created.json()["code"] != imported_code
    project_id = UUID(created.json()["id"])
    async with AsyncSessionLocal() as session:
        previous = await session.scalar(select(Project).where(Project.code == imported_code))
        assert previous and previous.status == "completed"
        assert len((await session.scalars(
            select(ActivityLog.id).where(
                ActivityLog.entity_id == project_id, ActivityLog.action == "projects.created",
            )
        )).all()) == 1


async def test_concurrent_project_replay_preserves_one_child_set_and_audit() -> None:
    await skip_if_database_unavailable()
    actor = await create_user("operations_director")
    async with create_test_client() as client:
        token = await login_for_token(client, *actor)
        headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": str(uuid4())}
        payload = {**project_payload(), "budget_amount": "100.00"}
        equivalent = {**payload, "budget_amount": "100", "name": f" {payload['name']} "}
        endpoint = "/api/v1/projects"
        first, second = await asyncio.gather(
            client.post(endpoint, json=payload, headers=headers),
            client.post(endpoint, json=equivalent, headers=headers),
        )
        assert first.status_code == second.status_code == 201
        assert first.json()["id"] == second.json()["id"]
        project_id = UUID(first.json()["id"])
        conflict = await client.post(endpoint, json={**payload, "name": "Other"}, headers=headers)
        assert conflict.status_code == 409
        assert conflict.json()["error_code"] == "PROJECT_CREATE_KEY_CONFLICT"
    async with AsyncSessionLocal() as session:
        assert len((await session.scalars(
            select(ProjectMilestone).where(ProjectMilestone.project_id == project_id)
        )).all()) == len(payload["milestones"])
        assert len((await session.scalars(
            select(BoqItem).where(BoqItem.project_id == project_id)
        )).all()) == len(payload["boq_items"])
        assert len((await session.scalars(
            select(ActivityLog.id).where(
                ActivityLog.entity_id == project_id, ActivityLog.action == "projects.created",
            )
        )).all()) == 1


async def test_creator_replay_is_redacted_until_assignment_and_concealed_after_revocation() -> None:
    await skip_if_database_unavailable()
    creator = await create_user("group_project_manager")
    director = await create_user("operations_director")
    async with create_test_client() as client:
        create_token = await login_for_token(client, *creator)
        director_token = await login_for_token(client, *director)
        headers = {"Authorization": f"Bearer {create_token}", "Idempotency-Key": str(uuid4())}
        director_headers = {"Authorization": f"Bearer {director_token}"}
        endpoint = "/api/v1/projects"
        setup = {**project_payload(), "boq_items": [], "status": "active"}
        created = await client.post(endpoint, json=setup, headers=headers)
        assert created.status_code == 201
        first = created.json()
        assert first["client_name"] == setup["client_name"]
        replay = await client.post(endpoint, json=setup, headers=headers)
        assert replay.status_code == 201
        assert replay.json()["client_name"] is None
        assert replay.json()["scope_of_work"] == ""
        at_project = f"{endpoint}/{first['id']}"
        for invalid in ({}, {"expected_revision": None}, {"expected_revision": 0}):
            denied = await client.post(
                at_project + "/members", json={"user_id": first["created_by"], **invalid},
                headers=director_headers,
            )
            assert denied.status_code == 422
            assert denied.json()["error_code"] == "VALIDATION_ERROR"
        assigned = await client.post(
            at_project + "/members",
            json={"user_id": first["created_by"], "expected_revision": first["revision"]},
            headers=director_headers,
        )
        assert assigned.status_code == 201, assigned.text
        replay = await client.post(endpoint, json=setup, headers=headers)
        assert replay.json()["client_name"] == setup["client_name"]
        revoked = await client.delete(
            f"{at_project}/members/{first['created_by']}",
            params={"expected_revision": first["revision"] + 1}, headers=director_headers,
        )
        assert revoked.status_code == 200
        assert (await client.post(endpoint, json=setup, headers=headers)).status_code == 404


def project_payload() -> dict:
    return {
        "name": f"Tower Works {uuid4().hex[:6]}",
        "scope_of_work": "Civil works and fit-out scope.",
        "target_end_date": "2026-12-31",
        "location": "Doha",
        "client_name": "Garrison Client",
        "contract_number": f"CN-{uuid4().hex[:6]}",
        "milestones": [
            {
                "name": "Mobilization",
                "discipline": "civil",
                "planned_start_date": "2026-06-01",
                "planned_end_date": "2026-06-15",
                "sort_order": 1,
            }
        ],
        "boq_items": [
            {
                "item_code": "BOQ-001",
                "description": "Site preparation",
                "discipline": "civil",
                "phase": "Mobilization",
                "milestone_name": "Mobilization",
                "unit": "lot",
                "planned_quantity": "1",
                "unit_rate": "1500",
            }
        ],
    }


def boq_item_payload(**updates: object) -> dict[str, object]:
    return {
        "item_code": "MANUAL-001",
        "description": "Manual BOQ entry",
        "discipline": "civil",
        "phase": "Construction",
        "milestone_name": "Mobilization",
        "unit": "m2",
        "planned_quantity": "1.105",
        "unit_rate": "4.60",
        **updates,
    }


async def test_operation_manager_creates_project_with_boq_and_timeline() -> None:
    await skip_if_database_unavailable()
    op_email, op_password = await create_user("operations_director")

    async with create_test_client() as client:
        token = await login_for_token(client, op_email, op_password)
        payload = project_payload()
        payload["milestones"][0].update({"planned_start_date": None, "planned_end_date": None})
        create_response = await client.post(
            "/api/v1/projects",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )

        assert create_response.status_code == 201
        project = create_response.json()
        assert project["code"]

        detail_response = await client.get(
            f"/api/v1/projects/{project['id']}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert detail_response.status_code == 200
        detail = detail_response.json()
        assert len(detail["boq_items"]) == 1
        assert len(detail["milestones"]) == 1
        assert detail["boq_items"][0]["milestone_id"] == detail["milestones"][0]["id"]
        assert detail["milestones"][0]["planned_start_date"] is None
        assert detail["is_read_only"] is False

        timeline_response = await client.get(
            f"/api/v1/projects/{project['id']}/timeline",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert timeline_response.status_code == 200
        assert timeline_response.json()["milestones"][0]["name"] == "Mobilization"


async def test_promoted_project_manager_can_create_and_find_own_planning_projects() -> None:
    await skip_if_database_unavailable()
    mep = await create_user("mep_project_manager")
    director = await create_user("managing_director")
    colleague = await create_user("group_project_manager")
    endpoint = "/api/v1/projects"
    async with create_test_client() as client:
        mep_headers = {"Authorization": f"Bearer {await login_for_token(client, *mep)}"}
        director_headers = {"Authorization": f"Bearer {await login_for_token(client, *director)}"}
        colleague_headers = {"Authorization": f"Bearer {await login_for_token(client, *colleague)}"}
        payload = project_payload()
        payload.pop("boq_items")
        denied_initial = await client.post(
            endpoint, json={**payload, "status": "active"}, headers=mep_headers
        )
        assert denied_initial.status_code == 403
        original = await client.post(endpoint, json=payload, headers=mep_headers)
        assert original.status_code == 201, original.text
        project = original.json()

        user_url = f"/api/v1/users/{project['created_by']}"
        user = await client.get(user_url, headers=director_headers)
        promoted = await client.patch(
            user_url,
            headers=director_headers,
            json={
                "role": "group_project_manager",
                "expected_updated_at": user.json()["updated_at"],
            },
        )
        assert promoted.status_code == 200, promoted.text
        headers = {"Authorization": f"Bearer {await login_for_token(client, *mep)}"}
        assert (await client.get(endpoint, headers=mep_headers)).status_code == 401
        filters = {"include_own_planning": True, "search": project["name"], "limit": 1}

        standard = await client.get(endpoint, headers=headers, params={"search": project["name"]})
        assert standard.json() == {"items": [], "total": 0}
        listed = await client.get(endpoint, headers=headers, params=filters)
        assert listed.status_code == 200, listed.text
        assert listed.json()["total"] == 1
        [entry] = listed.json()["items"]
        assert entry["id"] == project["id"]
        assert entry["assignment_required"] is True
        assert entry["budget_amount"] is None
        assert entry["contract_number"] is None
        assert entry["client_name"] is None
        hidden_search = await client.get(
            endpoint, headers=headers, params={**filters, "search": project["contract_number"]}
        )
        assert hidden_search.json() == {"items": [], "total": 0}
        foreign = await client.get(endpoint, headers=colleague_headers, params=filters)
        assert foreign.json() == {"items": [], "total": 0}
        project_url = f"{endpoint}/{project['id']}"
        assert (await client.get(project_url, headers=headers)).status_code == 404
        assert (await client.get(f"{project_url}/timeline", headers=headers)).status_code == 404

        next_payload = {**payload, "name": f"GPM Planning {uuid4().hex[:8]}"}
        for restricted in (
            {"status": "completed"},
            {"status": "cancelled"},
            {"budget_amount": "0"},
            {"boq_items": project_payload()["boq_items"]},
        ):
            denied = await client.post(
                endpoint, json={**next_payload, **restricted}, headers=headers
            )
            assert denied.status_code == 403, denied.text
        created = await client.post(endpoint, json=next_payload, headers=headers)
        assert created.status_code == 201, created.text
        gpm_projects = await client.get(
            endpoint, headers=headers, params={**filters, "search": next_payload["name"]}
        )
        assert gpm_projects.json()["items"][0]["id"] == created.json()["id"]
        assert gpm_projects.json()["items"][0]["assignment_required"] is True

        for status in ("active", "on_hold"):
            name = f"GPM {status} {uuid4().hex[:8]}"
            created_in_status = await client.post(
                endpoint, json={**payload, "name": name, "status": status}, headers=headers
            )
            assert created_in_status.status_code == 201, created_in_status.text
            created_project = created_in_status.json()
            search = {"search": name, "status": status}
            legacy = await client.get(
                endpoint, headers=headers, params={**search, "include_own_planning": True}
            )
            assert legacy.json() == {"items": [], "total": 0}
            summaries: dict[str, str | bool] = {**search, "include_own_unassigned": True}
            owned = await client.get(endpoint, headers=headers, params=summaries)
            [summary] = owned.json()["items"]
            assert summary["id"] == created_project["id"]
            assert summary["status"] == status
            assert summary["assignment_required"] is True
            assert summary["budget_amount"] is None and summary["client_name"] is None
            foreign_summary = await client.get(
                endpoint, headers=colleague_headers, params=summaries
            )
            assert foreign_summary.json() == {"items": [], "total": 0}
            denied_edit = await client.patch(
                f"{endpoint}/{summary['id']}",
                headers=headers,
                json={"status": "planning", "expected_revision": created_project["revision"]},
            )
            assert denied_edit.status_code == 404, denied_edit.text

        assigned = await client.post(
            f"{project_url}/members",
            headers=director_headers,
            json={"user_id": project["created_by"], "expected_revision": project["revision"]},
        )
        assert assigned.status_code == 201, assigned.text
        detail = await client.get(project_url, headers=headers)
        assert detail.status_code == 200
        revision = detail.json()["revision"]
        listed = await client.get(endpoint, headers=headers, params=filters)
        assert listed.json()["items"][0]["assignment_required"] is False
        edit = {"status": "active", "expected_revision": revision}
        foreign_edit = await client.patch(project_url, headers=colleague_headers, json=edit)
        assert foreign_edit.status_code == 404
        budget_edit = await client.patch(
            project_url, headers=headers, json={**edit, "budget_amount": "200.00"}
        )
        assert budget_edit.status_code == 403
        status_edit = await client.patch(project_url, headers=headers, json=edit)
        assert status_edit.status_code == 200, status_edit.text
        assert status_edit.json()["revision"] == revision + 1
        stale_edit = await client.patch(
            project_url, headers=headers, json={**edit, "status": "on_hold"}
        )
        assert stale_edit.status_code == 409
        assert stale_edit.json()["error_code"] == "PROJECT_REVISION_CONFLICT"
        saved = await client.get(project_url, headers=headers)
        assert saved.json()["status"] == "active"
        revoked = await client.delete(
            f"{project_url}/members/{project['created_by']}",
            headers=director_headers,
            params={"expected_revision": revision + 1},
        )
        assert revoked.status_code == 200, revoked.text
        assert (await client.get(endpoint, headers=headers, params=filters)).json() == {
            "items": [], "total": 0
        }
        assert (await client.get(
            endpoint, headers=headers, params={**filters, "include_own_unassigned": True}
        )).json() == {"items": [], "total": 0}

    async with AsyncSessionLocal() as session:
        audit = await session.scalar(
            select(ActivityLog).where(
                ActivityLog.entity_id == UUID(project["id"]),
                ActivityLog.action == "projects.updated",
            )
        )
        assert audit is not None and audit.user_id == UUID(project["created_by"])
        assert audit.old_values == {"status": "planning", "revision": revision}
        assert audit.new_values == {"status": "active", "revision": revision + 1}


async def test_director_can_create_project_without_boq_items() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")

    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}

        for include_empty_boq in (True, False):
            payload = project_payload()
            if include_empty_boq:
                payload["boq_items"] = []
            else:
                payload.pop("boq_items")
            created = await client.post("/api/v1/projects", json=payload, headers=headers)
            assert created.status_code == 201, created.text
            project = created.json()
            assert project["code"]

            detail = await client.get(f"/api/v1/projects/{project['id']}", headers=headers)
            assert detail.status_code == 200
            assert detail.json()["boq_items"] == []
            assert detail.json()["milestones"][0]["name"] == "Mobilization"
            timeline = await client.get(
                f"/api/v1/projects/{project['id']}/timeline", headers=headers
            )
            assert timeline.status_code == 200

            async with AsyncSessionLocal() as session:
                events = list(
                    (
                        await session.scalars(
                            select(ActivityLog).where(
                                ActivityLog.entity_id == UUID(project["id"]),
                                ActivityLog.action == "projects.created",
                            )
                        )
                    ).all()
                )
                assert len(events) == 1


@pytest.mark.parametrize("role", ["managing_director", "operations_director"])
async def test_director_can_add_multiple_manual_boq_items(role: str) -> None:
    await skip_if_database_unavailable()
    credentials = await create_user(role)

    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}
        payload = project_payload()
        payload["boq_items"] = []
        created = await client.post("/api/v1/projects", json=payload, headers=headers)
        assert created.status_code == 201, created.text
        project = created.json()
        url = f"/api/v1/projects/{project['id']}/boq-items"

        first = await client.post(url, json=boq_item_payload(), headers=headers)
        assert first.status_code == 201, first.text
        assert first.json()["planned_amount"] == "5.08"
        assert first.json()["milestone_id"]
        second = await client.post(
            url,
            json=boq_item_payload(
                item_code="MANUAL-002",
                description="Unlinked manual BOQ entry",
                milestone_name=None,
                planned_quantity="2",
                unit_rate="3.25",
            ),
            headers=headers,
        )
        assert second.status_code == 201, second.text
        assert second.json()["milestone_id"] is None
        assert second.json()["planned_amount"] == "6.50"

        duplicate = await client.post(
            url, json=boq_item_payload(item_code="manual-001"), headers=headers
        )
        assert duplicate.status_code == 422
        assert duplicate.json()["error_code"] == "BOQ_DUPLICATE_ITEM_CODE"
        foreign_project_payload = project_payload()
        foreign_project_payload["boq_items"] = []
        foreign_project_payload["milestones"] = [{"name": "Foreign-only milestone"}]
        foreign_project = await client.post(
            "/api/v1/projects", json=foreign_project_payload, headers=headers
        )
        assert foreign_project.status_code == 201, foreign_project.text
        foreign_url = f"/api/v1/projects/{foreign_project.json()['id']}/boq-items"
        same_code_other_project = await client.post(
            foreign_url,
            json=boq_item_payload(milestone_name="Foreign-only milestone"),
            headers=headers,
        )
        assert same_code_other_project.status_code == 201, same_code_other_project.text
        foreign_milestone = await client.post(
            url,
            json=boq_item_payload(item_code="MANUAL-003", milestone_name="Foreign-only milestone"),
            headers=headers,
        )
        assert foreign_milestone.status_code == 422
        assert foreign_milestone.json()["error_code"] == "BOQ_UNKNOWN_MILESTONE"
        unknown_milestone = await client.post(
            url, json=boq_item_payload(item_code="MANUAL-003", milestone_name="Elsewhere"),
            headers=headers,
        )
        assert unknown_milestone.status_code == 422
        invalid_quantity = await client.post(
            url, json=boq_item_payload(item_code="MANUAL-004", planned_quantity="0"),
            headers=headers,
        )
        assert invalid_quantity.status_code == 422
        invalid_rate_precision = await client.post(
            url, json=boq_item_payload(item_code="MANUAL-005", unit_rate="1.001"),
            headers=headers,
        )
        assert invalid_rate_precision.status_code == 422
        oversized_amount = await client.post(
            url,
            json=boq_item_payload(
                item_code="MANUAL-006",
                planned_quantity="99999999999.999",
                unit_rate="999999999999.99",
            ),
            headers=headers,
        )
        assert oversized_amount.status_code == 422
        assert oversized_amount.json()["error_code"] == "BOQ_AMOUNT_TOO_LARGE"

        detail = await client.get(f"/api/v1/projects/{project['id']}", headers=headers)
        assert detail.status_code == 200
        assert [item["item_code"] for item in detail.json()["boq_items"]] == [
            "MANUAL-001",
            "MANUAL-002",
        ]
        assert detail.json()["revision"] == project["revision"] + 2

        async with AsyncSessionLocal() as session:
            events = list(
                (
                    await session.scalars(
                        select(ActivityLog).where(
                            ActivityLog.entity_id == UUID(project["id"]),
                            ActivityLog.action == "projects.boq_item_added",
                        )
                    )
                ).all()
            )
            assert len(events) == 2
        revisions = []
        for event in events:
            assert event.new_values is not None
            revisions.append(event.new_values["revision"])
        assert sorted(revisions) == [2, 3]


@pytest.mark.parametrize(
    "role",
    [
        "group_project_manager",
        "mep_project_manager",
        "quantity_surveyor",
        "site_supervisor",
    ],
)
async def test_only_directors_can_add_priced_boq_items(role: str) -> None:
    await skip_if_database_unavailable()
    director = await create_user("operations_director")
    other = await create_user(role)

    async with create_test_client() as client:
        director_token = await login_for_token(client, *director)
        other_token = await login_for_token(client, *other)
        project_payload_without_boq = project_payload()
        project_payload_without_boq["boq_items"] = []
        created = await client.post(
            "/api/v1/projects",
            json=project_payload_without_boq,
            headers={"Authorization": f"Bearer {director_token}"},
        )
        assert created.status_code == 201, created.text
        denied = await client.post(
            f"/api/v1/projects/{created.json()['id']}/boq-items",
            json=boq_item_payload(),
            headers={"Authorization": f"Bearer {other_token}"},
        )
        assert denied.status_code == 403


async def test_manual_boq_addition_serializes_duplicate_codes_and_audits_once() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")

    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}
        payload = project_payload()
        payload["boq_items"] = []
        created = await client.post("/api/v1/projects", json=payload, headers=headers)
        assert created.status_code == 201, created.text
        project = created.json()

    async with AsyncSessionLocal() as session:
        actor = await UserRepository(session).get_by_email(credentials[0])
        assert actor is not None
        project_id = UUID(project["id"])
        command = BoqItemCreateRequest.model_validate(boq_item_payload())

    async def add_item(session: AsyncSession):
        return await ProjectService(session).add_boq_item(project_id, command, actor)

    results = await race_sessions(add_item, add_item)
    successes = [result for result in results if not isinstance(result, BaseException)]
    failures = [result for result in results if isinstance(result, BaseException)]
    assert len(successes) == len(failures) == 1
    assert getattr(failures[0], "error_code", None) == "BOQ_DUPLICATE_ITEM_CODE"

    async with AsyncSessionLocal() as session:
        saved = await session.get(Project, project_id)
        assert saved is not None and saved.revision == project["revision"] + 1
        events = list(
            (
                await session.scalars(
                    select(ActivityLog).where(
                        ActivityLog.entity_id == project_id,
                        ActivityLog.action == "projects.boq_item_added",
                    )
                )
            ).all()
        )
        assert len(events) == 1


async def test_assigned_engineer_can_read_assigned_project_only() -> None:
    await skip_if_database_unavailable()
    op_email, op_password = await create_user("operations_director")
    engineer_email, engineer_password = await create_user("site_supervisor")
    inactive_email, _ = await create_user("site_supervisor")
    async with AsyncSessionLocal() as session:
        inactive = await UserRepository(session).get_by_email(inactive_email)
        assert inactive is not None
        inactive.is_active = False
        inactive_id = str(inactive.id)
        await session.commit()

    async with create_test_client() as client:
        op_token = await login_for_token(client, op_email, op_password)
        engineer_token = await login_for_token(client, engineer_email, engineer_password)
        project = (
            await client.post(
                "/api/v1/projects",
                json=project_payload(),
                headers={"Authorization": f"Bearer {op_token}"},
            )
        ).json()
        me = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {engineer_token}"},
        )
        assign_response = await client.post(
            f"/api/v1/projects/{project['id']}/members",
            json={"user_id": me.json()["id"], "role_in_project": "site_supervisor",
                  "expected_revision": project["revision"]},
            headers={"Authorization": f"Bearer {op_token}"},
        )

        assert assign_response.status_code == 201
        assert assign_response.json()["user_name"] == "site_supervisor User"

        detail_response = await client.get(
            f"/api/v1/projects/{project['id']}",
            headers={"Authorization": f"Bearer {engineer_token}"},
        )

        assert detail_response.status_code == 200
        assert detail_response.json()["revision"] == project["revision"] + 1
        assert detail_response.json()["members"][0]["user_name"] == "site_supervisor User"
        assert detail_response.json()["boq_items"][0]["unit_rate"] is None
        assert detail_response.json()["boq_items"][0]["planned_amount"] is None

        denied_edit = await client.patch(
            f"/api/v1/projects/{project['id']}",
            json={
                "name": "Unauthorized change",
                "expected_revision": detail_response.json()["revision"],
            },
            headers={"Authorization": f"Bearer {engineer_token}"},
        )
        denied_assign = await client.post(
            f"/api/v1/projects/{project['id']}/members",
            json={"user_id": me.json()["id"],
                  "expected_revision": detail_response.json()["revision"]},
            headers={"Authorization": f"Bearer {engineer_token}"},
        )
        duplicate_assign = await client.post(
            f"/api/v1/projects/{project['id']}/members",
            json={"user_id": me.json()["id"],
                  "expected_revision": detail_response.json()["revision"]},
            headers={"Authorization": f"Bearer {op_token}"},
        )
        assert denied_edit.status_code == denied_assign.status_code == 403
        assert duplicate_assign.status_code == 409
        inactive_assign = await client.post(
            f"/api/v1/projects/{project['id']}/members",
            json={"user_id": inactive_id,
                  "expected_revision": detail_response.json()["revision"]},
            headers={"Authorization": f"Bearer {op_token}"},
        )
        assert inactive_assign.status_code == 404
        task = await client.post(
            f"/api/v1/projects/{project['id']}/tasks",
            json={"name": "Assigned project task"},
            headers={"Authorization": f"Bearer {op_token}"},
        )
        assert task.status_code == 201
        denied_task_edit = await client.patch(
            f"/api/v1/projects/{project['id']}/tasks/{task.json()['id']}",
            json={"name": "Unauthorized task edit", "expected_revision": 1},
            headers={"Authorization": f"Bearer {engineer_token}"},
        )
        assert denied_task_edit.status_code == 403


async def test_private_account_is_omitted_from_project_members_without_revoking_access(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await skip_if_database_unavailable()
    director_credentials = await create_user("operations_director")
    private_credentials = await create_user("site_supervisor")
    async with create_test_client() as client:
        director_token = await login_for_token(client, *director_credentials)
        private_token = await login_for_token(client, *private_credentials)
        director_headers = {"Authorization": f"Bearer {director_token}"}
        private_headers = {"Authorization": f"Bearer {private_token}"}
        response = await client.post(
            "/api/v1/projects", json=project_payload(), headers=director_headers
        )
        assert response.status_code == 201, response.text
        project = response.json()
        project_url = f"/api/v1/projects/{project['id']}"
        member_url = f"{project_url}/members"
        private_id = (await client.get("/api/v1/auth/me", headers=private_headers)).json()["id"]
        response = await client.post(
            member_url,
            json={"user_id": private_id, "role_in_project": "site_supervisor",
                  "expected_revision": project["revision"]},
            headers=director_headers,
        )
        assert response.status_code == 201
        monkeypatch.setattr(
            get_settings(), "super_admin_only_account_emails", frozenset({private_credentials[0]})
        )

        response = await client.get(member_url, headers=director_headers)
        assert response.status_code == 200
        assert private_id not in {member["user_id"] for member in response.json()}
        response = await client.get(project_url, headers=private_headers)
        assert response.status_code == 200
        assert private_id not in {member["user_id"] for member in response.json()["members"]}
        response = await client.delete(
            f"{member_url}/{private_id}",
            params={"expected_revision": project["revision"] + 1},
            headers=director_headers,
        )
        assert response.status_code == 404


async def test_revoke_project_member_is_scoped_revision_checked_and_audited() -> None:
    await skip_if_database_unavailable()
    manager = await create_user("operations_director")
    engineer = await create_user("site_supervisor")

    async with create_test_client() as client:
        manager_token = await login_for_token(client, *manager)
        engineer_token = await login_for_token(client, *engineer)
        manager_headers = {"Authorization": f"Bearer {manager_token}"}
        engineer_headers = {"Authorization": f"Bearer {engineer_token}"}
        manager_id = (await client.get("/api/v1/auth/me", headers=manager_headers)).json()["id"]
        engineer_id = (await client.get("/api/v1/auth/me", headers=engineer_headers)).json()["id"]
        project_response = await client.post(
            "/api/v1/projects", json=project_payload(), headers=manager_headers
        )
        assert project_response.status_code == 201, project_response.text
        project = project_response.json()
        project_url = f"/api/v1/projects/{project['id']}"
        member_url = f"{project_url}/members/{engineer_id}"
        assigned = await client.post(
            f"{project_url}/members",
            headers=manager_headers,
            json={"user_id": engineer_id, "expected_revision": project["revision"]},
        )
        assert assigned.status_code == 201, assigned.text
        assert (await client.get(project_url, headers=engineer_headers)).status_code == 200
        revision = project["revision"] + 1
        forbidden = await client.delete(
            member_url, headers=engineer_headers, params={"expected_revision": revision}
        )
        assert forbidden.status_code == 403
        missing_precondition = await client.delete(member_url, headers=manager_headers)
        assert missing_precondition.status_code == 422
        attempts = await race(
            *(
                client.delete(
                    member_url, headers=manager_headers, params={"expected_revision": revision}
                )
                for _ in range(2)
            )
        )
        assert status_counts(attempts) == {200: 1, 409: 1}
        revoked = next(response.json() for response in attempts if response.status_code == 200)
        assert revoked == {
            "project_id": project["id"],
            "user_id": engineer_id,
            "revision": revision + 1,
        }
        assert (await client.get(project_url, headers=engineer_headers)).status_code == 404
        assert (await client.get(f"{project_url}/members", headers=manager_headers)).json() == []
        missing_member = await client.delete(
            member_url, headers=manager_headers, params={"expected_revision": revoked["revision"]}
        )
        assert missing_member.status_code == 404
        reassigned = await client.post(
            f"{project_url}/members",
            headers=manager_headers,
            json={"user_id": engineer_id, "expected_revision": revoked["revision"]},
        )
        assert reassigned.status_code == 201
        assert reassigned.json()["id"] != assigned.json()["id"]

    async with AsyncSessionLocal() as session:
        removed = await session.get(ProjectMember, UUID(assigned.json()["id"]))
        assert removed is not None and removed.deleted_at is not None
        event = await session.scalar(
            select(ActivityLog).where(
                ActivityLog.entity_id == UUID(project["id"]),
                ActivityLog.action == "projects.member_revoked",
            )
        )
        assert event is not None and event.user_id == UUID(manager_id)
        assert event.old_values == {
            "member_user_id": engineer_id,
            "role_in_project": None,
            "revision": revision,
        }
        assert event.new_values == {"revision": revoked["revision"]}


@pytest.mark.parametrize("role", ["group_project_manager", "mep_project_manager"])
async def test_project_manager_cannot_manually_change_assigned_project_team(role: str) -> None:
    await skip_if_database_unavailable()
    director = await create_user("managing_director")
    manager = await create_user(role)
    target = await create_user("site_supervisor")
    async with create_test_client() as client:
        director_headers = {"Authorization": f"Bearer {await login_for_token(client, *director)}"}
        manager_headers = {"Authorization": f"Bearer {await login_for_token(client, *manager)}"}
        target_headers = {"Authorization": f"Bearer {await login_for_token(client, *target)}"}
        manager_id = (await client.get("/api/v1/auth/me", headers=manager_headers)).json()["id"]
        target_id = (await client.get("/api/v1/auth/me", headers=target_headers)).json()["id"]
        response = await client.post(
            "/api/v1/projects", json=project_payload(), headers=director_headers
        )
        assert response.status_code == 201, response.text
        project = response.json()
        path = f"/api/v1/projects/{project['id']}"
        director_id = (await client.get("/api/v1/auth/me", headers=director_headers)).json()["id"]
        self_assignment = await client.post(
            f"{path}/members",
            json={"user_id": director_id, "expected_revision": project["revision"]},
            headers=director_headers,
        )
        assert self_assignment.status_code == 403
        assigned = await client.post(
            f"{path}/members",
            json={"user_id": manager_id, "expected_revision": project["revision"]},
            headers=director_headers,
        )
        assert assigned.status_code == 201, assigned.text
        current = await client.get(path, headers=manager_headers)
        assert current.json()["allowed_member_actions"] == []
        assert set(current.json()["allowed_actions"]) == {
            "review_hr_assignments", "edit_project", "manage_tasks",
        }
        revision = current.json()["revision"]
        denied = await client.post(
            f"{path}/members", json={"user_id": target_id, "expected_revision": revision},
            headers=manager_headers,
        )
        denied_revocation = await client.delete(
            f"{path}/members/{manager_id}", params={"expected_revision": revision},
            headers=manager_headers,
        )
        for response in (denied, denied_revocation):
            assert response.status_code == 403
            assert response.json()["error_code"] == "PERMISSION_DENIED"
        saved = await client.get(path, headers=director_headers)
        assert saved.json()["revision"] == revision
        assert saved.json()["allowed_member_actions"] == ["assign", "revoke"]
        assert set(saved.json()["allowed_actions"]) == {
            "review_hr_assignments", "edit_project", "manage_tasks", "edit_budget", "add_boq_item",
        }
        assert [member["user_id"] for member in saved.json()["members"]] == [manager_id]


@pytest.mark.parametrize("final_status", ["completed", "cancelled"])
async def test_closed_project_is_read_only(final_status: str) -> None:
    await skip_if_database_unavailable()
    op_email, op_password = await create_user("operations_director")
    gpm = await create_user("group_project_manager")

    async with create_test_client() as client:
        token = await login_for_token(client, op_email, op_password)
        denied_creation = await client.post(
            "/api/v1/projects", json={**project_payload(), "status": final_status},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert denied_creation.status_code == 422
        assert denied_creation.json()["error_code"] == "INVALID_PROJECT_STATUS"
        project = (
            await client.post(
                "/api/v1/projects",
                json=project_payload(),
                headers={"Authorization": f"Bearer {token}"},
            )
        ).json()
        project_url = f"/api/v1/projects/{project['id']}"
        director_headers = {"Authorization": f"Bearer {token}"}
        gpm_headers = {"Authorization": f"Bearer {await login_for_token(client, *gpm)}"}
        gpm_user = await client.get("/api/v1/auth/me", headers=gpm_headers)
        assigned = await client.post(
            f"{project_url}/members",
            headers=director_headers,
            json={"user_id": gpm_user.json()["id"], "expected_revision": project["revision"]},
        )
        assert assigned.status_code == 201, assigned.text

        missing_project_rev = await client.patch(
            f"/api/v1/projects/{project['id']}",
            json={"status": final_status, "actual_end_date": "2026-12-30"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert missing_project_rev.status_code == 422

        complete_response = await client.patch(
            f"/api/v1/projects/{project['id']}",
            json={
                "status": final_status,
                "actual_end_date": "2026-12-30",
                "expected_revision": project["revision"] + 1,
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert complete_response.status_code == 200
        for headers in (director_headers, gpm_headers):
            finalized = await client.get(project_url, headers=headers)
            assert finalized.status_code == 200
            assert finalized.json()["allowed_actions"] == ["review_hr_assignments"]
            assert finalized.json()["allowed_member_actions"] == []


        update_response = await client.patch(
            f"/api/v1/projects/{project['id']}",
            json={
                "name": "Changed Name",
                "expected_revision": complete_response.json()["revision"],
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert update_response.status_code == 409
        gpm_reopen = await client.patch(
            project_url,
            headers=gpm_headers,
            json={"status": "active", "expected_revision": complete_response.json()["revision"]},
        )
        assert gpm_reopen.status_code == 409
        assert gpm_reopen.json()["error_code"] == "PROJECT_READ_ONLY"
        boq_update = await client.post(
            f"/api/v1/projects/{project['id']}/boq-items",
            json=boq_item_payload(item_code="CLOSED-001"),
            headers={"Authorization": f"Bearer {token}"},
        )
        assert boq_update.status_code == 409
        assert boq_update.json()["error_code"] == "PROJECT_READ_ONLY"
        actor = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assignment = await client.post(
            f"/api/v1/projects/{project['id']}/members",
            json={"user_id": actor.json()["id"],
                  "expected_revision": complete_response.json()["revision"]},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert assignment.status_code == 409


async def test_project_setup_rejects_invalid_rows_before_persisting() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}
        for milestone_fields, boq_fields, expected_field in (
            ({"planned_start_date": "invalid"}, {}, "planned_start_date"),
            ({"planned_start_date": "2026-08-01"}, {}, "planned_end_date"),
            ({}, {"milestone_name": "Unknown"}, "milestone_name"),
            ({}, {"item_code": " boq-001 "}, "item_code"),
            ({}, {"planned_quantity": "0"}, "planned_quantity"),
            ({}, {"unit_rate": "-1"}, "unit_rate"),
            ({}, {"description": " "}, "description"),
            ({}, {"planned_quantity": "99999999999", "unit_rate": "999999999999"}, "unit_rate"),
        ):
            payload = project_payload()
            payload["milestones"][0].update(milestone_fields)
            payload["boq_items"].append(
                {**payload["boq_items"][0], "item_code": "BOQ-002", **boq_fields}
            )
            result = await client.post("/api/v1/projects", json=payload, headers=headers)
            assert result.status_code == 422, result.text
            issues = result.json()["errors"]
            fields = [issue.get("field") or ".".join(map(str, issue["loc"])) for issue in issues]
            assert any(field.endswith(expected_field) for field in fields)
            async with AsyncSessionLocal() as session:
                assert (
                    await session.scalar(select(Project.id).where(Project.name == payload["name"]))
                    is None
                )

        payload = project_payload()
        payload["milestones"].append({"name": " mobilization "})
        result = await client.post("/api/v1/projects", json=payload, headers=headers)
        assert result.status_code == 422
        assert result.json()["errors"][0]["field"] == "milestones.1.name"


async def test_multiple_milestones_and_boq_rows_preserve_decimal_values() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}
        payload = project_payload()
        payload["milestones"] = [{"name": name} for name in ("Site prep", "Structural", "Finishes")]
        payload["boq_items"] = [
            {
                **payload["boq_items"][0],
                "item_code": f"BOQ-{index:03d}",
                "milestone_name": payload["milestones"][index // 2]["name"],
                "planned_quantity": "1.105",
                "unit_rate": "4.60",
            }
            for index in range(6)
        ]
        result = await client.post("/api/v1/projects", json=payload, headers=headers)
        assert result.status_code == 201, result.text
        detail = await client.get(f"/api/v1/projects/{result.json()['id']}", headers=headers)
        assert detail.status_code == 200
        milestones = detail.json()["milestones"]
        boq = detail.json()["boq_items"]
        assert len(milestones) == 3 and len(boq) == 6
        for index, row in enumerate(boq):
            assert row["milestone_id"] == milestones[index // 2]["id"]
            assert Decimal(row["planned_quantity"]) == Decimal("1.105")
            assert Decimal(row["unit_rate"]) == Decimal("4.60")
            assert Decimal(row["planned_amount"]) == Decimal("5.08")


async def test_project_edit_can_clear_optional_fields_and_audits_only_changed_fields() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}
        project = (
            await client.post("/api/v1/projects", json=project_payload(), headers=headers)
        ).json()
        url = f"/api/v1/projects/{project['id']}"
        update = await client.patch(
            url,
            json={
                "expected_revision": project["revision"],
                "location": None,
                "name": " Updated name ",
            },
            headers=headers,
        )
        assert update.status_code == 200, update.text
        data = update.json()
        assert data["location"] is None and data["client_name"] == project["client_name"]
        assert data["name"] == "Updated name" and data["revision"] == project["revision"] + 1
        for payload in (
            {"status": None},
            {"target_end_date": None},
            {"name": "  "},
            {"revision": 2},
        ):
            invalid = await client.patch(url, json=payload, headers=headers)
            assert invalid.status_code == 422
        stale = await client.patch(
            url,
            json={"expected_revision": project["revision"], "location": "Changed"},
            headers=headers,
        )
        assert stale.status_code == 409
        assert stale.json()["error_code"] == "PROJECT_REVISION_CONFLICT"

    async with AsyncSessionLocal() as session:
        audit = await session.scalar(
            select(ActivityLog).where(
                ActivityLog.entity_id == UUID(project["id"]),
                ActivityLog.action == "projects.updated",
            )
        )
        assert audit is not None
        assert audit.old_values == {
            "name": project["name"],
            "location": project["location"],
            "revision": 1,
        }
        assert audit.new_values == {"name": "Updated name", "location": None, "revision": 2}


async def test_project_edits_from_same_revision_serialize() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        response = await client.post(
            "/api/v1/projects", json=project_payload(), headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 201
        project = response.json()

    async def save(session: AsyncSession, name: str) -> int:
        actor = await UserRepository(session).get_by_email(credentials[0])
        assert actor is not None
        await ProjectService(session).update_project(
            UUID(project["id"]),
            ProjectUpdateRequest(name=name, expected_revision=project["revision"]),
            actor,
        )
        return 200

    results = await race_sessions(
        lambda session: save(session, "Edit one"), lambda session: save(session, "Edit two")
    )
    assert status_counts(results) == {200: 1, 409: 1}
    assert error_codes(results) == ["PROJECT_REVISION_CONFLICT"]


async def test_task_updates_keep_each_date_range_and_require_current_revision() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}
        project = (
            await client.post("/api/v1/projects", json=project_payload(), headers=headers)
        ).json()
        other = (
            await client.post("/api/v1/projects", json=project_payload(), headers=headers)
        ).json()
        url = f"/api/v1/projects/{project['id']}"
        foreign_url = f"/api/v1/projects/{other['id']}"
        created = await client.post(
            f"{url}/tasks",
            json={
                "name": "Early task",
                "baseline_start_date": "2026-06-01",
                "baseline_end_date": "2026-06-02",
            },
            headers=headers,
        )
        assert created.status_code == 201
        task = created.json()
        foreign = (
            await client.post(f"{foreign_url}/tasks", json={"name": "Other task"}, headers=headers)
        ).json()
        task_url = f"{url}/tasks/{task['id']}"
        for payload, code in (
            ({"dependency_task_id": task["id"]}, "PROJECT_TASK_DEPENDENCY_CYCLE"),
            ({"dependency_task_id": foreign["id"]}, "PROJECT_TASK_INVALID_DEPENDENCY"),
            ({"baseline_end_date": "2026-05-30"}, "PROJECT_DATE_ORDER"),
            ({"progress_percentage": "101"}, "VALIDATION_ERROR"),
        ):
            result = await client.patch(
                task_url, json={"expected_revision": task["revision"], **payload}, headers=headers
            )
            assert result.status_code == 422
            assert result.json()["error_code"] == code
        missing = await client.patch(task_url, json={"name": "Missing revision"}, headers=headers)
        assert missing.status_code == 422
        wrong_project = await client.patch(
            f"{foreign_url}/tasks/{task['id']}",
            json={"expected_revision": 1, "name": "Other project"},
            headers=headers,
        )
        assert wrong_project.status_code == 404
        update = await client.patch(
            task_url,
            json={
                "expected_revision": 1,
                "planned_start_date": "2026-06-03",
                "planned_end_date": "2026-06-04",
                "actual_start_date": "2026-06-05",
                "progress_percentage": "25.5",
                "status": "in_progress",
            },
            headers=headers,
        )
        assert update.status_code == 200, update.text
        stale = await client.patch(
            task_url, json={"expected_revision": 1, "name": "Stale rename"}, headers=headers
        )
        assert stale.status_code == 409
        timeline = await client.get(f"{url}/timeline", headers=headers)
        saved = timeline.json()["tasks"][0]
        assert saved["baseline_start_date"] == "2026-06-01"
        assert saved["planned_start_date"] == "2026-06-03"
        assert saved["actual_start_date"] == "2026-06-05" and saved["actual_end_date"] is None
        assert Decimal(saved["progress_percentage"]) == Decimal("25.50") and saved["revision"] == 2

        completed = await client.patch(
            url,
            json={"status": "completed", "expected_revision": project["revision"]},
            headers=headers,
        )
        assert completed.status_code == 200
        locked = await client.patch(
            task_url, json={"expected_revision": 2, "name": "Final edit"}, headers=headers
        )
        assert locked.status_code == 409 and locked.json()["error_code"] == "PROJECT_READ_ONLY"


async def test_concurrent_reverse_dependencies_cannot_create_cycle() -> None:
    await skip_if_database_unavailable()
    credentials = await create_user("operations_director")
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials)
        headers = {"Authorization": f"Bearer {token}"}
        project = (
            await client.post("/api/v1/projects", json=project_payload(), headers=headers)
        ).json()
        project_id = UUID(project["id"])
        tasks = [
            UUID(
                (
                    await client.post(
                        f"/api/v1/projects/{project_id}/tasks", json={"name": name}, headers=headers
                    )
                ).json()["id"]
            )
            for name in ("First", "Second")
        ]

    async def set_dependency(session: AsyncSession, task_id: UUID, dependency_id: UUID) -> int:
        actor = await UserRepository(session).get_by_email(credentials[0])
        assert actor is not None
        await ProjectService(session).update_task(
            project_id,
            task_id,
            ProjectTaskUpdateRequest(expected_revision=1, dependency_task_id=dependency_id),
            actor,
        )
        return 200

    results = await race_sessions(
        lambda session: set_dependency(session, tasks[0], tasks[1]),
        lambda session: set_dependency(session, tasks[1], tasks[0]),
    )
    assert status_counts(results) == {200: 1, 422: 1}
    assert error_codes(results) == ["PROJECT_TASK_DEPENDENCY_CYCLE"]
    async with AsyncSessionLocal() as session:
        dependencies = (
            await session.scalars(
                select(ProjectTask.dependency_task_id).where(ProjectTask.id.in_(tasks))
            )
        ).all()
        assert dependencies.count(None) == 1
