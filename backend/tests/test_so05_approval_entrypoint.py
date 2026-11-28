"""SO-05 defensive API checks; CFG-12 has supplied no approved new category."""

from collections.abc import AsyncIterator
from datetime import timedelta
from typing import cast
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import Table, select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.database import AsyncSessionLocal, engine
from app.main import app
from app.models.activity_log import ActivityLog
from app.models.approval import Approval
from app.models.auth import AuthSession
from app.models.finance import Invoice, Payment
from app.models.inventory import (
    InventoryLocationStock,
    InventoryMovement,
    MaterialRequest,
    MaterialRequestLine,
    MaterialRequestSubmission,
)
from app.models.notification import Notification
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.task_outbox import TaskOutbox
from app.models.user import User
from app.services.email_service import EmailDeliveryError
from app.utils.security import create_access_token, utc_now
from tests.password_fixtures import hash_fixture_password
from tests.test_cfg12_approval_boundaries import ROLES, UNAPPROVED_TYPES

pytestmark = pytest.mark.asyncio
BUSINESS_ROLES = tuple(role for role in ROLES if role != "super_admin")
OWNING_TYPES = ("material_request", "daily_report", "document", "invoice")
PASSWORD = "Synthetic-SO05-123!"


@pytest.fixture
async def client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[httpx.AsyncClient]:
    def unavailable_email(*_args, **_kwargs):
        # Real test-environment login/OTP checks still run; no transport is used.
        raise EmailDeliveryError("SO-05 synthetic transport is unavailable")

    def forbid_publication(*_args, **_kwargs):
        pytest.fail("SO-05 checks must not publish a task")

    monkeypatch.setattr("app.services.email_service.EmailService.send", unavailable_email)
    monkeypatch.setattr("app.tasks.outbox.celery_app.send_task", forbid_publication)
    assert get_settings().log_purge_enabled is False
    assert not app.dependency_overrides
    await engine.dispose()
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as http_client:
            yield http_client
    finally:
        await engine.dispose()


async def actor(role: str) -> User:
    user = User(
        email=f"so05-{uuid4().hex}@example.com",
        full_name="Synthetic SO-05 actor",
        role=role,
        is_active=True,
        password_hash=hash_fixture_password(PASSWORD),
        must_change_password=False,
    )
    async with AsyncSessionLocal() as session:
        session.add(user)
        await session.commit()
    return user


async def login(client: httpx.AsyncClient, user: User) -> dict[str, str]:
    challenge = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD}
    )
    assert challenge.status_code == 200, challenge.text
    verified = await client.post(
        "/api/v1/auth/verify-otp",
        json={
            "challenge_id": challenge.json()["challenge_id"],
            "otp": challenge.json()["dev_otp"],
        },
    )
    assert verified.status_code == 200, verified.text
    return {"Authorization": f"Bearer {verified.json()['access_token']}"}


async def effects() -> dict[str, list[dict]]:
    """Compare persisted business rows and domain audit, preserving HTTP attempt audit."""
    result = {}
    async with AsyncSessionLocal() as session:
        for model in (
            Approval,
            MaterialRequest,
            MaterialRequestSubmission,
            MaterialRequestLine,
            InventoryLocationStock,
            InventoryMovement,
            Invoice,
            Payment,
            Notification,
            TaskOutbox,
            ActivityLog,
        ):
            table = cast(Table, model.__table__)
            query = select(table).order_by(*table.primary_key.columns)
            if model is ActivityLog:
                query = query.where(
                    ActivityLog.action.not_in(("http.request", "http.app_exception"))
                )
            rows = await session.execute(query)
            result[table.name] = [dict(row) for row in rows.mappings()]
    return result


async def denied(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    headers: dict[str, str],
    status: int,
    error: str,
    payload: dict | None = None,
) -> None:
    before = await effects()
    response = await client.request(method, path, headers=headers, json=payload)
    assert (response.status_code, response.json()["error_code"]) == (status, error), response.text
    assert await effects() == before
    async with AsyncSessionLocal() as session:
        records = list(
            await session.scalars(
                select(ActivityLog).where(
                    ActivityLog.request_id == response.headers["X-Request-ID"]
                )
            )
        )
        assert len(records) == 2
        by_action = {row.action: row for row in records}
        assert set(by_action) == {"http.request", "http.app_exception"}
        attempt = by_action["http.request"]
        assert (attempt.action, attempt.http_method, attempt.endpoint, attempt.status_code) == (
            "http.request",
            method,
            path,
            status,
        )
        exception = by_action["http.app_exception"]
        assert exception.status_code == status
        assert exception.context_payload is not None
        assert exception.context_payload["error_code"] == error


async def historical_approval(user: User, request_type: str) -> Approval:
    submitter = await actor("site_supervisor")
    now = utc_now()
    async with AsyncSessionLocal() as session:
        project = Project(
            name="Synthetic SO-05 scope",
            code=f"SO05-{uuid4().hex[:10]}",
            location="Synthetic site",
            description="Disposable SO-05 fixture",
            scope_of_work="Synthetic scope",
            status="active",
            start_date=now.date(),
            target_end_date=now.date(),
            client_name="Synthetic client",
            contract_number=f"SO05-{uuid4().hex[:10]}",
            created_by=submitter.id,
        )
        session.add(project)
        await session.flush()
        session.add(ProjectMember(project_id=project.id, user_id=user.id))
        approval = Approval(
            request_type=request_type,
            request_id=uuid4(),
            project_id=project.id,
            submitter_id=submitter.id,
            approver_id=user.id,
            delegated_to_id=user.id,
            escalation_user_id=user.id,
            status="escalated",
            title="Synthetic historical assignment",
            submitted_at=now,
            due_at=now + timedelta(days=1),
            escalated_at=now,
        )
        session.add(approval)
        await session.commit()
    return approval


@pytest.mark.parametrize("role", BUSINESS_ROLES)
@pytest.mark.parametrize("request_type", (*UNAPPROVED_TYPES, *OWNING_TYPES))
async def test_public_creation_and_replay_leave_business_effects_unchanged(
    client: httpx.AsyncClient, role: str, request_type: str
) -> None:
    headers = await login(client, await actor(role))
    payload = {
        "request_type": request_type,
        "request_id": str(uuid4()),
        "title": "Synthetic unapproved direct creation",
        # Extra input cannot expose the service-only flag through this route.
        "internal": True,
    }
    for _ in range(2):
        await denied(
            client, "POST", "/api/v1/approvals", headers, 403, "APPROVAL_TYPE_FORBIDDEN", payload
        )


@pytest.mark.parametrize("role", BUSINESS_ROLES)
@pytest.mark.parametrize("request_type", (*UNAPPROVED_TYPES, "invoice"))
async def test_historical_assignments_do_not_enable_decisions_or_delegation(
    client: httpx.AsyncClient, role: str, request_type: str
) -> None:
    user = await actor(role)
    headers = await login(client, user)
    approval = await historical_approval(user, request_type)
    path = f"/api/v1/approvals/{approval.id}"
    for action in ("approve", "reject", "return", "delegate"):
        await denied(
            client,
            "POST",
            f"{path}/{action}",
            headers,
            403,
            "APPROVAL_FORBIDDEN",
            {
                "comments": "Synthetic independent decision",
                "reason": "Synthetic delegation",
                "delegated_to_id": str(user.id),
            },
        )
    for decision in ("approved", "rejected"):
        await denied(
            client,
            "POST",
            f"{path}/override",
            headers,
            403,
            "APPROVAL_OVERRIDE_FORBIDDEN",
            {"decision": decision, "reason": "Synthetic override"},
        )
    await denied(
        client,
        "GET",
        f"{path}/delegates",
        headers,
        403,
        "APPROVAL_FORBIDDEN"
        if role
        in {
            "managing_director",
            "operations_director",
            "group_project_manager",
            "mep_project_manager",
        }
        else "PERMISSION_DENIED",
    )


@pytest.mark.parametrize("request_type", ("daily_report", "document"))
async def test_inbox_cannot_replace_existing_owning_decision_routes(
    client: httpx.AsyncClient, request_type: str
) -> None:
    user = await actor("operations_director")
    headers = await login(client, user)
    approval = await historical_approval(user, request_type)
    path = f"/api/v1/approvals/{approval.id}"
    for action in ("approve", "reject", "return", "delegate", "delegates"):
        await denied(
            client,
            "GET" if action == "delegates" else "POST",
            f"{path}/{action}",
            headers,
            409,
            "APPROVAL_REQUIRES_OWNING_WORKFLOW",
            None
            if action == "delegates"
            else {
                "comments": "Synthetic owning decision",
                "reason": "Synthetic delegation",
                "delegated_to_id": str(user.id),
            },
        )


@pytest.mark.parametrize("state", ("inactive", "deleted", "revision", "role", "revoked"))
async def test_current_authentication_is_checked_before_category_actions(
    client: httpx.AsyncClient, state: str
) -> None:
    user = await actor("operations_director")
    headers = await login(client, user)
    approval = await historical_approval(user, "project_change")
    async with AsyncSessionLocal() as session:
        current = await session.get(User, user.id)
        assert current is not None
        if state == "inactive":
            current.is_active = False
        elif state == "deleted":
            current.deleted_at = utc_now()
        elif state == "revision":
            current.access_revision += 1
        elif state == "role":
            current.role = "super_admin"
        else:
            auth_session = await session.scalar(
                select(AuthSession).where(AuthSession.user_id == user.id)
            )
            assert auth_session is not None
            auth_session.revoked_at = utc_now()
        await session.commit()
    for path in ("/api/v1/approvals", f"/api/v1/approvals/{approval.id}/approve"):
        await denied(client, "POST", path, headers, 401, "INVALID_TOKEN", {})


async def test_technical_identity_cannot_enter_business_approval_routes(
    client: httpx.AsyncClient,
) -> None:
    user = await actor("super_admin")
    # A locally signed fixture token does not grant this account a business session.
    token, _ = create_access_token(user.id, user.role, token_type="super_admin_access")
    await denied(
        client,
        "POST",
        "/api/v1/approvals",
        {"Authorization": f"Bearer {token}"},
        401,
        "INVALID_TOKEN",
        {"request_type": "project_change", "request_id": str(uuid4()), "title": "Synthetic"},
    )


@pytest.mark.parametrize("request_type", (*UNAPPROVED_TYPES, "invoice", "daily_report", "document"))
async def test_database_rejects_material_stage_metadata_for_other_categories(
    client: httpx.AsyncClient, request_type: str
) -> None:
    user = await actor("mep_project_manager")
    approval = await historical_approval(user, request_type)
    before = await effects()
    async with AsyncSessionLocal() as session:
        row = await session.get(Approval, approval.id)
        assert row is not None
        row.submission_revision = 1
        with pytest.raises(IntegrityError) as invalid:
            await session.flush()
        assert getattr(invalid.value.orig, "sqlstate", None) == "23514"
        assert "material_submission_stage" in str(invalid.value.orig)
        await session.rollback()
    assert await effects() == before


@pytest.mark.parametrize("action", ("reject", "return"))
@pytest.mark.parametrize("comments", (None, "", "   "))
async def test_required_reasons_are_validated_without_creating_a_decision(
    client: httpx.AsyncClient, action: str, comments: str | None
) -> None:
    user = await actor("operations_director")
    headers = await login(client, user)
    approval = await historical_approval(user, "project_change")
    await denied(
        client,
        "POST",
        f"/api/v1/approvals/{approval.id}/{action}",
        headers,
        422,
        "REJECTION_REASON_REQUIRED",
        {"comments": comments},
    )
