"""Exercise role admission and selected record outcomes across the reviewed route groups.

Expectations are derived independently from tests/business_role_matrix.json,
docs/BUSINESS-ROLE-DECISIONS.md, docs/ROLES_AND_PERMISSIONS.md, and
docs/HR_WORKFORCE.md without reading backend permission maps as expected values.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from app.config import Settings
from app.database import AsyncSessionLocal, engine
from app.models.document import Document, DocumentVersion
from app.models.finance import Invoice
from app.models.hr import HrDepartment, HrEmployee, HrLeaveType, HrPosition
from app.models.inventory import (
    InventoryAsset,
    InventoryItem,
    InventoryLocationStock,
    InventoryRegistration,
    MaterialRequest,
    MaterialRequestLine,
    StorageLocation,
)
from app.models.notification import Notification
from app.models.photo import Photo
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.quotation import Quotation
from app.models.supplier import Supplier
from app.models.support_cases import SupportCase, SupportOperatorGrant
from app.models.support_oversight import ALL_KNOWN_SUPPORT_CAPABILITIES
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.tasks.celery_app import celery_app
from app.tasks.maintenance import archive_and_purge_logs
from app.tasks.report import generate_report_pdf
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from scripts import garrisonctl
from tests.test_daily_reports import (
    create_user as seed_role_user,
)
from tests.test_daily_reports import (
    login_for_token,
    skip_if_database_unavailable,
)
from tests.test_support_identity import API as SUPPORT_API
from tests.test_support_identity import (
    SUPPORT_HOST,
    SUPPORT_ORIGIN,
    options,
    seed_operator,
    sign,
)

pytestmark = pytest.mark.asyncio

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("rbac_operation_cases.json")
ROLE_MATRIX = json.loads(Path(__file__).with_name("business_role_matrix.json").read_text())

TEN_ROLES = (
    "managing_director",
    "operations_director",
    "group_project_manager",
    "mep_project_manager",
    "quantity_surveyor",
    "senior_site_supervisor",
    "site_supervisor",
    "hr_manager",
    "hr_executive_reader",
    "administrative_executive",
)

# Roles independently expected to be denied operational HR workflows (D01, HR_WORKFORCE.md).
NO_HR_WORKFLOW_ROLES = ("site_supervisor", "hr_executive_reader", "administrative_executive")

# Roles holding role-gated permissions that remain disabled for all current roles (HR-01).
HR_ROLE_GATED_PREFIXES = (
    "/api/v1/hr/payroll/",
    "/api/v1/hr/cases",
    "/api/v1/hr/compensation",
    "/api/v1/hr/benefits",
    "/api/v1/hr/reimbursements",
    "/api/v1/hr/advances",
)
# Explicit exception in HR routes that use CanReadPayrollSensitive outside gated prefixes:
HR_ROLE_GATED_EXTRA = {
    "GET /api/v1/hr/me/reimbursements",
    "POST /api/v1/hr/me/reimbursements",
}

MISSING_UUID = "00000000-0000-4000-8000-000000000001"


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


def _create_app_client() -> httpx.AsyncClient:
    from app.main import create_app

    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="http://testserver"
    )


async def _create_user_model(role: str) -> tuple[User, str]:
    email, password = await seed_role_user(role)
    async with AsyncSessionLocal() as session:
        user = await UserRepository(session).get_by_email(email)
    assert user is not None
    return user, password


async def _login_headers(role: str) -> tuple[User, dict[str, str]]:
    user, password = await _create_user_model(role)
    async with _create_app_client() as client:
        access_token = await login_for_token(client, user.email, password)
    return user, {"Authorization": f"Bearer {access_token}"}


def _fill_path(path: str, params: dict[str, str]) -> str:
    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        return params.get(key, MISSING_UUID)

    return re.sub(r"\{([^}]+)\}", _replace, path)


async def test_public_and_auth_endpoints_parity() -> None:
    """Verify all root public/docs/health routes and all /api/v1/auth/* identity flows."""
    await skip_if_database_unavailable()
    async with _create_app_client() as client:
        for method, path in (
            ("GET", "/"),
            ("GET", "/docs"),
            ("HEAD", "/docs"),
            ("GET", "/docs/oauth2-redirect"),
            ("HEAD", "/docs/oauth2-redirect"),
            ("GET", "/redoc"),
            ("HEAD", "/redoc"),
            ("GET", "/openapi.json"),
            ("HEAD", "/openapi.json"),
            ("GET", "/health"),
            ("GET", "/health/readiness"),
            ("GET", "/api/v1/"),
        ):
            target = path if path != "/" else "/api/v1/"
            resp = await client.request(method, target)
            assert resp.status_code == 200, f"{method} {target}: {resp.status_code}"

        # Public auth endpoints + authenticated /me, /change-password, /logout
        user, _password = await _create_user_model("site_supervisor")
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": user.email, "password": "Start123!"},
        )
        assert login_resp.status_code == 200, login_resp.text
        challenge = login_resp.json()
        verify_resp = await client.post(
            "/api/v1/auth/verify-otp",
            json={"challenge_id": challenge["challenge_id"], "otp": challenge["dev_otp"]},
        )
        assert verify_resp.status_code == 200, verify_resp.text
        tokens = verify_resp.json()
        auth_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        me_resp = await client.get("/api/v1/auth/me", headers=auth_headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["role"] == "site_supervisor"

        assert (await client.get("/api/v1/auth/business-clock")).status_code == 401
        clock_resp = await client.get("/api/v1/auth/business-clock", headers=auth_headers)
        assert clock_resp.status_code == 200
        assert clock_resp.json()["business_date"]

        anon_change = await client.post(
            "/api/v1/auth/change-password",
            json={"current_password": "Start123!", "new_password": "NewPassword!987"},
        )
        assert anon_change.status_code == 401

        refresh_resp = await client.post("/api/v1/auth/refresh")
        assert refresh_resp.status_code == 200, refresh_resp.text

        change_resp = await client.post(
            "/api/v1/auth/change-password",
            json={"current_password": "Start123!", "new_password": "Start123!"},
            headers=auth_headers,
        )
        # Expect authenticated business validation (422 same password) or 200, never 401/403
        assert change_resp.status_code in (200, 422), change_resp.text

        reset_req = await client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": user.email},
        )
        assert reset_req.status_code == 200, reset_req.text

        bad_confirm = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={
                "challenge_id": MISSING_UUID,
                "otp": "000000",
                "new_password": "AnotherPassword!987",
            },
        )
        assert bad_confirm.status_code in (400, 401, 422), bad_confirm.text

        logout_resp = await client.post("/api/v1/auth/logout", headers=auth_headers)
        assert logout_resp.status_code in (200, 204), logout_resp.text


async def test_business_core_endpoints_role_and_scope_parity(monkeypatch) -> None:
    """Exercise all core business HTTP groups with independent role, scope, and state checks."""
    await skip_if_database_unavailable()
    monkeypatch.setattr("app.tasks.outbox.celery_app.send_task", lambda *_a, **_k: None)

    actors: dict[str, tuple[User, dict[str, str]]] = {}
    for role in TEN_ROLES:
        user, headers = await _login_headers(role)
        actors[role] = (user, headers)

    director = actors["operations_director"][0]
    md = actors["managing_director"][0]
    gpm = actors["group_project_manager"][0]
    qs = actors["quantity_surveyor"][0]
    sup = actors["site_supervisor"][0]
    disposable_target, _ = await _create_user_model("site_supervisor")

    async with AsyncSessionLocal() as session:
        own_project = Project(
            name=f"Core Parity Own {uuid4().hex[:6]}",
            code=f"CPO-{uuid4().hex[:6]}",
            location="Doha",
            description="Parity project",
            scope_of_work="MEP + Civil",
            status="active",
            budget_amount=Decimal("250000.00"),
            start_date=date.today(),
            target_end_date=date.today() + timedelta(days=30),
            client_name="Parity Client",
            contract_number=f"CP-{uuid4().hex[:6]}",
            progress_percentage=Decimal("0.00"),
            created_by=director.id,
        )
        other_project = Project(
            name=f"Core Parity Other {uuid4().hex[:6]}",
            code=f"CPF-{uuid4().hex[:6]}",
            location="Lusail",
            description="Foreign project",
            scope_of_work="Other",
            status="active",
            budget_amount=Decimal("100000.00"),
            start_date=date.today(),
            target_end_date=date.today() + timedelta(days=30),
            client_name="Foreign Client",
            contract_number=f"CF-{uuid4().hex[:6]}",
            progress_percentage=Decimal("0.00"),
            created_by=director.id,
        )
        session.add_all([own_project, other_project])
        await session.flush()

        for role_key in (
            "group_project_manager",
            "mep_project_manager",
            "quantity_surveyor",
            "senior_site_supervisor",
            "site_supervisor",
            "administrative_executive",
        ):
            session.add(
                ProjectMember(
                    project_id=own_project.id,
                    user_id=actors[role_key][0].id,
                    role_in_project=role_key,
                )
            )
        session.add(
            ProjectMember(
                project_id=other_project.id,
                user_id=md.id,
                role_in_project="managing_director",
            )
        )

        location = StorageLocation(
            project_id=own_project.id,
            name="Parity Warehouse",
            code=f"LOC-{uuid4().hex[:6]}",
            location_type="project_site",
        )
        item = InventoryItem(
            name="Parity Cable",
            item_code=f"ITM-{uuid4().hex[:6]}",
            category="material",
            item_type="consumable",
            unit="m",
        )
        supplier = Supplier(
            name=f"Parity Supplier {uuid4().hex[:6]}",
            category="Electrical",
            rating="A",
            payment_terms="30 days",
            contact_person="Ali",
            phone="+97455550001",
            email="ali@example.com",
            address="Doha",
            tax_registration_number=f"TRN-{uuid4().hex[:6]}",
            compliance_status="compliant",
        )
        session.add_all([location, item, supplier])
        await session.flush()

        session.add(
            InventoryLocationStock(
                item_id=item.id,
                location_id=location.id,
                on_hand_qty=Decimal("50.000"),
                reserved_qty=Decimal("0.000"),
            )
        )
        asset = InventoryAsset(
            item_id=item.id,
            asset_tag=f"AST-{uuid4().hex[:6]}",
            current_location_id=location.id,
            condition="new",
        )
        reg = InventoryRegistration(
            project_id=own_project.id,
            location_id=location.id,
            created_by=sup.id,
            submission_revision=1,
            status="draft",
            requirements={
                "project_id": str(own_project.id),
                "location_id": str(location.id),
                "name": "Reg Item",
                "description": "Pump",
                "category": "material",
                "unit": "m",
                "quantity": "1",
                "condition": "new",
                "received_date": date.today().isoformat(),
            },
        )
        mat_req = MaterialRequest(
            request_number=f"MR-{uuid4().hex[:6]}",
            project_id=own_project.id,
            requester_id=qs.id,
            status="pending_engineer",
            submission_revision=1,
            revision=1,
        )
        mat_draft = MaterialRequest(
            request_number=f"MRD-{uuid4().hex[:6]}",
            project_id=own_project.id,
            requester_id=qs.id,
            status="draft",
            submission_revision=1,
            revision=1,
        )
        quotation = Quotation(
            quotation_number=f"QT-{uuid4().hex[:6]}",
            client_name="Quotation Vendor",
            description="Parity quotation scope item",
            quotation_date=date.today(),
            amount=Decimal("1000.00"),
            currency="USD",
            status="pending",
            created_by_id=gpm.id,
            updated_by_id=gpm.id,
            record_revision=1,
            create_request_digest="a" * 64,
        )
        invoice = Invoice(
            invoice_number=f"INV-{uuid4().hex[:6]}",
            project_id=own_project.id,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=15),
            amount=Decimal("500.00"),
            tax_amount=Decimal("0.00"),
            total_amount=Decimal("500.00"),
            status="submitted",
            payment_status="unpaid",
            created_by=director.id,
        )
        other_invoice = Invoice(
            invoice_number=f"INVF-{uuid4().hex[:6]}",
            project_id=other_project.id,
            invoice_date=date.today(),
            due_date=date.today() + timedelta(days=15),
            amount=Decimal("500.00"),
            tax_amount=Decimal("0.00"),
            total_amount=Decimal("500.00"),
            status="submitted",
            payment_status="unpaid",
            created_by=director.id,
        )
        doc = Document(
            title="Parity Spec",
            document_type="specification",
            classification="operational",
            project_id=own_project.id,
            status="pending_approval",
            metadata_json={},
            uploaded_by=md.id,
        )
        photo = Photo(
            filename=f"site-{uuid4().hex[:6]}.jpg",
            entity_type="project",
            entity_id=own_project.id,
            kind="photo",
            classification="operational",
            storage_path=f"photos/{uuid4().hex}.jpg",
            original_name="site.jpg",
            mime_type="image/jpeg",
            size_bytes=128,
            uploaded_by=sup.id,
            processing_status="ready",
        )
        notification = Notification(
            user_id=sup.id,
            title="Parity Notice",
            body="Notice body",
            notification_type="system",
        )
        session.add_all(
            [
                asset,
                reg,
                mat_req,
                mat_draft,
                quotation,
                invoice,
                other_invoice,
                doc,
                photo,
                notification,
            ]
        )
        await session.flush()
        doc_ver = DocumentVersion(
            document_id=doc.id,
            version=1,
            status="pending_approval",
            classification="operational",
            storage_path=f"docs/{uuid4().hex}.pdf",
            original_name="spec.pdf",
            mime_type="application/pdf",
            size_bytes=128,
            uploaded_by=md.id,
        )
        mat_line = MaterialRequestLine(
            request_id=mat_req.id,
            item_id=item.id,
            quantity=Decimal("5.000"),
        )
        session.add_all([doc_ver, mat_line])
        await session.commit()

        ids = {
            "project_id": str(own_project.id),
            "other_project_id": str(other_project.id),
            "user_id": str(disposable_target.id),
            "location_id": str(location.id),
            "item_id": str(item.id),
            "asset_id": str(asset.id),
            "registration_id": str(reg.id),
            "request_id": str(mat_req.id),
            "draft_id": str(mat_draft.id),
            "supplier_id": str(supplier.id),
            "quotation_id": str(quotation.id),
            "invoice_id": str(invoice.id),
            "other_invoice_id": str(other_invoice.id),
            "document_id": str(doc.id),
            "version_id": str(doc_ver.id),
            "photo_id": str(photo.id),
            "notification_id": str(notification.id),
            "task_id": MISSING_UUID,
            "approval_id": MISSING_UUID,
            "batch_id": MISSING_UUID,
            "report_id": MISSING_UUID,
            "update_id": MISSING_UUID,
            "template_type": "users",
        }

    # Tuple schema:
    # (method_path, allowed_role, forbidden_role, expected_forbidden_statuses, payload_or_None)
    core_specs: list[tuple[str, str, str, tuple[int, ...], dict[str, Any] | None]] = [
        ("GET /api/v1/analytics/summary", "managing_director", "anonymous", (401,), None),
        ("GET /api/v1/export/project-progress", "operations_director", "anonymous", (401,), None),
        ("GET /api/v1/export/material-usage", "operations_director", "anonymous", (401,), None),
        ("GET /api/v1/export/management-summary", "managing_director", "anonymous", (401,), None),
        ("GET /api/v1/audit-logs", "managing_director", "group_project_manager", (403,), None),
        ("GET /api/v1/log-events", "operations_director", "hr_manager", (403,), None),
        ("GET /api/v1/dashboard/summary", "site_supervisor", "anonymous", (401,), None),
        ("GET /api/v1/dashboard/birthdays", "site_supervisor", "anonymous", (401,), None),
        ("GET /api/v1/dashboard/anniversaries", "hr_executive_reader", "anonymous", (401,), None),
        (
            "POST /api/v1/feedback",
            "site_supervisor",
            "anonymous",
            (401,),
            {
                "submission_id": str(uuid4()),
                "category": "bug",
                "title": "Parity Check",
                "description": "Valid feedback payload check.",
                "request_ids": [],
            },
        ),
        ("GET /api/v1/notifications", "site_supervisor", "anonymous", (401,), None),
        ("GET /api/v1/notifications/unread-count", "site_supervisor", "anonymous", (401,), None),
        (
            "PATCH /api/v1/notifications/{notification_id}/read",
            "site_supervisor",
            "managing_director",
            (404,),
            None,
        ),
        (
            "PATCH /api/v1/notifications/{notification_id}/mute",
            "site_supervisor",
            "managing_director",
            (404,),
            None,
        ),
        (
            "PATCH /api/v1/notifications/{notification_id}/unmute",
            "site_supervisor",
            "managing_director",
            (404,),
            None,
        ),
        ("POST /api/v1/notifications/mark-all-read", "site_supervisor", "anonymous", (401,), None),
        ("GET /api/v1/users", "managing_director", "anonymous", (401,), None),
        ("GET /api/v1/users/roles", "operations_director", "anonymous", (401,), None),
        ("GET /api/v1/users/{user_id}", "operations_director", "anonymous", (401,), None),
        ("POST /api/v1/users", "operations_director", "group_project_manager", (403,), {}),
        ("PATCH /api/v1/users/{user_id}", "managing_director", "hr_manager", (403,), {}),
        (
            "DELETE /api/v1/users/{user_id}",
            "managing_director",
            "group_project_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/users/{user_id}/reset-password",
            "operations_director",
            "hr_manager",
            (403,),
            {},
        ),
        ("GET /api/v1/projects", "group_project_manager", "hr_manager", (403,), None),
        (
            "GET /api/v1/projects/{project_id}",
            "mep_project_manager",
            "hr_executive_reader",
            (403, 404),
            None,
        ),
        ("POST /api/v1/projects", "operations_director", "quantity_surveyor", (403,), {}),
        (
            "PATCH /api/v1/projects/{project_id}",
            "group_project_manager",
            "site_supervisor",
            (403,),
            {},
        ),
        (
            "POST /api/v1/projects/{project_id}/boq-items",
            "operations_director",
            "mep_project_manager",
            (403,),
            {
                "item_code": "BOQ-1",
                "description": "Steel",
                "unit": "kg",
                "planned_quantity": "10",
                "unit_rate": "50.00",
            },
        ),
        (
            "POST /api/v1/projects/{project_id}/members",
            "operations_director",
            "group_project_manager",
            (403,),
            {"user_id": str(sup.id), "role_in_project": "site_supervisor", "expected_revision": 1},
        ),
        (
            "GET /api/v1/projects/{project_id}/members",
            "group_project_manager",
            "hr_manager",
            (403,),
            None,
        ),
        (
            "DELETE /api/v1/projects/{project_id}/members/{user_id}",
            "managing_director",
            "mep_project_manager",
            (403,),
            None,
        ),
        (
            "GET /api/v1/projects/{project_id}/hr-assignment-requests",
            "group_project_manager",
            "quantity_surveyor",
            (403,),
            None,
        ),
        (
            "POST /api/v1/projects/{project_id}/hr-assignment-requests/{request_id}/decision",
            "group_project_manager",
            "quantity_surveyor",
            (403,),
            {},
        ),
        (
            "GET /api/v1/projects/{project_id}/timeline",
            "site_supervisor",
            "administrative_executive",
            (403,),
            None,
        ),
        (
            "POST /api/v1/projects/{project_id}/tasks",
            "mep_project_manager",
            "site_supervisor",
            (403,),
            {},
        ),
        (
            "PATCH /api/v1/projects/{project_id}/tasks/{task_id}",
            "mep_project_manager",
            "quantity_surveyor",
            (403,),
            {},
        ),
        ("GET /api/v1/quotations", "managing_director", "quantity_surveyor", (403,), None),
        (
            "GET /api/v1/quotations/{quotation_id}",
            "group_project_manager",
            "site_supervisor",
            (403,),
            None,
        ),
        ("POST /api/v1/quotations", "mep_project_manager", "operations_director", (403,), {}),
        (
            "PATCH /api/v1/quotations/{quotation_id}",
            "group_project_manager",
            "managing_director",
            (403,),
            {},
        ),
        (
            "POST /api/v1/quotations/{quotation_id}/attachment",
            "mep_project_manager",
            "operations_director",
            (403,),
            None,
        ),
        (
            "GET /api/v1/quotations/{quotation_id}/download",
            "operations_director",
            "administrative_executive",
            (403,),
            None,
        ),
        (
            "GET /api/v1/quotations/{quotation_id}/download/content",
            "operations_director",
            "hr_manager",
            (403,),
            None,
        ),
        (
            "GET /api/v1/quotations/{quotation_id}/preview",
            "mep_project_manager",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "GET /api/v1/quotations/{quotation_id}/preview/content",
            "group_project_manager",
            "hr_executive_reader",
            (403,),
            None,
        ),
        ("GET /api/v1/suppliers", "quantity_surveyor", "site_supervisor", (403,), None),
        (
            "POST /api/v1/suppliers",
            "administrative_executive",
            "senior_site_supervisor",
            (403,),
            {},
        ),
        (
            "PATCH /api/v1/suppliers/{supplier_id}",
            "group_project_manager",
            "hr_manager",
            (403,),
            {},
        ),
        (
            "DELETE /api/v1/suppliers/{supplier_id}",
            "operations_director",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "POST /api/v1/suppliers/{supplier_id}/tds-document",
            "mep_project_manager",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "GET /api/v1/suppliers/{supplier_id}/tds-document",
            "operations_director",
            "hr_executive_reader",
            (403,),
            None,
        ),
        (
            "GET /api/v1/suppliers/{supplier_id}/tds-document/content",
            "operations_director",
            "hr_manager",
            (403,),
            None,
        ),
        ("GET /api/v1/finance/policy", "site_supervisor", "anonymous", (401,), None),
        (
            "GET /api/v1/finance/policy/reconciliation",
            "managing_director",
            "group_project_manager",
            (403,),
            None,
        ),
        (
            "GET /api/v1/finance/supplier-options",
            "operations_director",
            "group_project_manager",
            (403,),
            None,
        ),
        (
            "GET /api/v1/finance/invoices",
            "group_project_manager",
            "mep_project_manager",
            (403,),
            None,
        ),
        (
            "GET /api/v1/finance/invoices/{invoice_id}",
            "group_project_manager",
            "hr_executive_reader",
            (403,),
            None,
        ),
        (
            "GET /api/v1/finance/invoices/{invoice_id}/attachment",
            "operations_director",
            "quantity_surveyor",
            (403,),
            None,
        ),
        (
            "GET /api/v1/finance/invoices/{invoice_id}/attachment/content",
            "operations_director",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "GET /api/v1/finance/projects/{project_id}/budget-summary",
            "group_project_manager",
            "mep_project_manager",
            (403,),
            None,
        ),
        ("GET /api/v1/documents", "hr_executive_reader", "hr_manager", (403,), None),
        (
            "GET /api/v1/documents/project-options",
            "site_supervisor",
            "hr_manager",
            (403, 200),
            None,
        ),
        ("GET /api/v1/documents/{document_id}", "mep_project_manager", "hr_manager", (403,), None),
        (
            "GET /api/v1/documents/{document_id}/versions",
            "group_project_manager",
            "hr_manager",
            (403,),
            None,
        ),
        (
            "GET /api/v1/documents/{document_id}/download",
            "operations_director",
            "hr_manager",
            (403,),
            None,
        ),
        (
            "GET /api/v1/documents/{document_id}/download/content",
            "operations_director",
            "hr_manager",
            (403,),
            None,
        ),
        ("POST /api/v1/documents", "operations_director", "group_project_manager", (403,), None),
        (
            "POST /api/v1/documents/{document_id}/versions",
            "operations_director",
            "mep_project_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/documents/{document_id}/versions/{version_id}/approve",
            "operations_director",
            "site_supervisor",
            (403,),
            {"comments": "ok"},
        ),
        (
            "PATCH /api/v1/documents/{document_id}/classification",
            "operations_director",
            "group_project_manager",
            (403,),
            {
                "classification": "operational",
                "reason": "Verified",
                "expected_classification": "operational",
                "expected_updated_at": utc_now().isoformat(),
            },
        ),
        (
            "GET /api/v1/imports/templates/{template_type}",
            "operations_director",
            "group_project_manager",
            (403,),
            None,
        ),
        ("GET /api/v1/imports/batches", "managing_director", "hr_manager", (403,), None),
        (
            "GET /api/v1/imports/batches/{batch_id}",
            "operations_director",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "POST /api/v1/imports/{template_type}/preview",
            "managing_director",
            "group_project_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/imports/{template_type}/run",
            "operations_director",
            "mep_project_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/imports/{template_type}/run-async",
            "managing_director",
            "hr_manager",
            (403,),
            None,
        ),
        ("GET /api/v1/photos", "group_project_manager", "hr_manager", (403, 404), None),
        ("GET /api/v1/photos/{photo_id}", "group_project_manager", "hr_manager", (403, 404), None),
        (
            "GET /api/v1/photos/{photo_id}/download",
            "administrative_executive",
            "hr_manager",
            (403, 404),
            None,
        ),
        (
            "GET /api/v1/photos/{photo_id}/download/content",
            "operations_director",
            "hr_manager",
            (403, 404),
            None,
        ),
        (
            "GET /api/v1/photos/{photo_id}/thumbnail",
            "group_project_manager",
            "hr_manager",
            (403, 404),
            None,
        ),
        (
            "GET /api/v1/photos/{photo_id}/thumbnail/content",
            "operations_director",
            "hr_manager",
            (403, 404),
            None,
        ),
        ("POST /api/v1/photos/upload", "site_supervisor", "hr_manager", (403,), None),
        (
            "DELETE /api/v1/photos/{photo_id}",
            "site_supervisor",
            "administrative_executive",
            (403,),
            None,
        ),
        (
            "PATCH /api/v1/photos/{photo_id}/classification",
            "operations_director",
            "mep_project_manager",
            (403,),
            {
                "classification": "operational",
                "reason": "Reviewed",
                "expected_classification": "operational",
                "expected_updated_at": utc_now().isoformat(),
            },
        ),
        ("GET /api/v1/approvals", "operations_director", "anonymous", (401,), None),
        ("POST /api/v1/approvals", "managing_director", "site_supervisor", (403, 404, 422), {}),
        (
            "GET /api/v1/approvals/{approval_id}",
            "operations_director",
            "site_supervisor",
            (403, 404),
            None,
        ),
        (
            "POST /api/v1/approvals/{approval_id}/approve",
            "operations_director",
            "site_supervisor",
            (403, 404),
            {"comments": "ok"},
        ),
        (
            "POST /api/v1/approvals/{approval_id}/reject",
            "operations_director",
            "site_supervisor",
            (403, 404),
            {"comments": "no"},
        ),
        (
            "POST /api/v1/approvals/{approval_id}/return",
            "operations_director",
            "site_supervisor",
            (403, 404),
            {"comments": "fix"},
        ),
        (
            "GET /api/v1/approvals/{approval_id}/delegates",
            "managing_director",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "POST /api/v1/approvals/{approval_id}/delegate",
            "operations_director",
            "site_supervisor",
            (403, 404),
            {"delegated_to_id": str(gpm.id), "reason": "OOO"},
        ),
        (
            "POST /api/v1/reports",
            "quantity_surveyor",
            "site_supervisor",
            (403,),
            {
                "project_id": ids["project_id"],
                "report_date": date.today().isoformat(),
                "work_location": "Zone A",
                "manpower_total": 5,
                "work_completed": "Foundation works",
                "progress_percentage": "10",
                "wir_status": "open",
                "inspection_status": "pending",
                "next_day_plan": "Curing",
            },
        ),
        ("GET /api/v1/reports", "group_project_manager", "hr_executive_reader", (403,), None),
        ("GET /api/v1/reports/project-options", "site_supervisor", "hr_manager", (403,), None),
        (
            "GET /api/v1/reports/project-options/{project_id}",
            "quantity_surveyor",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "GET /api/v1/reports/{report_id}",
            "operations_director",
            "hr_executive_reader",
            (404,),
            None,
        ),
        (
            "PUT /api/v1/reports/{report_id}",
            "quantity_surveyor",
            "site_supervisor",
            (403,),
            {
                "project_id": ids["project_id"],
                "report_date": date.today().isoformat(),
                "work_location": "Zone A",
                "manpower_total": 5,
                "work_completed": "Foundation works",
                "progress_percentage": "10",
                "wir_status": "open",
                "inspection_status": "pending",
                "next_day_plan": "Curing",
                "expected_revision": 1,
            },
        ),
        (
            "POST /api/v1/reports/{report_id}/submit",
            "quantity_surveyor",
            "site_supervisor",
            (403,),
            None,
        ),
        (
            "POST /api/v1/reports/{report_id}/approve",
            "group_project_manager",
            "site_supervisor",
            (403, 404),
            {"comments": "ok", "target_covered": True},
        ),
        (
            "POST /api/v1/reports/{report_id}/reject",
            "group_project_manager",
            "site_supervisor",
            (403, 404),
            {"comments": "no"},
        ),
        (
            "GET /api/v1/reports/{report_id}/pdf",
            "operations_director",
            "hr_executive_reader",
            (404,),
            None,
        ),
        (
            "GET /api/v1/reports/{report_id}/supervisor-updates",
            "operations_director",
            "hr_executive_reader",
            (404,),
            None,
        ),
        ("GET /api/v1/supervisor-updates", "site_supervisor", "hr_manager", (403,), None),
        (
            "POST /api/v1/supervisor-updates",
            "site_supervisor",
            "group_project_manager",
            (403,),
            {
                "project_id": ids["project_id"],
                "update_date": date.today().isoformat(),
                "work_location": "Zone A",
                "attendance_count": 4,
                "progress_notes": "Installed conduit",
                "required_notes": "None",
            },
        ),
        (
            "PUT /api/v1/supervisor-updates/{update_id}",
            "site_supervisor",
            "mep_project_manager",
            (403,),
            {
                "project_id": ids["project_id"],
                "update_date": date.today().isoformat(),
                "work_location": "Zone A",
                "attendance_count": 4,
                "progress_notes": "Installed conduit",
                "required_notes": "None",
                "expected_revision": 1,
            },
        ),
        (
            "POST /api/v1/supervisor-updates/{update_id}/submit",
            "site_supervisor",
            "hr_manager",
            (403,),
            {"expected_revision": 1},
        ),
        (
            "POST /api/v1/supervisor-updates/{update_id}/review",
            "mep_project_manager",
            "site_supervisor",
            (403,),
            {"expected_submission_revision": 1, "stage": "engineer", "decision": "approved"},
        ),
        (
            "POST /api/v1/supervisor-updates/{update_id}/correction",
            "site_supervisor",
            "hr_manager",
            (403, 404),
            {
                "project_id": ids["project_id"],
                "update_date": date.today().isoformat(),
                "work_location": "Zone A",
                "attendance_count": 4,
                "progress_notes": "Corrected conduit",
                "required_notes": "None",
                "expected_revision": 1,
                "reason": "Typo fix",
            },
        ),
        (
            "GET /api/v1/supervisor-updates/{update_id}/submissions",
            "site_supervisor",
            "hr_executive_reader",
            (403, 404),
            None,
        ),
        ("GET /api/v1/inventory/assets", "site_supervisor", "hr_manager", (403,), None),
        (
            "POST /api/v1/inventory/assets",
            "operations_director",
            "group_project_manager",
            (403,),
            {},
        ),
        ("GET /api/v1/inventory/items", "quantity_surveyor", "hr_executive_reader", (403,), None),
        ("GET /api/v1/inventory/items/{item_id}", "site_supervisor", "hr_manager", (403,), None),
        (
            "GET /api/v1/inventory/items/{item_id}/stock",
            "administrative_executive",
            "hr_manager",
            (403,),
            None,
        ),
        ("POST /api/v1/inventory/items", "managing_director", "group_project_manager", (403,), {}),
        ("GET /api/v1/inventory/locations", "site_supervisor", "hr_manager", (403,), None),
        ("POST /api/v1/inventory/locations", "operations_director", "site_supervisor", (403,), {}),
        (
            "GET /api/v1/inventory/low-stock",
            "administrative_executive",
            "hr_executive_reader",
            (403,),
            None,
        ),
        ("GET /api/v1/inventory/movements", "group_project_manager", "hr_manager", (403,), None),
        (
            "POST /api/v1/inventory/movements",
            "administrative_executive",
            "quantity_surveyor",
            (403,),
            {},
        ),
        ("GET /api/v1/inventory/registrations", "site_supervisor", "hr_manager", (403,), None),
        ("POST /api/v1/inventory/registrations", "site_supervisor", "hr_manager", (403,), {}),
        (
            "GET /api/v1/inventory/registrations/{registration_id}/history",
            "site_supervisor",
            "hr_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/inventory/registrations/{registration_id}/submit",
            "site_supervisor",
            "hr_manager",
            (403,),
            {"expected_submission_revision": 1},
        ),
        (
            "POST /api/v1/inventory/registrations/{registration_id}/decision",
            "mep_project_manager",
            "hr_manager",
            (403,),
            {"expected_submission_revision": 1, "decision": "approved"},
        ),
        (
            "GET /api/v1/inventory/registrations/{registration_id}/correction-assets",
            "site_supervisor",
            "hr_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/inventory/registrations/{registration_id}/correction",
            "site_supervisor",
            "hr_manager",
            (403,),
            {},
        ),
        ("GET /api/v1/inventory/request-projects", "quantity_surveyor", "hr_manager", (403,), None),
        ("GET /api/v1/inventory/requests", "quantity_surveyor", "hr_manager", (403,), None),
        ("POST /api/v1/inventory/requests", "quantity_surveyor", "hr_manager", (403,), {}),
        ("POST /api/v1/inventory/requests/drafts", "quantity_surveyor", "hr_manager", (403,), {}),
        (
            "PUT /api/v1/inventory/requests/drafts/{draft_id}",
            "quantity_surveyor",
            "hr_manager",
            (403,),
            {},
        ),
        (
            "POST /api/v1/inventory/requests/drafts/{draft_id}/submit-correction",
            "quantity_surveyor",
            "hr_manager",
            (403,),
            {},
        ),
        (
            "GET /api/v1/inventory/requests/{request_id}/submissions",
            "quantity_surveyor",
            "hr_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/inventory/requests/{request_id}/resubmit",
            "quantity_surveyor",
            "hr_manager",
            (403,),
            {},
        ),
        (
            "POST /api/v1/inventory/requests/{request_id}/replacement",
            "operations_director",
            "site_supervisor",
            (403,),
            {},
        ),
        (
            "POST /api/v1/inventory/requests/{request_id}/cancel",
            "operations_director",
            "group_project_manager",
            (403,),
            None,
        ),
        (
            "POST /api/v1/inventory/requests/{request_id}/reserve",
            "administrative_executive",
            "site_supervisor",
            (403,),
            {"expected_revision": 1, "lines": [{"item_id": ids["item_id"], "quantity": "1"}]},
        ),
        (
            "POST /api/v1/inventory/requests/{request_id}/issue",
            "administrative_executive",
            "site_supervisor",
            (403,),
            {
                "expected_revision": 1,
                "location_id": ids["location_id"],
                "lines": [{"item_id": ids["item_id"], "quantity": "1"}],
            },
        ),
    ]

    core_params: dict[str, dict[str, str]] = {
        "DELETE /api/v1/projects/{project_id}/members/{user_id}": {"expected_revision": "1"},
        "GET /api/v1/photos": {"entity_type": "project", "entity_id": ids["project_id"]},
    }
    async with _create_app_client() as client:
        core_failures: list[str] = []
        for method_path, allowed_role, forbidden_role, forbidden_codes, body in core_specs:
            method, template = method_path.split(" ", 1)
            path = _fill_path(template, ids)
            params = core_params.get(method_path)
            bad_headers = None if forbidden_role == "anonymous" else actors[forbidden_role][1]
            bad_resp = await client.request(
                method, path, params=params, json=body, headers=bad_headers
            )
            if bad_resp.status_code not in forbidden_codes:
                core_failures.append(
                    f"DENY {method_path} as {forbidden_role}: "
                    f"expected {forbidden_codes}, got {bad_resp.status_code} "
                    f"({bad_resp.text[:100]})"
                )
            ok_resp = await client.request(
                method, path, params=params, json=body, headers=actors[allowed_role][1]
            )
            if ok_resp.status_code in (401, 403, 500):
                core_failures.append(
                    f"ALLOW {method_path} as {allowed_role}: "
                    f"got {ok_resp.status_code} ({ok_resp.text[:120]})"
                )
        assert core_failures == [], "\n".join(core_failures)

        # Scoped analytics/export filter guard checks (D09 + ROLES_AND_PERMISSIONS.md)
        for restricted_path in (
            f"/api/v1/analytics/summary?project_id={ids['other_project_id']}",
            "/api/v1/export/material-usage?include_materials=true",
        ):
            scoped_deny = await client.get(
                restricted_path, headers=actors["hr_executive_reader"][1]
            )
            assert scoped_deny.status_code in (403, 404), (
                f"{restricted_path} returned {scoped_deny.status_code}"
            )

        # D07 explicit policy checks: override, finance writes, and photo recovery always 403.
        for override_path, payload in (
            (
                f"/api/v1/reports/{ids['report_id']}/override",
                {"decision": "approved", "reason": "Force", "target_covered": True},
            ),
            (
                f"/api/v1/approvals/{ids['approval_id']}/override",
                {"decision": "approved", "reason": "Force"},
            ),
            (
                "/api/v1/finance/invoices",
                {
                    "invoice_number": "INV-PARITY-99",
                    "project_id": ids["project_id"],
                    "invoice_date": date.today().isoformat(),
                    "due_date": date.today().isoformat(),
                    "amount": "100.00",
                },
            ),
            (
                f"/api/v1/finance/invoices/{ids['invoice_id']}",
                {"amount": "100.00", "expected_revision": 1},
            ),
            (f"/api/v1/finance/invoices/{ids['invoice_id']}/attachment", None),
            (
                f"/api/v1/finance/invoices/{ids['invoice_id']}/payments",
                {
                    "payment_date": date.today().isoformat(),
                    "amount": "50.00",
                    "method": "bank",
                },
            ),
            (
                f"/api/v1/photos/{ids['photo_id']}/recover",
                {"reason": "Recover photo", "project_id": ids["project_id"]},
            ),
        ):
            method = (
                "PATCH"
                if override_path == f"/api/v1/finance/invoices/{ids['invoice_id']}"
                else "POST"
            )
            files = (
                {"file": ("invoice.pdf", b"%PDF-1.4\n", "application/pdf")}
                if override_path.endswith("/attachment")
                else None
            )
            r = await client.request(
                method,
                override_path,
                json=payload,
                files=files,
                headers=actors["managing_director"][1],
            )
            assert r.status_code == 403, f"Withheld {override_path} returned {r.status_code}"

        # SSE log stream allows audit viewer (directors) and denies non-audit role cleanly.
        monkeypatch.setattr(
            "app.services.business_log_stream._MAX_DURATION", timedelta(milliseconds=100)
        )
        stream_ok = await client.get(
            "/api/v1/log-events/stream", headers=actors["operations_director"][1]
        )
        assert stream_ok.status_code == 200
        denied_stream = await client.get(
            "/api/v1/log-events/stream", headers=actors["hr_manager"][1]
        )
        assert denied_stream.status_code == 403

        # Scoped GPM gets 403/404 on foreign project/invoice, while OD succeeds.
        foreign_invoice_resp = await client.get(
            f"/api/v1/finance/invoices/{ids['other_invoice_id']}",
            headers=actors["group_project_manager"][1],
        )
        assert foreign_invoice_resp.status_code in (403, 404)
        foreign_project_resp = await client.get(
            f"/api/v1/projects/{ids['other_project_id']}",
            headers=actors["group_project_manager"][1],
        )
        assert foreign_project_resp.status_code in (403, 404)


async def test_hr_operations_role_and_self_service_parity(monkeypatch) -> None:
    """Exercise the HR endpoints across roles, gated routes, and self-service."""
    await skip_if_database_unavailable()
    monkeypatch.setattr(
        "app.api.v1.hr.get_settings",
        lambda: Settings(app_env="test", hr_self_time_submission_enabled=True),
    )

    hr_mgr, hr_headers = await _login_headers("hr_manager")
    hr_exec, hr_exec_headers = await _login_headers("hr_executive_reader")
    md, md_headers = await _login_headers("managing_director")
    sup, sup_headers = await _login_headers("site_supervisor")
    qs, qs_headers = await _login_headers("quantity_surveyor")
    admin_exec, admin_headers = await _login_headers("administrative_executive")
    role_headers = {
        "hr_manager": hr_headers,
        "hr_executive_reader": hr_exec_headers,
        "managing_director": md_headers,
        "site_supervisor": sup_headers,
        "quantity_surveyor": qs_headers,
        "administrative_executive": admin_headers,
    }
    for role in TEN_ROLES:
        if role not in role_headers:
            _, role_headers[role] = await _login_headers(role)

    async with AsyncSessionLocal() as session:
        dept = HrDepartment(code=f"DEP-{uuid4().hex[:6]}", name="Field Ops")
        pos = HrPosition(code=f"POS-{uuid4().hex[:6]}", title="Site Tech")
        lt = HrLeaveType(code=f"AL-{uuid4().hex[:6]}", name="Annual Parity", is_paid=True)
        project = Project(
            name=f"HR Site {uuid4().hex[:6]}",
            code=f"HRS-{uuid4().hex[:6]}",
            location="Doha",
            description="HR parity project",
            scope_of_work="Works",
            status="active",
            start_date=date.today(),
            target_end_date=date.today() + timedelta(days=10),
            client_name="Client",
            contract_number=f"HRC-{uuid4().hex[:6]}",
            created_by=md.id,
        )
        session.add_all([dept, pos, lt, project])
        await session.flush()

        emp = HrEmployee(
            employee_code=f"EMP-{uuid4().hex[:6]}",
            first_name="Self",
            last_name="Supervisor",
            full_name="Self Supervisor",
            work_email=sup.email,
            work_phone="+97455550099",
            join_date=date.today() - timedelta(days=90),
            employment_status="active",
            department_id=dept.id,
            position_id=pos.id,
            user_id=sup.id,
        )
        session.add(emp)
        session.add(
            ProjectMember(project_id=project.id, user_id=sup.id, role_in_project="site_supervisor")
        )
        await session.commit()
        await session.refresh(emp)

        hr_ids = {
            "employee_id": str(emp.id),
            "project_id": str(project.id),
            "leave_type_id": str(lt.id),
            "department_id": str(dept.id),
            "position_id": str(pos.id),
            "output_format": "csv",
            "review_id": MISSING_UUID,
            "entry_id": MISSING_UUID,
            "request_id": MISSING_UUID,
            "timesheet_id": MISSING_UUID,
            "policy_id": MISSING_UUID,
            "req_id": MISSING_UUID,
            "run_id": MISSING_UUID,
            "document_id": MISSING_UUID,
            "application_id": MISSING_UUID,
            "candidate_id": MISSING_UUID,
            "interview_id": MISSING_UUID,
            "offer_id": MISSING_UUID,
            "case_id": MISSING_UUID,
            "requisition_id": MISSING_UUID,
            "rule_id": MISSING_UUID,
            "enrollment_id": MISSING_UUID,
            "course_id": MISSING_UUID,
            "goal_id": MISSING_UUID,
            "period_id": MISSING_UUID,
            "line_id": MISSING_UUID,
            "correction_id": MISSING_UUID,
            "adjustment_id": MISSING_UUID,
            "event_id": MISSING_UUID,
            "source": "attendance",
            "advance_id": MISSING_UUID,
            "claim_id": MISSING_UUID,
            "term_id": MISSING_UUID,
            "benefit_type_id": MISSING_UUID,
            "calendar_id": MISSING_UUID,
            "draft_id": MISSING_UUID,
            "change_id": MISSING_UUID,
            "letter_id": MISSING_UUID,
            "template_id": MISSING_UUID,
            "allocation_id": MISSING_UUID,
            "shift_id": MISSING_UUID,
            "overtime_id": MISSING_UUID,
            "version_number": "1",
            "kind": "leave",
        }

    manifest = json.loads(MANIFEST.read_text())
    hr_ops = [
        op
        for op in sorted(manifest["inventory"]["http"])
        if op.split(" ", 1)[1].startswith("/api/v1/hr")
    ]
    assert len(hr_ops) == 315

    hr_params: dict[str, dict[str, str]] = {
        "GET /api/v1/hr/site-attendance/completeness": {
            "project_id": hr_ids["project_id"],
            "work_date": date.today().isoformat(),
        },
        "GET /api/v1/hr/site-attendance/report.pdf": {
            "project_id": hr_ids["project_id"],
            "work_date": date.today().isoformat(),
        },
        "GET /api/v1/hr/site-attendance/workers": {
            "project_id": hr_ids["project_id"],
            "work_date": date.today().isoformat(),
        },
    }
    hr_bodies: dict[str, dict[str, Any]] = {
        "POST /api/v1/hr/offers/{offer_id}/pdf/preview": {"expected_version_number": 1},
        "POST /api/v1/hr/site-attendance": {
            "employee_id": hr_ids["employee_id"],
            "project_id": hr_ids["project_id"],
            "work_date": date.today().isoformat(),
            "attendance_status": "present",
            "worked_hours": "8.00",
        },
        "POST /api/v1/hr/site-attendance/{entry_id}/correction": {
            "employee_id": hr_ids["employee_id"],
            "project_id": hr_ids["project_id"],
            "work_date": date.today().isoformat(),
            "attendance_status": "present",
            "worked_hours": "8.00",
            "expected_revision": 1,
            "correction_reason": "Fix hours",
        },
        "POST /api/v1/hr/site-attendance/{entry_id}/decision": {
            "expected_revision": 1,
            "stage": "hr",
            "decision": "approved",
        },
    }
    hr_failures: list[str] = []
    async with _create_app_client() as client:
        for op in hr_ops:
            method, template = op.split(" ", 1)
            path = _fill_path(template, hr_ids)
            params = hr_params.get(op)
            body = hr_bodies.get(op)
            is_gated = op in HR_ROLE_GATED_EXTRA or any(
                template.startswith(prefix) for prefix in HR_ROLE_GATED_PREFIXES
            )
            if is_gated:
                # Check the withheld permission on all ten current business roles.
                for role, headers in role_headers.items():
                    resp = await client.request(method, path, params=params, headers=headers)
                    if (resp.status_code, resp.json().get("error_code")) != (
                        403, "PERMISSION_DENIED"
                    ):
                        hr_failures.append(f"Gated {op} as {role}: got {resp.status_code}")
                continue

            if template.startswith("/api/v1/hr/me"):
                # Self-service routes accept linked employee (`sup_headers`).
                me_body = {"note": "self"} if method in ("POST", "PUT", "PATCH") else None
                resp = await client.request(
                    method, path, params=params, json=me_body, headers=sup_headers
                )
                if resp.status_code in (401, 403, 500):
                    hr_failures.append(f"Self {op}: got {resp.status_code} ({resp.text[:120]})")
                continue

            if template.startswith("/api/v1/hr/site-workers"):
                allowed = [hr_headers, admin_headers, hr_exec_headers]
                denied = [sup_headers, qs_headers]
                if template.endswith("/identity") or template.endswith("/salary"):
                    allowed = [hr_headers]
                    denied.extend([md_headers, admin_headers, hr_exec_headers])
                elif "/salaries" in template:
                    allowed = [md_headers]
                    denied.extend([admin_headers, hr_exec_headers])
                    if method == "GET":
                        allowed.append(hr_headers)
                    else:
                        denied.append(hr_headers)
                else:
                    denied.append(md_headers)
                # Other tests own their vault keys. Probe the list without reading
                # any terms encrypted by an unrelated fixture.
                scope = {"worker_id": MISSING_UUID} if template.endswith("/salaries") else {}
                for hdr in allowed:
                    result = await client.request(method, path, headers=hdr, params=scope)
                    assert result.status_code in (200, 404, 422), op
                for hdr in denied:
                    result = await client.request(method, path, headers=hdr)
                    assert result.status_code == 403, op
                continue
            if template in {
                "/api/v1/hr/site-attendance/summary",
                "/api/v1/hr/site-attendance/export.xlsx",
                "/api/v1/hr/site-attendance/export.pdf",
            }:
                params = {"start": "2026-01-01", "end": "2026-01-01",
                          "project_id": hr_ids["project_id"]}
                ok = await client.get(path, params=params, headers=md_headers)
                assert ok.status_code == 200, op
                for hdr in (qs_headers, admin_headers, hr_exec_headers):
                    bad = await client.get(path, params=params, headers=hdr)
                    assert bad.status_code == 403, op
                continue
            if template.startswith("/api/v1/hr/site-attendance"):
                # Assigned supervisor or HR Manager passes auth gate; Admin Exec denied.
                allowed_hdr = (
                    hr_headers if method == "POST" and "decision" in template else sup_headers
                )
                ok = await client.request(
                    method, path, params=params, json=body, headers=allowed_hdr
                )
                if ok.status_code in (401, 403, 500):
                    hr_failures.append(f"Attend allow {op}: got {ok.status_code}")
                bad = await client.request(
                    method, path, params=params, json=body, headers=admin_headers
                )
                if bad.status_code not in (403, 404):
                    hr_failures.append(f"Attend deny {op}: got {bad.status_code}")
                continue

            if op in (
                "POST /api/v1/hr/employees/{employee_id}/link-account",
                "POST /api/v1/hr/offboarding/{case_id}/settlement",
                "POST /api/v1/hr/offboarding/{case_id}/settlement/{event_id}/review",
            ):
                # Requires users:manage (Directors only per ROLES_AND_PERMISSIONS.md).
                ok = await client.request(method, path, headers=md_headers)
                if ok.status_code in (401, 403, 500):
                    hr_failures.append(f"DirectorHR allow {op}: got {ok.status_code}")
                for denied_role, denied_hdr in (
                    ("hr_manager", hr_headers),
                    ("site_supervisor", sup_headers),
                ):
                    bad = await client.request(method, path, headers=denied_hdr)
                    if bad.status_code != 403:
                        hr_failures.append(
                            f"DirectorHR deny {op} as {denied_role}: got {bad.status_code}"
                        )
                continue

            if op == "POST /api/v1/hr/access-requests/{request_id}/decision":
                # Director or independent HR Manager may act; unauthorized roles denied 403.
                ok = await client.request(
                    method, path, json={"decision": "approved"}, headers=md_headers
                )
                if ok.status_code in (401, 403, 500):
                    hr_failures.append(f"Access allow {op}: got {ok.status_code}")
                bad = await client.request(
                    method, path, json={"decision": "approved"}, headers=sup_headers
                )
                if bad.status_code != 403:
                    hr_failures.append(f"Access deny {op}: got {bad.status_code}")
                continue

            if op in (
                "GET /api/v1/hr/offboarding/{case_id}/custody",
                "POST /api/v1/hr/offboarding/{case_id}/custody",
            ):
                ok = await client.request(method, path, headers=md_headers)
                if ok.status_code in (401, 403, 500):
                    hr_failures.append(f"Custody allow {op}: got {ok.status_code}")
                bad = await client.request(method, path, headers=qs_headers)
                if bad.status_code != 403:
                    hr_failures.append(f"Custody deny {op}: got {bad.status_code}")
                continue

            if op in (
                "GET /api/v1/hr/performance/reviews",
                "GET /api/v1/hr/performance/reviews/{review_id}",
                "POST /api/v1/hr/performance/reviews/{review_id}/actions",
            ):
                # Open to participant employee (`sup`) and HR performance manager; others scoped.
                ok = await client.request(method, path, headers=hr_headers)
                if ok.status_code in (401, 403, 500):
                    hr_failures.append(f"Perf allow {op}: got {ok.status_code}")
                emp_resp = await client.request(method, path, headers=sup_headers)
                if emp_resp.status_code in (401, 500):
                    hr_failures.append(f"Perf emp {op}: got {emp_resp.status_code}")
                continue

            # Standard operational HR endpoints: HR Manager passes gate; non-HR roles get 403.
            ok_resp = await client.request(
                method, path, params=params, json=body, headers=hr_headers,
            )
            if ok_resp.status_code in (401, 403, 500):
                hr_failures.append(
                    f"Op allow {op} as hr_manager: got {ok_resp.status_code} ({ok_resp.text[:120]})"
                )
            for denied_role, denied_hdr in (
                ("hr_executive_reader", hr_exec_headers),
                ("site_supervisor", sup_headers),
                ("administrative_executive", admin_headers),
            ):
                bad_resp = await client.request(
                    method, path, params=params, json=body, headers=denied_hdr,
                )
                if bad_resp.status_code != 403:
                    hr_failures.append(
                        f"Op deny {op} as {denied_role}: got {bad_resp.status_code} "
                        f"({bad_resp.text[:100]})"
                    )
    assert hr_failures == [], "\n".join(hr_failures)


async def test_support_and_super_admin_parity(monkeypatch) -> None:
    """Verify all 92 /api/v1/support/* and 4 /api/v1/super-admin/* boundaries."""
    await skip_if_database_unavailable()
    support_settings = Settings(app_env="test", support_portal_enabled=True)
    monkeypatch.setattr("app.api.v1.support.get_settings", lambda: support_settings)
    monkeypatch.setattr("app.services.support_identity.get_settings", lambda: support_settings)

    op_id, cred_id, priv_key = await seed_operator()
    unpriv_id, unpriv_cred, unpriv_key = await seed_operator()
    async with AsyncSessionLocal() as session:
        for cap in ALL_KNOWN_SUPPORT_CAPABILITIES:
            session.add(SupportOperatorGrant(operator_id=op_id, capability=cap))
        case_row = SupportCase(id=uuid4(), status="open")
        session.add(case_row)
        await session.commit()
        await session.refresh(case_row)
        case_id = str(case_row.id)

    _, md_headers = await _login_headers("managing_director")
    manifest = json.loads(MANIFEST.read_text())
    support_ops = [
        op
        for op in sorted(manifest["inventory"]["http"])
        if op.split(" ", 1)[1].startswith("/api/v1/support")
    ]
    recovery_status = "GET /api/v1/support/recovery/sets"
    assert len(support_ops) == 92 and recovery_status in support_ops

    public_support = {
        "GET /api/v1/support/auth/mode",
        "POST /api/v1/support/auth/options",
        "POST /api/v1/support/auth/verify",
        "POST /api/v1/support/auth/request-otp",
        "POST /api/v1/support/auth/verify-otp",
        "POST /api/v1/support/auth/cli/options",
        "POST /api/v1/support/auth/cli/start",
        "POST /api/v1/support/auth/cli/verify",
        "POST /api/v1/support/auth/cli-proof/options",
        "POST /api/v1/support/auth/cli-proof/start",
        "POST /api/v1/support/auth/cli-proof/submit",
        "POST /api/v1/support/auth/cli-proof/take",
        "POST /api/v1/support/registration/options",
        "POST /api/v1/support/registration/status",
        "POST /api/v1/support/registration/verify",
    }
    session_only = {
        "GET /api/v1/support/me",
        "POST /api/v1/support/auth/logout",
        "GET /api/v1/support/company/context",
        "GET /api/v1/support/company/owner-security",
        "GET /api/v1/support/policy/explain",
    }

    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=__import__("app.main", fromlist=["create_app"]).create_app()
            ),
            base_url=SUPPORT_ORIGIN,
            headers={"host": SUPPORT_HOST, "origin": SUPPORT_ORIGIN},
        ) as admin_client,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=__import__("app.main", fromlist=["create_app"]).create_app()
            ),
            base_url=SUPPORT_ORIGIN,
            headers={"host": SUPPORT_HOST, "origin": SUPPORT_ORIGIN},
        ) as unpriv_client,
    ):
        proof_admin = sign(await options(admin_client, op_id), op_id, cred_id, priv_key)
        assert (
            await admin_client.post(f"{SUPPORT_API}/auth/verify", json=proof_admin)
        ).status_code == 200
        admin_csrf = admin_client.cookies.get("garrison_support_csrf")
        if admin_csrf:
            admin_client.headers["x-support-csrf"] = admin_csrf

        proof_unpriv = sign(
            await options(unpriv_client, unpriv_id), unpriv_id, unpriv_cred, unpriv_key
        )
        assert (
            await unpriv_client.post(f"{SUPPORT_API}/auth/verify", json=proof_unpriv)
        ).status_code == 200
        unpriv_csrf = unpriv_client.cookies.get("garrison_support_csrf")
        if unpriv_csrf:
            unpriv_client.headers["x-support-csrf"] = unpriv_csrf

        now_dt = utc_now()
        dummy_req_id = str(uuid4())
        support_params: dict[str, dict[str, str]] = {
            "GET /api/v1/support/cases/{case_id}/audit": {
                "started_at": (now_dt - timedelta(hours=1)).isoformat(),
                "ended_at": now_dt.isoformat(),
            },
            "GET /api/v1/support/cases/{case_id}/logs": {
                "request_id": dummy_req_id,
                "started_at": (now_dt - timedelta(hours=1)).isoformat(),
                "ended_at": now_dt.isoformat(),
            },
            "GET /api/v1/support/cases/{case_id}/logs/stream": {
                "request_id": dummy_req_id,
            },
            "GET /api/v1/support/policy/explain": {
                "role_key": "site_supervisor",
                "permission_key": "reports:view",
            },
        }
        dummy_cred = {
            "id": "AAAA",
            "rawId": "AAAA",
            "type": "public-key",
            "response": {
                "authenticatorData": "AAAA",
                "clientDataJSON": "AAAA",
                "signature": "AAAA",
                "userHandle": "AAAA",
            },
        }
        dummy_filters = {
            "request_id": dummy_req_id,
            "started_at": (now_dt - timedelta(hours=1)).isoformat(),
            "ended_at": now_dt.isoformat(),
        }
        support_bodies: dict[str, dict[str, Any]] = {
            "PATCH /api/v1/support/feedback/{feedback_id}/status": {
                "status": "investigating",
                "expected_revision": 1,
            },
            "POST /api/v1/support/cases": {
                "external_ref": "CASE-1",
                "severity": "medium",
                "reason_code": "functional",
            },
            "POST /api/v1/support/cases/{case_id}/account-actions": {
                "kind": "revoke_sessions",
                "user_id": MISSING_UUID,
                "user_revision": 1,
                "case_revision": 1,
                "reason_code": "suspected_access",
                "reason": "Parity test authorization check.",
            },
            "POST /api/v1/support/cases/{case_id}/account-actions/{action_id}/{stage}": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
                "expected_digest": "0" * 64,
            },
            "POST /api/v1/support/cases/{case_id}/accounts/search": {
                "field": "email",
                "value": "nobody@example.com",
            },
            "POST /api/v1/support/cases/{case_id}/actions": {"kind": "close"},
            "POST /api/v1/support/cases/{case_id}/actions/{action_id}/apply": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
            },
            "POST /api/v1/support/cases/{case_id}/exports": {
                "filters": dummy_filters,
                "reason": "incident_review",
            },
            "POST /api/v1/support/cases/{case_id}/exports/{export_id}/download": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
                "expected_sha256": "0" * 64,
            },
            "POST /api/v1/support/cases/{case_id}/exports/{export_id}/review": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
                "expected_sha256": "0" * 64,
            },
            "POST /api/v1/support/cases/{case_id}/transitions": {
                "status": "investigating",
                "reason_code": "functional",
            },
            "POST /api/v1/support/company/commands/plan": {
                "command_kind": "unlock_account",
                "target_user_id": MISSING_UUID,
                "expected_user_revision": 0,
                "reason": "Valid support parity command test.",
            },
            "POST /api/v1/support/company/commands/{command_id}/execute": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
                "expected_plan_sha256": "0" * 64,
            },
            "POST /api/v1/support/company/users/{user_id}/diagnose-case": {
                "reason": "Valid support parity diagnosis check."
            },
            "POST /api/v1/support/custody/grant-changes": {
                "target_id": MISSING_UUID,
                "capability": "health.read",
                "enable": True,
            },
            "POST /api/v1/support/custody/grant-changes/{change_id}/{stage}": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
            },
            "POST /api/v1/support/custody/registrations": {
                "target_id": MISSING_UUID,
                "kind": "enroll",
            },
            "POST /api/v1/support/custody/registrations/{kind}/{proposal_id}/{stage}": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
            },
            "POST /api/v1/support/custody/registrations/{kind}/{proposal_id}/{stage}/options": {},
            "POST /api/v1/support/custody/suspensions": {"target_id": MISSING_UUID},
            "POST /api/v1/support/custody/suspensions/{suspension_id}/{stage}": {
                "challenge_id": MISSING_UUID,
                "credential": dummy_cred,
            },
        }
        support_headers: dict[str, dict[str, str]] = {
            "POST /api/v1/support/company/commands/plan": {"idempotency-key": dummy_req_id},
            "POST /api/v1/support/cases/{case_id}/account-actions": {
                "idempotency-key": dummy_req_id
            },
            "POST /api/v1/support/cases/{case_id}/actions": {"if-match": '"1"'},
            "POST /api/v1/support/cases/{case_id}/transitions": {"if-match": '"1"'},
        }
        support_failures: list[str] = []
        # Every authenticated support endpoint rejects business Bearer tokens cleanly.
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(
                app=__import__("app.main", fromlist=["create_app"]).create_app()
            ),
            base_url=SUPPORT_ORIGIN,
            headers={"host": SUPPORT_HOST, "origin": SUPPORT_ORIGIN, **md_headers},
        ) as biz_client:
            # Data inspector must authorize BEFORE checking entity allowlist (no 404 oracle).
            for entity_key in ("projects", "users"):
                inspector_anon = await biz_client.get(
                    f"/api/v1/support/company/data-inspector/{entity_key}"
                )
                if inspector_anon.status_code != 401:
                    support_failures.append(
                        f"Data inspector {entity_key} unauth oracle: {inspector_anon.status_code}"
                    )

            for op in support_ops:
                method, template = op.split(" ", 1)
                path = _fill_path(
                    template,
                    {
                        "case_id": case_id,
                        "user_id": str(op_id),
                        "entity_key": "projects",
                        "stage": "review",
                        "kind": "enroll",
                    },
                )
                if op in public_support:
                    continue
                biz_resp = await biz_client.request(
                    method,
                    path,
                    params=support_params.get(op),
                    json=support_bodies.get(op),
                    headers=support_headers.get(op),
                )
                if biz_resp.status_code not in (401, 403):
                    support_failures.append(f"Biz {op}: got {biz_resp.status_code}")

        # Preview write methods strictly refuse mutations with 403 SUPPORT_PREVIEW_READ_ONLY.
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            refusal = await admin_client.request(
                method, f"/api/v1/support/portal-preview/{MISSING_UUID}"
            )
            if (
                refusal.status_code != 403
                or refusal.json().get("error_code") != "SUPPORT_PREVIEW_READ_ONLY"
            ):
                support_failures.append(f"Preview write {method}: got {refusal.status_code}")

        # Unprivileged operator gets 403 on capability-gated endpoints; granted passes auth.
        for op in support_ops:
            method, template = op.split(" ", 1)
            if (
                op in public_support
                or op in session_only
                or template == "/api/v1/support/portal-preview/{view_id}"
                and method != "GET"
            ):
                continue
            path = _fill_path(
                template,
                {
                    "case_id": case_id,
                    "user_id": MISSING_UUID,
                    "entity_key": "projects",
                    "stage": "review",
                    "kind": "enroll",
                },
            )
            params = support_params.get(op)
            body = support_bodies.get(op)
            extra_hdr = support_headers.get(op)
            denied = await unpriv_client.request(
                method, path, params=params, json=body, headers=extra_hdr
            )
            if denied.status_code not in (403, 404, 422):
                support_failures.append(f"Unpriv {op}: got {denied.status_code}")
            if op == "GET /api/v1/support/cases/{case_id}/logs/stream":
                continue
            allowed = await admin_client.request(
                method, path, params=params, json=body, headers=extra_hdr
            )
            if op == recovery_status:
                for response in (denied, allowed):
                    assert response.status_code == 403
                    assert response.json()["error_code"] == "SUPPORT_RECOVERY_OPERATOR_REQUIRED"
                continue
            if allowed.status_code in (401, 500):
                support_failures.append(f"Granted {op}: got {allowed.status_code}")
        assert support_failures == [], "\n".join(support_failures)

    # Verify /api/v1/super-admin/* synthetic host-gated portal routes
    sa_settings = Settings(
        app_env="test",
        super_admin_enabled=True,
        support_portal_enabled=False,
        super_admin_otp_key=SecretStr("test-super-admin-otp-key-at-least-32-chars!!"),
    )
    monkeypatch.setattr("app.api.v1.super_admin.get_settings", lambda: sa_settings)
    monkeypatch.setattr("app.services.auth_service.get_settings", lambda: sa_settings)
    sa_user, _ = await _create_user_model("super_admin")
    monkeypatch.setattr("app.services.email_service.EmailService.send", lambda *_a, **_k: 1)
    monkeypatch.setattr(
        "app.services.email_service.EmailService.send", lambda *_a, **_k: 1
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(
            app=__import__("app.main", fromlist=["create_app"]).create_app()
        ),
        base_url="https://superadmin.garrisons.lk",
        headers={"host": "superadmin.garrisons.lk", "origin": "https://superadmin.garrisons.lk"},
    ) as sa_client:
        login_r = await sa_client.post(
            "/api/v1/super-admin/auth/login",
            json={"email": sa_user.email, "password": "Start123!"},
        )
        assert login_r.status_code == 200, login_r.text
        verify_r = await sa_client.post(
            "/api/v1/super-admin/auth/verify-otp",
            json={"challenge_id": MISSING_UUID, "otp": "000000"},
        )
        assert verify_r.status_code in (400, 401, 422)
        overview_r = await sa_client.get("/api/v1/super-admin/overview")
        assert overview_r.status_code == 401
        logout_r = await sa_client.post("/api/v1/super-admin/auth/logout")
        assert logout_r.status_code == 401


async def test_non_http_rbac_surfaces_parity() -> None:
    """Verify UI route guards, support sections/tools, CLI commands, and worker tasks."""
    manifest = json.loads(MANIFEST.read_text())
    inv = manifest["inventory"]

    # 1) Business UI routes vs App.tsx & portalNavigation.json
    fe_nav = (ROOT / "frontend/src/components/layout/portalNavigation.json").read_bytes()
    be_nav = (ROOT / "backend/app/portal_navigation.json").read_bytes()
    assert fe_nav == be_nav
    app_tsx = (ROOT / "frontend/src/App.tsx").read_text()
    for route in inv["business_routes"]:
        if route != "*":
            assert f'path="{route}"' in app_tsx, f"Missing UI route guard in App.tsx: {route}"

    # 2) Technical sections & tools vs SupportShell.tsx
    support_shell = (ROOT / "frontend/src/pages/support/SupportShell.tsx").read_text()
    for section in inv["technical_sections"]:
        assert f"key: '{section}'" in support_shell, f"Missing technical section: {section}"
    for tool in inv["technical_tools"]:
        assert f'id="tool-{tool}"' in support_shell, f"Missing technical tool target: {tool}"

    # 3) All inventoried CLI commands parse cleanly
    parser = garrisonctl.build_parser()
    for cmd_name in inv["cli"]:
        with pytest.raises(SystemExit) as exc:
            parser.parse_args([*cmd_name.split(), "--help"])
        assert exc.value.code == 0, f"CLI parse failed for {cmd_name}"

    # 4) All 22 Celery worker tasks exist in registered app tasks and enforce policy boundaries
    celery_app.loader.import_default_modules()
    registered_tasks = {name.rsplit(".", 1)[-1] for name in celery_app.tasks}
    for task_name in inv["worker_tasks"]:
        assert task_name in registered_tasks, f"Worker task missing: {task_name}"

    # Retain-only audit enforcement in archive_and_purge_logs + approved-only PDF export
    await skip_if_database_unavailable()
    retention_summary = await asyncio.to_thread(archive_and_purge_logs.run)
    assert "0 logs purged" in retention_summary

    with pytest.raises(AppException):
        await asyncio.to_thread(generate_report_pdf.run, MISSING_UUID, MISSING_UUID)
