"""Verify RBAC-02 server-authoritative action projections, parity, and bounded query counts."""

from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, select

from app.database import AsyncSessionLocal, engine
from app.models.hr import HrClearanceStep, HrEmployee, HrOffboardingCase
from app.models.inventory import InventoryRegistration, StorageLocation
from app.models.project_member import ProjectMember
from app.models.supervisor_update import SupervisorUpdate
from app.models.user import User
from app.services.document_service import DocumentService
from app.services.inventory_registration_service import InventoryRegistrationService
from app.services.report_service import ReportService
from app.services.reporting_service import ReportingService
from app.services.supplier_service import SupplierService
from app.utils.time import business_today
from tests.test_daily_reports import (
    create_test_client,
    create_user,
    login_for_token,
    prevent_email_enqueue,
    report_payload_without_materials,
    setup_project_team,
    skip_if_database_unavailable,
)
from tests.test_documents import pdf_bytes
from tests.test_photos import jpeg_bytes

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


@contextmanager
def count_queries():
    counter = {"count": 0}

    def listener(*_args, **_kwargs) -> None:
        counter["count"] += 1

    event.listen(engine.sync_engine, "before_cursor_execute", listener)
    try:
        yield counter
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", listener)


async def _user_by_token(client, token: str) -> User:
    me = (await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})).json()
    async with AsyncSessionLocal() as session:
        user = await session.get(User, UUID(me["id"]))
        assert user is not None
        return user


async def test_offboarding_register_projects_clearance_in_fixed_queries() -> None:
    await skip_if_database_unavailable()
    path = "/api/v1/hr/offboarding"
    areas = ("site", "store_inventory", "it_admin", "finance_accounts", "hr")
    stamp = datetime(2026, 1, 1, tzinfo=UTC)
    seed = uuid4().hex[:8]

    async with create_test_client() as client:
        hr_token = await login_for_token(client, *(await create_user("hr_manager")))
        supervisor_token = await login_for_token(client, *(await create_user("site_supervisor")))
        headers = {"Authorization": f"Bearer {hr_token}"}
        initial = await client.get(path, headers=headers)
        assert initial.status_code == 200
        earlier_count = initial.json()["total"]
        expected: dict[str, dict] = {}
        counts = []

        for start, stop in ((0, 1), (1, 100)):
            async with AsyncSessionLocal() as session:
                for index in range(start, stop):
                    employee_id, case_id = uuid4(), uuid4()
                    name = f"Synthetic offboarding {seed} {index}"
                    created_at = stamp + timedelta(minutes=index)
                    session.add(HrEmployee(
                        id=employee_id,
                        employee_code=f"OFF-{seed}-{index}",
                        first_name="Synthetic",
                        last_name=f"Offboarding {index}",
                        full_name=name,
                        deleted_at=stamp if index == 0 else None,
                    ))
                    await session.flush()
                    session.add(HrOffboardingCase(
                        id=case_id,
                        employee_id=employee_id,
                        last_working_date=stamp.date(),
                        separation_type="resignation",
                        status="completed",
                        created_at=created_at,
                    ))
                    await session.flush()
                    session.add_all(HrClearanceStep(
                        offboarding_case_id=case_id,
                        department_area=area,
                        title=f"Clearance {area}",
                        status="cleared",
                    ) for area in areas)
                    expected[str(case_id)] = {
                        "employee_id": str(employee_id),
                        "employee_name": name if index else None,
                        "status": "completed",
                    }
                await session.commit()

            with count_queries() as statements:
                reply = await client.get(path, headers=headers)
            counts.append(statements["count"])
            assert reply.status_code == 200, reply.text
            payload = reply.json()
            assert payload["total"] == earlier_count + stop
            cases = [row for row in payload["items"] if row["id"] in expected]
            assert [row["id"] for row in cases] == list(reversed(expected))
            for row in cases:
                assert {key: row[key] for key in expected[row["id"]]} == expected[row["id"]]
                assert [step["department_area"] for step in row["steps"]] == sorted(areas)
                assert all(step["offboarding_case_id"] == row["id"] for step in row["steps"])

        assert counts[0] == counts[1]
        scoped = await client.get(
            path, params={"employee_id": cases[0]["employee_id"]}, headers=headers
        )
        assert scoped.status_code == 200
        assert scoped.json() == {"items": [cases[0]], "total": 1}
        denied = await client.get(
            path,
            params={"employee_id": cases[0]["employee_id"]},
            headers={"Authorization": f"Bearer {supervisor_token}"},
        )
        assert denied.status_code == 403
        assert denied.json()["error_code"] == "PERMISSION_DENIED"
        assert cases[0]["employee_name"] not in denied.text


async def test_inventory_registration_allowed_actions_parity_and_query_bound() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        op_headers = {"Authorization": f"Bearer {team['op_token']}"}
        supervisor_headers = {"Authorization": f"Bearer {team['supervisor_token']}"}
        reviewer_headers = {"Authorization": f"Bearer {team['progress_reviewer_token']}"}
        outsider_email, outsider_password = await create_user("mep_project_manager")
        outsider_token = await login_for_token(client, outsider_email, outsider_password)
        outsider_headers = {"Authorization": f"Bearer {outsider_token}"}
        other_sup_email, other_sup_pw = await create_user("site_supervisor")
        other_sup_token = await login_for_token(client, other_sup_email, other_sup_pw)

        async with AsyncSessionLocal() as session:
            location = StorageLocation(
                project_id=UUID(team["project_id"]),
                name="Projection Stockroom",
                code=f"PRJ-{uuid4().hex[:6]}",
                location_type="project_site",
            )
            outsider_user = await session.scalar(
                select(User).where(User.email == outsider_email)
            )
            other_sup = await session.scalar(select(User).where(User.email == other_sup_email))
            assert outsider_user is not None and other_sup is not None
            session.add_all(
                [
                    location,
                    ProjectMember(project_id=UUID(team["project_id"]), user_id=other_sup.id),
                ]
            )
            await session.commit()
            await session.refresh(location)
            location_id = str(location.id)

        draft_body = {
            "project_id": team["project_id"],
            "location_id": location_id,
            "name": "Projection Pump",
            "description": "Submersible pump",
            "category": "material",
            "unit": "Nos",
            "quantity": "2",
            "condition": "new",
            "received_date": date.today().isoformat(),
        }
        reg_url = "/api/v1/inventory/registrations"
        created = await client.post(reg_url, json=draft_body, headers=supervisor_headers)
        assert created.status_code == 201, created.text
        reg = created.json()
        assert reg["allowed_actions"] == ["submit"]

        # Unrelated actors do not get submit/review actions on this draft.
        other_sup_headers = {"Authorization": f"Bearer {other_sup_token}"}
        other_list = await client.get(reg_url, headers=other_sup_headers)
        assert other_list.status_code == 200
        assert other_list.json()["items"] == []
        reviewer_drafts = await client.get(reg_url, headers=reviewer_headers)
        assert reviewer_drafts.status_code == 200
        assert all(item["id"] != reg["id"] for item in reviewer_drafts.json()["items"])

        upload = await client.post(
            "/api/v1/photos/upload",
            data={
                "entity_type": "inventory_registration",
                "entity_id": reg["id"],
                "classification": "operational",
            },
            files={"files": ("item.jpg", jpeg_bytes(), "image/jpeg")},
            headers=supervisor_headers,
        )
        assert upload.status_code == 201, upload.text

        submitted = await client.post(
            f"{reg_url}/{reg['id']}/submit",
            json={"expected_submission_revision": reg["submission_revision"]},
            headers=supervisor_headers,
        )
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["allowed_actions"] == []

        reviewer_list = await client.get(
            reg_url, params={"registration_id": reg["id"]}, headers=reviewer_headers
        )
        assert reviewer_list.status_code == 200
        assert reviewer_list.json()["items"][0]["allowed_actions"] == [
            "approve",
            "reject",
            "return",
        ]

        # Operations director (read-only observer here) and non-member MEP PM get no review action.
        director_view = await client.get(
            reg_url, params={"registration_id": reg["id"]}, headers=op_headers
        )
        assert director_view.json()["items"][0]["allowed_actions"] == []
        outsider_view = await client.get(
            reg_url, params={"registration_id": reg["id"]}, headers=outsider_headers
        )
        assert outsider_view.json()["items"] == []

        returned = await client.post(
            f"{reg_url}/{reg['id']}/decision",
            json={
                "expected_submission_revision": 1,
                "decision": "returned",
                "comments": "Clarify model",
            },
            headers=reviewer_headers,
        )
        assert returned.status_code == 200, returned.text
        assert returned.json()["allowed_actions"] == []

        # Replaying stale decision against non-pending registration returns 409.
        stale = await client.post(
            f"{reg_url}/{reg['id']}/decision",
            json={"expected_submission_revision": 1, "decision": "approved"},
            headers=reviewer_headers,
        )
        assert stale.status_code == 409

        sup_returned = await client.get(
            reg_url, params={"registration_id": reg["id"]}, headers=supervisor_headers
        )
        assert sup_returned.json()["items"][0]["allowed_actions"] == ["correct"]

        corrected = await client.post(
            f"{reg_url}/{reg['id']}/correction",
            json={
                **draft_body,
                "expected_submission_revision": 1,
                "reason": "Fix description",
                "description": "Updated pump",
            },
            headers=supervisor_headers,
        )
        assert corrected.status_code == 201, corrected.text
        assert corrected.json()["allowed_actions"] == ["submit"]

        history = await client.get(
            f"{reg_url}/{corrected.json()['id']}/history", headers=supervisor_headers
        )
        assert history.status_code == 200
        by_id = {row["id"]: row["allowed_actions"] for row in history.json()}
        assert by_id[reg["id"]] == []
        assert by_id[corrected.json()["id"]] == ["submit"]

        # Create extra rows and check registration_actions query count stays bounded (1 vs 3 rows).
        extra_ids: list[UUID] = [UUID(reg["id"])]
        for idx in range(2):
            extra = await client.post(
                reg_url,
                json={**draft_body, "name": f"Extra Item {idx}"},
                headers=supervisor_headers,
            )
            assert extra.status_code == 201
            extra_ids.append(UUID(extra.json()["id"]))

        supervisor_actor = await _user_by_token(client, team["supervisor_token"])
        async with AsyncSessionLocal() as session:
            rows = list(
                await session.scalars(
                    select(InventoryRegistration).where(InventoryRegistration.id.in_(extra_ids))
                )
            )
            svc = InventoryRegistrationService(session)
            correction_candidate = next(row for row in rows if row.id == UUID(reg["id"]))
            with count_queries() as single:
                await svc.registration_actions([correction_candidate], supervisor_actor)
            with count_queries() as multi:
                await svc.registration_actions(rows, supervisor_actor)
            assert multi["count"] == single["count"]


async def test_supervisor_update_allowed_actions_parity_and_query_bound() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client, confirm_progress=False, quantities=True)
        sup_headers = {"Authorization": f"Bearer {team['supervisor_token']}"}
        qs_headers = {"Authorization": f"Bearer {team['engineer_token']}"}
        mep_headers = {"Authorization": f"Bearer {team['progress_reviewer_token']}"}
        eng_headers = {"Authorization": f"Bearer {team['manager_token']}"}
        update_id = team["supervisor_update_id"]
        base = "/api/v1/supervisor-updates"

        draft_list = await client.get(base, params={"update_id": update_id}, headers=sup_headers)
        draft = draft_list.json()["items"][0]
        assert draft["allowed_actions"] == ["edit", "submit"]

        up = await client.post(
            "/api/v1/photos/upload",
            data={
                "entity_type": "supervisor_update",
                "entity_id": update_id,
                "classification": "operational",
            },
            files={"files": ("progress.jpg", jpeg_bytes(), "image/jpeg")},
            headers=sup_headers,
        )
        assert up.status_code == 201

        sub = await client.post(
            f"{base}/{update_id}/submit",
            json={"expected_revision": draft["revision"]},
            headers=sup_headers,
        )
        assert sub.status_code == 200
        assert sub.json()["status"] == "pending_qs"
        assert sub.json()["allowed_actions"] == []

        qs_view = await client.get(
            base,
            params={"update_id": update_id, "project_id": team["project_id"], "review_only": True},
            headers=qs_headers,
        )
        assert qs_view.status_code == 200, qs_view.text
        assert qs_view.json()["items"][0]["allowed_actions"] == ["review_qs"]
        eng_view = await client.get(base, params={"update_id": update_id}, headers=eng_headers)
        assert eng_view.json()["items"][0]["allowed_actions"] == []
        premature = await client.post(
            f"{base}/{update_id}/review",
            json={"expected_submission_revision": 1, "stage": "engineer", "decision": "approved"},
            headers=eng_headers,
        )
        assert premature.status_code == 403
        assert premature.json()["error_code"] == "PERMISSION_DENIED"
        unchanged = await client.get(
            base,
            params={"update_id": update_id, "project_id": team["project_id"], "review_only": True},
            headers=qs_headers,
        )
        assert unchanged.status_code == 200
        assert unchanged.json()["items"][0]["status"] == "pending_qs"

        qs_rev = await client.post(
            f"{base}/{update_id}/review",
            json={"expected_submission_revision": 1, "stage": "qs", "decision": "approved"},
            headers=qs_headers,
        )
        assert qs_rev.status_code == 200
        assert qs_rev.json()["status"] == "pending_engineer"
        assert qs_rev.json()["allowed_actions"] == []

        eng_view2 = await client.get(base, params={"update_id": update_id}, headers=eng_headers)
        assert eng_view2.json()["items"][0]["allowed_actions"] == ["review_engineer"]

        mep_view = await client.get(base, params={"update_id": update_id}, headers=mep_headers)
        assert mep_view.json()["items"][0]["allowed_actions"] == []

        eng_rev = await client.post(
            f"{base}/{update_id}/review",
            json={"expected_submission_revision": 1, "stage": "engineer", "decision": "approved"},
            headers=eng_headers,
        )
        assert eng_rev.status_code == 200
        assert eng_rev.json()["status"] == "verified"

        stale_review = await client.post(
            f"{base}/{update_id}/review",
            json={"expected_submission_revision": 1, "stage": "engineer", "decision": "approved"},
            headers=eng_headers,
        )
        assert stale_review.status_code in (403, 409)

        sup_verified = await client.get(base, params={"update_id": update_id}, headers=sup_headers)
        verified_item = sup_verified.json()["items"][0]
        assert verified_item["allowed_actions"] == ["correct"]

        # Create correction draft -> original verified item hides "correct".
        corr = await client.post(
            f"{base}/{update_id}/correction",
            json={
                **verified_item,
                "expected_revision": verified_item["revision"],
                "reason": "Adjust quantity note",
                "progress_notes": "Adjusted note",
            },
            headers=sup_headers,
        )
        assert corr.status_code == 201
        assert corr.json()["allowed_actions"] == ["edit", "submit"]
        sup_verified_after = await client.get(
            base, params={"update_id": update_id}, headers=sup_headers
        )
        assert sup_verified_after.json()["items"][0]["allowed_actions"] == []

        # Create extra updates to verify bounded query count in describe_updates.
        extra_ids = [UUID(update_id), UUID(corr.json()["id"])]
        for day_offset in (1, 2):
            res = await client.post(
                base,
                json={
                    "project_id": team["project_id"],
                    "update_date": str(business_today() + timedelta(days=day_offset)),
                    "day_type": "weekday",
                    "work_location": "Zone B",
                    "attendance_count": 4,
                    "overtime_hours": "0",
                    "activity_scope": "Concrete",
                    "remaining_work": "Cure",
                    "progress_notes": "Poured",
                    "required_notes": "None",
                },
                headers=sup_headers,
            )
            assert res.status_code == 201
            extra_ids.append(UUID(res.json()["id"]))

        sup_actor = await _user_by_token(client, team["supervisor_token"])
        async with AsyncSessionLocal() as session:
            rows = list(
                await session.scalars(
                    select(SupervisorUpdate).where(SupervisorUpdate.id.in_(extra_ids))
                )
            )
            svc = ReportingService(session)
            verified_update = next(row for row in rows if row.id == UUID(update_id))
            with count_queries() as single:
                await svc.describe_updates([verified_update], actor=sup_actor)
            with count_queries() as multi:
                await svc.describe_updates(rows, actor=sup_actor)
            assert multi["count"] == single["count"]


async def test_daily_report_allowed_actions_parity_and_query_bound(monkeypatch) -> None:
    await skip_if_database_unavailable()
    prevent_email_enqueue(monkeypatch)
    async with create_test_client() as client:
        team = await setup_project_team(client)
        eng_headers = {"Authorization": f"Bearer {team['engineer_token']}"}
        mgr_headers = {"Authorization": f"Bearer {team['manager_token']}"}
        op_headers = {"Authorization": f"Bearer {team['op_token']}"}
        sup_headers = {"Authorization": f"Bearer {team['supervisor_token']}"}

        created = await client.post(
            "/api/v1/reports",
            json=report_payload_without_materials(team["project_id"], team["supervisor_update_id"]),
            headers=eng_headers,
        )
        assert created.status_code == 201, created.text
        report = created.json()
        assert report["allowed_actions"] == ["edit", "submit"]

        submitted = await client.post(
            f"/api/v1/reports/{report['id']}/submit", headers=eng_headers
        )
        assert submitted.status_code == 200
        assert submitted.json()["allowed_actions"] == []

        mgr_view = await client.get(f"/api/v1/reports/{report['id']}", headers=mgr_headers)
        assert mgr_view.json()["allowed_actions"] == ["approve", "reject"]
        assert "override" not in mgr_view.json()["allowed_actions"]

        op_view = await client.get(f"/api/v1/reports/{report['id']}", headers=op_headers)
        assert op_view.json()["allowed_actions"] == ["approve", "reject"]

        sup_denied = await client.get(f"/api/v1/reports/{report['id']}", headers=sup_headers)
        assert sup_denied.status_code in (403, 404)

        approved = await client.post(
            f"/api/v1/reports/{report['id']}/approve",
            json={"comments": "Looks good", "target_covered": True},
            headers=mgr_headers,
        )
        assert approved.status_code == 200
        assert approved.json()["allowed_actions"] == ["export_pdf"]

        stale = await client.post(
            f"/api/v1/reports/{report['id']}/approve",
            json={"comments": "Retry", "target_covered": True},
            headers=op_headers,
        )
        assert stale.status_code == 409

        eng_approved = await client.get(f"/api/v1/reports/{report['id']}", headers=eng_headers)
        assert eng_approved.json()["allowed_actions"] == ["export_pdf"]

        # Two more draft reports to verify bounded query count in describe_reports.
        report_ids = [UUID(report["id"])]
        for day_offset in (1, 2):
            p = report_payload_without_materials(team["project_id"])
            p["report_date"] = str(business_today() + timedelta(days=day_offset))
            res = await client.post("/api/v1/reports", json=p, headers=eng_headers)
            assert res.status_code == 201
            report_ids.append(UUID(res.json()["id"]))

        mgr_actor = await _user_by_token(client, team["manager_token"])
        async with AsyncSessionLocal() as session:
            svc = ReportService(session)
            loaded = [await svc.get_report(rid, mgr_actor) for rid in report_ids]
            with count_queries() as single:
                await svc.describe_reports(loaded[:1], mgr_actor)
            with count_queries() as multi:
                await svc.describe_reports(loaded, mgr_actor)
            assert multi["count"] == single["count"]


async def test_document_and_version_allowed_actions_parity_and_query_bound() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        op_headers = {"Authorization": f"Bearer {team['op_token']}"}
        mgr_headers = {"Authorization": f"Bearer {team['manager_token']}"}
        md_email, md_password = await create_user("managing_director")
        md_token = await login_for_token(client, md_email, md_password)
        md_headers = {"Authorization": f"Bearer {md_token}"}

        # 1) Unclassified project document uploaded by MD -> Operations Director
        # can review_classification, MD cannot, and GPM cannot read/review.
        unclassified = await client.post(
            "/api/v1/documents",
            data={
                "title": "Site Spec",
                "document_type": "specification",
                "project_id": team["project_id"],
                "classification": "unclassified",
            },
            files={"file": ("spec.pdf", pdf_bytes("spec"), "application/pdf")},
            headers=md_headers,
        )
        assert unclassified.status_code == 201, unclassified.text
        doc_u = unclassified.json()
        assert doc_u["allowed_actions"] == ["upload_version"]
        assert doc_u["versions"][0]["allowed_actions"] == []

        op_doc_u = await client.get(f"/api/v1/documents/{doc_u['id']}", headers=op_headers)
        assert op_doc_u.status_code == 200
        assert set(op_doc_u.json()["allowed_actions"]) == {
            "upload_version",
            "review_classification",
        }
        assert op_doc_u.json()["versions"][0]["allowed_actions"] == ["approve"]

        # GPM has documents:view + financial:view but lacks documents:manage:
        # reads 200 with empty allowed_actions and gets 403 on mutations.
        # MEP PM lacks financial:view and gets concealed 404 on unclassified doc.
        mgr_doc_u = await client.get(f"/api/v1/documents/{doc_u['id']}", headers=mgr_headers)
        assert mgr_doc_u.status_code == 200
        assert mgr_doc_u.json()["allowed_actions"] == []
        assert mgr_doc_u.json()["versions"][0]["allowed_actions"] == []
        mgr_classify = await client.patch(
            f"/api/v1/documents/{doc_u['id']}/classification",
            json={
                "classification": "operational",
                "reason": "PM attempt",
                "expected_classification": "unclassified",
                "expected_updated_at": doc_u["updated_at"],
            },
            headers=mgr_headers,
        )
        assert mgr_classify.status_code == 403
        mep_headers = {"Authorization": f"Bearer {team['progress_reviewer_token']}"}
        mep_doc_u = await client.get(f"/api/v1/documents/{doc_u['id']}", headers=mep_headers)
        assert mep_doc_u.status_code == 404

        # Classify document as operational -> MEP PM can now read (allowed_actions=[]),
        # Operations Director can approve version (not self-uploader).
        classified = await client.patch(
            f"/api/v1/documents/{doc_u['id']}/classification",
            json={
                "classification": "operational",
                "reason": "Site operational drawing specification",
                "expected_classification": "unclassified",
                "expected_updated_at": doc_u["updated_at"],
            },
            headers=op_headers,
        )
        assert classified.status_code == 200, classified.text
        assert classified.json()["allowed_actions"] == ["upload_version"]
        assert classified.json()["versions"][0]["allowed_actions"] == ["approve"]

        mep_after_cls = await client.get(f"/api/v1/documents/{doc_u['id']}", headers=mep_headers)
        assert mep_after_cls.status_code == 200
        assert mep_after_cls.json()["allowed_actions"] == []
        assert mep_after_cls.json()["versions"][0]["allowed_actions"] == []

        version_id = doc_u["versions"][0]["id"]
        approved = await client.post(
            f"/api/v1/documents/{doc_u['id']}/versions/{version_id}/approve",
            json={"comments": "Verified"},
            headers=op_headers,
        )
        assert approved.status_code == 200
        assert approved.json()["versions"][0]["allowed_actions"] == []

        # Create 2 more docs and verify describe_documents query count is bounded.
        doc_ids = [UUID(doc_u["id"])]
        for idx in range(2):
            res = await client.post(
                "/api/v1/documents",
                data={
                    "title": f"Extra Spec {idx}",
                    "document_type": "specification",
                    "project_id": team["project_id"],
                    "classification": "operational",
                },
                files={"file": (f"extra-{idx}.pdf", pdf_bytes(f"extra-{idx}"), "application/pdf")},
                headers=md_headers,
            )
            assert res.status_code == 201
            doc_ids.append(UUID(res.json()["id"]))

        op_actor = await _user_by_token(client, team["op_token"])
        async with AsyncSessionLocal() as session:
            svc = DocumentService(session)
            loaded = [await svc.get(did, op_actor) for did in doc_ids]
            with count_queries() as single:
                await svc.describe_documents(loaded[:1], op_actor)
            with count_queries() as multi:
                await svc.describe_documents(loaded, op_actor)
            assert multi["count"] == single["count"]


async def test_supplier_allowed_actions_parity() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        op_headers = {"Authorization": f"Bearer {team['op_token']}"}
        sup_actor = await _user_by_token(client, team["supervisor_token"])

        created = await client.post(
            "/api/v1/suppliers",
            json={
                "name": f"Projection Supplier {uuid4().hex[:6]}",
                "category": "Electrical",
                "rating": "A",
                "payment_terms": "30 days",
                "contact_person": "Tariq",
                "phone": "+97455551234",
                "email": "supplier@example.com",
                "address": "Doha Industrial",
                "tax_registration_number": f"TRN-{uuid4().hex[:6]}",
                "compliance_status": "compliant",
            },
            headers=op_headers,
        )
        assert created.status_code == 201, created.text
        supplier = created.json()
        assert supplier["allowed_actions"] == ["edit", "upload_tds", "deactivate"]

        denied = await client.delete(
            f"/api/v1/suppliers/{supplier['id']}",
            params={"expected_revision": supplier["revision"]},
            headers={"Authorization": f"Bearer {team['supervisor_token']}"},
        )
        assert denied.status_code == 403
        assert denied.json()["error_code"] == "PERMISSION_DENIED"
        async with AsyncSessionLocal() as session:
            svc = SupplierService(session)
            row = await svc.get_supplier(UUID(supplier["id"]))
            assert row.is_active and row.revision == supplier["revision"]
            assert svc.describe_suppliers([row], sup_actor)[0].allowed_actions == []

        deactivated = await client.delete(
            f"/api/v1/suppliers/{supplier['id']}",
            params={"expected_revision": supplier["revision"]},
            headers=op_headers,
        )
        assert deactivated.status_code == 200
        assert deactivated.json()["revision"] == supplier["revision"] + 1
        assert deactivated.json()["allowed_actions"] == ["edit", "upload_tds"]
