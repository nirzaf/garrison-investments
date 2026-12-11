import asyncio
from datetime import date, timedelta
from uuid import UUID, uuid4

import httpx
import pytest

from app.config import get_settings
from app.database import AsyncSessionLocal, check_database, engine
from app.main import create_app
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.utils.time import business_today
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
                employee_code=f"SUP-{uuid4().hex[:8]}",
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


def project_payload() -> dict:
    return {
        "name": f"Supervisor Flow {uuid4().hex[:6]}",
        "scope_of_work": "Civil works.",
        "target_end_date": "2026-12-31",
        "milestones": [{"name": "Mobilization", "sort_order": 1}],
        "boq_items": [
            {
                "item_code": "BOQ-001",
                "description": "Site work",
                "unit": "lot",
                "planned_quantity": "1",
                "unit_rate": "100",
            }
        ],
    }


async def setup_assigned_supervisor_project(client: httpx.AsyncClient):
    op_email, op_password = await create_user("operations_director")
    supervisor_email, supervisor_password = await create_user("site_supervisor")
    engineer_email, engineer_password = await create_user("quantity_surveyor")
    op_token = await login_for_token(client, op_email, op_password)
    supervisor_token = await login_for_token(client, supervisor_email, supervisor_password)
    engineer_token = await login_for_token(client, engineer_email, engineer_password)
    project = (
        await client.post(
            "/api/v1/projects",
            json=project_payload(),
            headers={"Authorization": f"Bearer {op_token}"},
        )
    ).json()
    supervisor = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {supervisor_token}"},
    )
    engineer = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {engineer_token}"},
    )
    await client.post(
        f"/api/v1/projects/{project['id']}/members",
        json={"user_id": supervisor.json()["id"], "role_in_project": "site_supervisor",
              "expected_revision": project["revision"]},
        headers={"Authorization": f"Bearer {op_token}"},
    )
    await client.post(
        f"/api/v1/projects/{project['id']}/members",
        json={"user_id": engineer.json()["id"], "role_in_project": "quantity_surveyor",
              "expected_revision": project["revision"] + 1},
        headers={"Authorization": f"Bearer {op_token}"},
    )
    return project, supervisor_token, engineer_token


async def test_report_option_resolution_preserves_supervisor_project_scope() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        project, supervisor_token, _ = await setup_assigned_supervisor_project(client)
        supervisor_headers = {"Authorization": f"Bearer {supervisor_token}"}
        selected = await client.get(
            "/api/v1/reports/project-options",
            headers=supervisor_headers,
            params={"selected_id": project["id"], "limit": 1},
        )
        assert selected.status_code == 200, selected.text
        assert selected.json()["selected"]["id"] == project["id"]
        assert selected.json()["items"][0]["id"] == project["id"]

        director_email, director_password = await create_user("operations_director")
        director_token = await login_for_token(client, director_email, director_password)
        foreign = await client.post(
            "/api/v1/projects",
            json=project_payload(),
            headers={"Authorization": f"Bearer {director_token}"},
        )
        assert foreign.status_code == 201, foreign.text
        denied_selection = await client.get(
            "/api/v1/reports/project-options",
            headers=supervisor_headers,
            params={"selected_id": foreign.json()["id"]},
        )
        assert denied_selection.status_code == 404


@pytest.mark.parametrize(
    ("supervisor_role", "reviewer_role"),
    [
        ("site_supervisor", "mep_project_manager"),
        ("senior_site_supervisor", "mep_project_manager"),
        ("site_supervisor", "group_project_manager"),
    ],
)
async def test_supervisor_requires_photo_and_separate_site_confirmations(
    supervisor_role: str, reviewer_role: str, monkeypatch: pytest.MonkeyPatch,
) -> None:
    await skip_if_database_unavailable()
    from tests.test_daily_reports import report_payload, setup_project_team
    from tests.test_photos import jpeg_bytes

    monkeypatch.setattr(get_settings(), "frontend_base_url", "http://localhost:4325")
    async with create_test_client() as client:
        team = await setup_project_team(
            client,
            confirm_progress=False,
            quantities=True,
            supervisor_role=supervisor_role,
            progress_reviewer_role=reviewer_role,
        )
        owner = {"Authorization": f"Bearer {team['supervisor_token']}"}
        qs = {"Authorization": f"Bearer {team['engineer_token']}"}
        engineer = {"Authorization": f"Bearer {team['progress_reviewer_token']}"}
        gpm = (
            {"Authorization": f"Bearer {team['manager_token']}"}
            if reviewer_role == "mep_project_manager" else engineer
        )
        director = {"Authorization": f"Bearer {team['op_token']}"}
        project_id = team["project_id"]
        update_id = team["supervisor_update_id"]
        path = f"/api/v1/supervisor-updates/{update_id}"

        without_photo = await client.post(
            f"{path}/submit", json={"expected_revision": 1}, headers=owner
        )
        assert without_photo.status_code == 422
        assert without_photo.json()["error_code"] == "SITE_PROGRESS_PHOTO_REQUIRED"
        image = await client.post(
            "/api/v1/photos/upload",
            files={"files": ("progress.jpg", jpeg_bytes(), "image/jpeg")},
            data={
                "entity_type": "supervisor_update",
                "entity_id": update_id,
                "classification": "operational",
            },
            headers=owner,
        )
        assert image.status_code == 201, image.text
        submitted = await client.post(
            f"{path}/submit", json={"expected_revision": 1}, headers=owner
        )
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["status"] == "pending_qs"

        assert submitted.json()["gpm_confirmation"] is True
        missing = await client.get(
            "/api/v1/supervisor-updates", params={"review_only": "true"}, headers=qs
        )
        assert missing.status_code == 422
        assert missing.json()["error_code"] == "SUPERVISOR_UPDATE_PROJECT_REQUIRED"
        pending = await client.get(
            "/api/v1/supervisor-updates",
            params={"review_only": "true", "project_id": project_id, "limit": 1,
                    "status": "pending_qs", "reporting_date": str(business_today()),
                    "supervisor_search": supervisor_role.upper()},
            headers=qs,
        )
        assert pending.status_code == 200, pending.text
        assert pending.json()["total"] == 1
        assert [row["id"] for row in pending.json()["items"]] == [update_id]
        assert pending.json()["items"][0]["supervisor_name"] == f"{supervisor_role} User"
        assert pending.json()["items"][0]["allowed_actions"] == ["review_qs"]
        decision = {"expected_submission_revision": 1, "decision": "approved"}
        for headers, stage in (
            (gpm, "engineer"),
            (owner, "qs"),
            (director, "engineer"),
            (qs, "engineer"),
        ):
            forbidden = await client.post(
                f"{path}/review", json={**decision, "stage": stage}, headers=headers
            )
            assert forbidden.status_code in {403, 409}, forbidden.text
        decisions = await asyncio.gather(*(
            client.post(f"{path}/review", json={**decision, "stage": "qs"}, headers=qs)
            for _ in range(2)
        ))
        assert sorted(response.status_code for response in decisions) == [200, 403]
        verified_qs = next(response for response in decisions if response.is_success)
        assert verified_qs.json()["status"] == "pending_engineer"

        if reviewer_role == "mep_project_manager":
            wrong_receiver = await client.post(
                f"{path}/review", json={**decision, "stage": "engineer"}, headers=engineer
            )
            assert wrong_receiver.status_code == 403
        gpm_id = (await client.get("/api/v1/auth/me", headers=gpm)).json()["id"]
        assert verified_qs.json()["pending_reviewer_id"] == gpm_id
        inbox = await client.get("/api/v1/notifications", headers=gpm)
        matching = [row for row in inbox.json()["items"] if row["reference_id"] == update_id]
        assert len(matching) == 1
        assert matching[0]["title"] == "Site progress awaiting GPM confirmation"
        assert f"updateId={update_id}" in matching[0]["body"]

        report = await client.post(
            "/api/v1/reports", json=report_payload(project_id, update_id), headers=qs
        )
        assert report.status_code == 201, report.text
        premature = await client.post(f"/api/v1/reports/{report.json()['id']}/submit", headers=qs)
        assert premature.status_code == 409
        assert premature.json()["error_code"] == "SUPERVISOR_UPDATE_NOT_CONFIRMED"

        returned = await client.post(
            f"{path}/review",
            json={
                **decision,
                "stage": "engineer",
                "decision": "returned",
                "comments": "Check the work scope.",
            },
            headers=gpm,
        )
        assert returned.status_code == 200, returned.text
        history = await client.get(f"{path}/submissions", headers=owner)
        correction = await client.put(
            path,
            json={
                **history.json()[0]["requirements"],
                "expected_revision": returned.json()["revision"],
                "activity_scope": "Corrected work scope",
            },
            headers=owner,
        )
        assert correction.status_code == 200, correction.text
        retained = await client.delete(f"/api/v1/photos/{image.json()[0]['id']}", headers=owner)
        assert retained.status_code == 409
        assert retained.json()["error_code"] == "PHOTO_RETAINED_EVIDENCE"
        resubmitted = await client.post(
            f"{path}/submit",
            json={"expected_revision": correction.json()["revision"]},
            headers=owner,
        )
        assert resubmitted.status_code == 200, resubmitted.text
        assert (resubmitted.json()["status"], resubmitted.json()["submission_revision"]) == (
            "pending_qs",
            2,
        )

        stale = await client.post(f"{path}/review", json={**decision, "stage": "qs"}, headers=qs)
        assert stale.status_code == 409
        assert stale.json()["error_code"] == "SUBMISSION_REVISION_CONFLICT"
        for stage, headers in (("qs", qs), ("engineer", gpm)):
            approved = await client.post(
                f"{path}/review",
                json={**decision, "expected_submission_revision": 2, "stage": stage},
                headers=headers,
            )
            assert approved.status_code == 200, approved.text
        history = await client.get(f"{path}/submissions", headers=owner)
        assert [row["engineer_decision"] for row in history.json()] == ["approved", "returned"]
        assert [row["gpm_confirmation"] for row in history.json()] == [True, True]
        for headers in (owner, qs):
            notices = await client.get("/api/v1/notifications", headers=headers)
            decisions = [
                row["title"] for row in notices.json()["items"]
                if row["reference_id"] == update_id
            ]
            assert "Site progress confirmed" in decisions
        from tests.test_blocking_io_offload import pdf_text

        eligible = history.json()[0]["evidence_ids"]
        assert eligible
        printed = await client.get(
            f"{path}/pdf", params={"photo_id": eligible[0], "project_id": project_id},
            headers=owner,
        )
        assert printed.status_code == 200, printed.text
        assert "VERIFIED SITE UPDATE" in pdf_text(printed.content)
        assert "Selected photo 1" in pdf_text(printed.content)
        denied = await client.get(
            f"{path}/pdf", params={"photo_id": eligible[0], "project_id": project_id},
            headers={"Authorization": f"Bearer {team['non_submitter_token']}"},
        )
        assert denied.status_code in (403, 404)

        final = await client.post(f"/api/v1/reports/{report.json()['id']}/submit", headers=qs)
        assert final.status_code == 200, final.text
        no_project = await client.get("/api/v1/supervisor-updates", headers=qs)
        assert no_project.status_code == 422
        assert no_project.json()["error_code"] == "SUPERVISOR_UPDATE_PROJECT_REQUIRED"
        other = await client.get(
            "/api/v1/supervisor-updates",
            params={"project_id": str(uuid4()), "status": "draft"},
            headers=qs,
        )
        assert other.status_code == 404


async def test_confirmed_progress_correction_preserves_original() -> None:
    await skip_if_database_unavailable()
    from tests.test_daily_reports import report_payload, setup_project_team
    from tests.test_photos import jpeg_bytes

    async with create_test_client() as client:
        team = await setup_project_team(client)
        owner = {"Authorization": f"Bearer {team['supervisor_token']}"}
        engineer = {"Authorization": f"Bearer {team['progress_reviewer_token']}"}
        director = {"Authorization": f"Bearer {team['op_token']}"}
        update_id = team["supervisor_update_id"]
        base = "/api/v1/supervisor-updates"
        lookup = await client.get(base, params={"update_id": update_id}, headers=owner)
        original = lookup.json()["items"][0]
        correction = {
            **original,
            "expected_revision": original["revision"],
            "reason": "Correct completed work description",
            "progress_notes": "Corrected progress",
        }
        created = await client.post(
            f"{base}/{update_id}/correction", json=correction, headers=owner
        )
        assert created.status_code == 201, created.text
        assert created.json()["previous_id"] == update_id
        duplicate = await client.post(
            f"{base}/{update_id}/correction", json=correction, headers=owner
        )
        assert duplicate.status_code == 409, duplicate.text
        draft = created.json()
        uploaded = await client.post(
            "/api/v1/photos/upload",
            data={
                "entity_type": "supervisor_update",
                "entity_id": draft["id"],
                "classification": "operational",
            },
            files={"files": ("corrected.jpg", jpeg_bytes(), "image/jpeg")},
            headers=owner,
        )
        assert uploaded.status_code == 201, uploaded.text
        submitted = await client.post(
            f"{base}/{draft['id']}/submit",
            json={"expected_revision": draft["revision"]},
            headers=owner,
        )
        assert submitted.status_code == 200, submitted.text
        verified = await client.post(
            f"{base}/{draft['id']}/review",
            json={"decision": "approved", "stage": "engineer", "expected_submission_revision": 1},
            headers=engineer,
        )
        assert verified.status_code == 200, verified.text
        retained = await client.get(base, params={"update_id": update_id}, headers=owner)
        assert retained.json()["items"][0]["progress_notes"] == original["progress_notes"]
        assert not retained.json()["items"][0]["eligible_for_report"]
        latest = await client.get(base, params={"update_id": draft["id"]}, headers=owner)
        assert latest.json()["items"][0]["eligible_for_report"]
        report_headers = {"Authorization": f"Bearer {team['engineer_token']}"}
        report = await client.post(
            "/api/v1/reports",
            json=report_payload(team["project_id"], draft["id"]),
            headers=report_headers,
        )
        assert report.status_code == 201, report.text
        submitted_report = await client.post(
            f"/api/v1/reports/{report.json()['id']}/submit", headers=report_headers
        )
        assert submitted_report.status_code == 200, submitted_report.text
        linked = await client.get(base, params={"update_id": draft["id"]}, headers=owner)
        assert linked.json()["items"][0]["verified_report_id"] == report.json()["id"]
        assert not linked.json()["items"][0]["eligible_for_report"]
        summary = await client.get("/api/v1/dashboard/summary", headers=director)
        assert summary.status_code == 200, summary.text


async def test_supervisor_can_autosave_existing_draft_update() -> None:
    await skip_if_database_unavailable()

    async with create_test_client() as client:
        project, supervisor_token, _ = await setup_assigned_supervisor_project(client)
        payload = {
            "project_id": project["id"],
            "update_date": str(business_today()),
            "day_type": "weekday",
            "work_location": "Zone A",
            "attendance_count": 12,
            "overtime_hours": "2",
            "progress_notes": "Completed shuttering.",
            "delay_notes": "No delays.",
            "required_notes": "Safety toolbox talk completed.",
            "attachment_refs": [{"name": "zone-a.jpg", "kind": "photo"}],
        }
        update = (
            await client.post(
                "/api/v1/supervisor-updates",
                json=payload,
                headers={"Authorization": f"Bearer {supervisor_token}"},
            )
        ).json()
        autosave_response = await client.put(
            f"/api/v1/supervisor-updates/{update['id']}",
            json={**payload, "attendance_count": 14, "progress_notes": "Autosaved progress."},
            headers={"Authorization": f"Bearer {supervisor_token}"},
        )

        assert autosave_response.status_code == 200
        autosaved = autosave_response.json()
        assert autosaved["attendance_count"] == 14
        assert autosaved["progress_notes"] == "Autosaved progress."


async def test_unassigned_supervisor_cannot_create_update() -> None:
    await skip_if_database_unavailable()
    op_email, op_password = await create_user("operations_director")
    supervisor_email, supervisor_password = await create_user("site_supervisor")

    async with create_test_client() as client:
        op_token = await login_for_token(client, op_email, op_password)
        supervisor_token = await login_for_token(client, supervisor_email, supervisor_password)
        project = (
            await client.post(
                "/api/v1/projects",
                json=project_payload(),
                headers={"Authorization": f"Bearer {op_token}"},
            )
        ).json()
        response = await client.post(
            "/api/v1/supervisor-updates",
            json={
                "project_id": project["id"],
                "update_date": str(business_today()),
                "work_location": "Zone B",
                "attendance_count": 5,
                "progress_notes": "Started cleanup.",
                "required_notes": "No incidents.",
            },
            headers={"Authorization": f"Bearer {supervisor_token}"},
        )

        assert response.status_code == 404


async def test_previous_date_update_is_blocked_for_supervisor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await skip_if_database_unavailable()
    import structlog
    from structlog.testing import capture_logs

    import app.services.reporting_service as reporting_service

    async with create_test_client() as client:
        project, supervisor_token, _ = await setup_assigned_supervisor_project(client)
        today = business_today()
        submitted_date = today - timedelta(days=3)
        sensitive_marker = "SENTINEL_PRIVATE_PROGRESS_CONTENT"
        with capture_logs() as logs:
            monkeypatch.setattr(
                reporting_service,
                "logger",
                structlog.get_logger("app.services.reporting"),
            )
            response = await client.post(
                "/api/v1/supervisor-updates",
                json={
                    "project_id": project["id"],
                    "update_date": str(submitted_date),
                    "work_location": "Zone C",
                    "attendance_count": 5,
                    "progress_notes": sensitive_marker,
                    "required_notes": "Requires approval.",
                },
                headers={"Authorization": f"Bearer {supervisor_token}"},
            )

        assert response.status_code == 409
        body = response.json()
        assert body["error_code"] == "PREVIOUS_DATE_UPDATE_UNSUPPORTED"
        assert body["errors"][0]["field"] == "update_date"
        assert "server business date is" in body["errors"][0]["message"]
        assert str(today) in body["errors"][0]["message"]
        assert str(today - timedelta(days=1)) in body["errors"][0]["message"]
        assert "contact Operations" in body["errors"][0]["message"]
        assert sensitive_marker not in response.text

        diagnostic = next(
            log for log in logs if log.get("event") == "supervisor_update_date_rejected"
        )
        assert diagnostic["request_id"] == response.headers["x-request-id"]
        assert diagnostic["route_template"] == "/api/v1/supervisor-updates"
        assert diagnostic["method"] == "POST"
        assert diagnostic["error_code"] == "PREVIOUS_DATE_UPDATE_UNSUPPORTED"
        assert diagnostic["submitted_reporting_date"] == str(submitted_date)
        assert diagnostic["stored_reporting_date"] is None
        assert diagnostic["server_business_date"] == str(today)
        assert diagnostic["earliest_permitted_date"] == str(today - timedelta(days=1))
        assert "release_version" in diagnostic
        assert sensitive_marker not in repr(diagnostic)


async def test_date_rejection_preserves_draft_photo_and_accepts_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await skip_if_database_unavailable()
    import structlog
    from structlog.testing import capture_logs

    import app.services.reporting_service as reporting_service
    from tests.test_daily_reports import setup_project_team
    from tests.test_photos import jpeg_bytes

    async with create_test_client() as client:
        team = await setup_project_team(client, confirm_progress=False, quantities=True)
        owner = {"Authorization": f"Bearer {team['supervisor_token']}"}
        base = "/api/v1/supervisor-updates"
        update_id = team["supervisor_update_id"]
        today = business_today()
        initial = await client.get(base, params={"update_id": update_id}, headers=owner)
        assert initial.status_code == 200, initial.text
        saved = initial.json()["items"][0]
        assert saved["update_date"] == str(today)

        uploaded = await client.post(
            "/api/v1/photos/upload",
            files={"files": ("progress.jpg", jpeg_bytes(), "image/jpeg")},
            data={
                "entity_type": "supervisor_update",
                "entity_id": update_id,
                "classification": "operational",
            },
            headers=owner,
        )
        assert uploaded.status_code == 201, uploaded.text
        photo_id = uploaded.json()[0]["id"]

        def payload(update_date: date, expected_revision: int) -> dict:
            return {
                "project_id": team["project_id"],
                "update_date": str(update_date),
                "day_type": "weekday",
                "work_location": "Zone A",
                "attendance_count": 8,
                "overtime_hours": "1",
                "activity_scope": "Civil works in Zone A",
                "remaining_work": "Inspect and backfill",
                "completed_area": None,
                "completed_quantity": "25.000",
                "quantity_unit": "m3",
                "progress_percentage": None,
                "progress_notes": "Completed excavation.",
                "delay_notes": None,
                "required_notes": "No incidents.",
                "expected_revision": expected_revision,
                "attachment_refs": [],
            }

        with capture_logs() as logs:
            monkeypatch.setattr(
                reporting_service,
                "logger",
                structlog.get_logger("app.services.reporting"),
            )
            rejected = await client.put(
                f"{base}/{update_id}",
                json=payload(today - timedelta(days=3), saved["revision"]),
                headers=owner,
            )
        assert rejected.status_code == 409, rejected.text
        assert rejected.json()["error_code"] == "PREVIOUS_DATE_UPDATE_UNSUPPORTED"
        assert rejected.json()["errors"][0]["field"] == "update_date"
        diagnostic = next(
            log for log in logs if log.get("event") == "supervisor_update_date_rejected"
        )
        assert diagnostic["request_id"] == rejected.headers["x-request-id"]
        assert diagnostic["route_template"] == "/api/v1/supervisor-updates/{update_id}"
        assert diagnostic["method"] == "PUT"
        assert diagnostic["submitted_reporting_date"] == str(today - timedelta(days=3))
        assert diagnostic["stored_reporting_date"] == str(today)

        unchanged = await client.get(base, params={"update_id": update_id}, headers=owner)
        assert unchanged.status_code == 200, unchanged.text
        current = unchanged.json()["items"][0]
        assert current["update_date"] == str(today)
        assert current["revision"] == saved["revision"]
        photos = await client.get(
            "/api/v1/photos",
            params={"entity_type": "supervisor_update", "entity_id": update_id},
            headers=owner,
        )
        assert photos.status_code == 200, photos.text
        assert [photo["id"] for photo in photos.json()["items"]] == [photo_id]

        boundary = await client.put(
            f"{base}/{update_id}",
            json=payload(today - timedelta(days=1), current["revision"]),
            headers=owner,
        )
        assert boundary.status_code == 200, boundary.text
        assert boundary.json()["update_date"] == str(today - timedelta(days=1))
        assert boundary.json()["revision"] == current["revision"] + 1

        same_day = await client.put(
            f"{base}/{update_id}",
            json=payload(today, boundary.json()["revision"]),
            headers=owner,
        )
        assert same_day.status_code == 200, same_day.text
        assert same_day.json()["update_date"] == str(today)
        submitted = await client.post(
            f"{base}/{update_id}/submit",
            json={"expected_revision": same_day.json()["revision"]},
            headers=owner,
        )
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["status"] == "pending_qs"


async def test_qs_review_isolates_five_projects_and_retains_legacy_assignments() -> None:
    from app.models.supervisor_update import SupervisorUpdateSubmission
    from tests.test_daily_reports import setup_project_team
    from tests.test_photos import jpeg_bytes

    await skip_if_database_unavailable()
    async with create_test_client() as client:
        teams = [
            await setup_project_team(client, confirm_progress=False, quantities=True)
            for _ in range(5)
        ]

        def auth(team: dict[str, str], key: str) -> dict[str, str]:
            return {"Authorization": f"Bearer {team[key]}"}

        async def submit(team: dict[str, str]) -> httpx.Response:
            update_id = team["supervisor_update_id"]
            owner = auth(team, "supervisor_token")
            photo = await client.post(
                "/api/v1/photos/upload",
                files={"files": ("progress.jpg", jpeg_bytes(), "image/jpeg")},
                data={
                    "entity_type": "supervisor_update", "entity_id": update_id,
                    "classification": "operational",
                },
                headers=owner,
            )
            assert photo.status_code == 201, photo.text
            return await client.post(
                f"/api/v1/supervisor-updates/{update_id}/submit",
                json={"expected_revision": 1}, headers=owner,
            )

        first, second, third, legacy, unstaffed = teams
        qs = auth(first, "engineer_token")
        qs_id = (await client.get("/api/v1/auth/me", headers=qs)).json()["id"]
        second_project = f"/api/v1/projects/{second['project_id']}"
        director = auth(second, "op_token")
        second_revision = (await client.get(second_project, headers=director)).json()["revision"]
        assigned = await client.post(
            f"{second_project}/members",
            json={"user_id": qs_id, "role_in_project": "quantity_surveyor",
                  "expected_revision": second_revision},
            headers=director,
        )
        assert assigned.status_code == 201, assigned.text

        for team in (first, second, third, legacy):
            submitted = await submit(team)
            assert submitted.status_code == 200, submitted.text
            assert submitted.json()["status"] == "pending_qs"

        endpoint = "/api/v1/supervisor-updates"
        for team, status, expected_ids in (
            (first, 200, [first["supervisor_update_id"]]),
            (second, 200, []),
            (third, 200, []),
        ):
            listing = await client.get(
                endpoint,
                params={
                    "review_only": True, "project_id": team["project_id"], "status": "pending_qs",
                },
                headers=qs,
            )
            assert listing.status_code == status, listing.text
            if status == 200:
                assert listing.json()["total"] == len(expected_ids)
                assert [row["id"] for row in listing.json()["items"]] == expected_ids

        foreign_manager = auth(second, "manager_token")
        foreign_review_queue = await client.get(
            endpoint,
            params={
                "review_only": True,
                "project_id": third["project_id"],
                "status": "pending_qs",
            },
            headers=foreign_manager,
        )
        assert foreign_review_queue.status_code == 404

        hidden_id = second["supervisor_update_id"]
        forged = await client.get(
            endpoint,
            params={"review_only": True, "project_id": first["project_id"], "update_id": hidden_id},
            headers=qs,
        )
        assert forged.status_code == 200
        assert forged.json() == {"items": [], "total": 0}
        history = await client.get(f"{endpoint}/{hidden_id}/submissions", headers=qs)
        assert history.status_code == 404
        denied = await client.post(
            f"{endpoint}/{hidden_id}/review",
            json={"expected_submission_revision": 1, "stage": "qs", "decision": "approved"},
            headers=qs,
        )
        assert denied.status_code == 404

        third_id = third["supervisor_update_id"]
        third_review = f"{endpoint}/{third_id}/review"
        third_qs = auth(third, "engineer_token")
        third_gpm = auth(third, "manager_token")
        rejected = await client.post(
            third_review, headers=third_qs,
            json={"expected_submission_revision": 1, "stage": "qs", "decision": "rejected"},
        )
        assert rejected.status_code == 422
        assert rejected.json()["error_code"] == "DECISION_REASON_REQUIRED"
        verified = await client.post(
            third_review, headers=third_qs,
            json={"expected_submission_revision": 1, "stage": "qs", "decision": "approved"},
        )
        assert verified.status_code == 200, verified.text
        rejected = await client.post(
            third_review, headers=third_gpm,
            json={"expected_submission_revision": 1, "stage": "engineer", "decision": "rejected",
                  "comments": "The submitted photograph does not support the completed area."},
        )
        assert rejected.status_code == 200, rejected.text
        assert rejected.json()["status"] == "rejected"
        for headers in (third_qs, auth(third, "supervisor_token")):
            notifications = await client.get("/api/v1/notifications", headers=headers)
            assert any(
                row["title"] == "Site progress rejected" and row["reference_id"] == third_id
                for row in notifications.json()["items"]
            )

        # Pre-change snapshots recorded the engineer but lacked a confirmation-role marker.
        legacy_id = legacy["supervisor_update_id"]
        mep = auth(legacy, "progress_reviewer_token")
        mep_id = (await client.get("/api/v1/auth/me", headers=mep)).json()["id"]
        async with AsyncSessionLocal() as session:
            snapshot = await session.get(SupervisorUpdateSubmission, (UUID(legacy_id), 1))
            assert snapshot is not None
            snapshot.requirements = {
                key: value for key, value in snapshot.requirements.items()
                if key != "confirmation_role"
            }
            snapshot.engineer_id = UUID(mep_id)
            await session.commit()
        legacy_qs = auth(legacy, "engineer_token")
        for stage, headers in (("qs", legacy_qs), ("engineer", mep)):
            decided = await client.post(
                f"{endpoint}/{legacy_id}/review",
                json={"expected_submission_revision": 1, "stage": stage, "decision": "approved"},
                headers=headers,
            )
            assert decided.status_code == 200, decided.text
            assert decided.json()["gpm_confirmation"] is False
            if stage == "qs":
                assert decided.json()["pending_reviewer_id"] == mep_id

        project = f"/api/v1/projects/{unstaffed['project_id']}"
        director = auth(unstaffed, "op_token")
        gpm = auth(unstaffed, "manager_token")
        gpm_id = (await client.get("/api/v1/auth/me", headers=gpm)).json()["id"]
        revision = (await client.get(project, headers=director)).json()["revision"]
        revoked = await client.delete(
            f"{project}/members/{gpm_id}", params={"expected_revision": revision}, headers=director
        )
        assert revoked.status_code == 200, revoked.text
        unavailable = await submit(unstaffed)
        assert unavailable.status_code == 409, unavailable.text
        assert unavailable.json()["error_code"] == "SITE_PROGRESS_GPM_REQUIRED"
        unchanged = await client.get(
            f"{endpoint}/{unstaffed['supervisor_update_id']}/submissions",
            headers=auth(unstaffed, "supervisor_token"),
        )
        assert unchanged.json() == []
