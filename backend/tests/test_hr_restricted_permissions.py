"""GARR-73 / 60-finding HR-01: retain disabled business permission gates.

Only disposable synthetic identities are used. The existing CFG-15 fixture
models an exact actor's case capability in memory; it is not an assignment
facility, policy approval, role grant or authorization to activate a workflow.
"""

import asyncio
import io
import json
from copy import deepcopy
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import require_permission
from app.database import AsyncSessionLocal
from app.models.hr import HrEmployee, HrEmployeePrivate
from app.models.user import User
from app.schemas.hr import CompensationTermDecisionRequest, PayrollClosureRequest
from app.services.hr_crypto import encrypt_hr_value
from app.services.hr_payroll_export import preview_payroll_export
from app.services.hr_payroll_settlement import close_payroll_period, summarize_payroll_settlements
from app.services.hr_payroll_snapshot import (
    approve_payroll_snapshot,
    calculate_payroll_snapshot,
    read_frozen_payroll_source,
    read_payroll_adjustments,
    read_payroll_snapshot,
)
from app.services.hr_service import HrService
from app.services.hr_workforce_service import HrWorkforceService
from app.utils import permissions
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from scripts import garrisonctl
from scripts.garrisonctl_common import AUTH
from tests.test_cfg15_case_boundaries import case_probe as case_probe
from tests.test_cfg15_case_boundaries import synthetic_cases as synthetic_cases
from tests.test_hr import _auth, _client, _create_portal_user, _login, skip_if_database_unavailable
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool

GATED = (
    permissions.PERMISSION_HR_PAYROLL_PREPARE,
    permissions.PERMISSION_HR_PAYROLL_APPROVE,
    permissions.PERMISSION_HR_PAYROLL_SENSITIVE,
    permissions.PERMISSION_HR_CASES_RESTRICTED,
)
ROLES = (*sorted(permissions.VALID_ROLES), "admin", "unknown")
ROOT = "/api/v1/hr"
DIGEST = "0" * 64


@pytest.fixture(autouse=True)
def unchanged_role_catalogue():
    before = deepcopy(permissions.ROLE_PERMISSIONS)
    yield
    assert permissions.ROLE_PERMISSIONS == before
    assert all(permissions.roles_with_permission(key) == set() for key in GATED)


@pytest.mark.parametrize("permission", GATED)
@pytest.mark.parametrize("role", ROLES)
def test_hr01_permission_helpers_and_route_dependency_keep_gates_disabled(role, permission):
    actor = User(id=uuid4(), role=role, is_active=True)
    assert permission not in permissions.permissions_for_role(role)
    assert permissions.roles_with_permission(permission) == set()
    assert permissions.has_permission(actor, permission) is False
    for check in (permissions.ensure_permission, lambda user, key: require_permission(key)(user)):
        with pytest.raises(AppException) as denied:
            check(actor, permission)
        assert denied.value.status_code == 403
        assert denied.value.error_code == (
            "PERMISSION_DENIED" if role in permissions.VALID_ROLES else "INVALID_ROLE"
        )


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.asyncio
async def test_hr01_service_gates_deny_before_any_record_or_audit_lookup(role):
    session = AsyncMock(spec=AsyncSession)
    service = HrWorkforceService(session)
    actor = User(id=uuid4(), role=role, is_active=True)
    record_id = uuid4()
    closure = PayrollClosureRequest(
        expected_snapshot_digest=DIGEST,
        expected_csv_sha256=DIGEST,
        expected_settlement_digest=DIGEST,
    )
    calls = (
        lambda: service.list_compensation_terms(employee_id=record_id, actor=actor),
        lambda: service.decide_compensation_term(
            record_id, CompensationTermDecisionRequest(decision="approve"), actor
        ),
        lambda: service.read_advance(record_id, actor),
        lambda: service.list_advances(employee_id=record_id, actor=actor, limit=1, offset=0),
        lambda: service.get_reimbursement_for_review(record_id, actor),
        lambda: service.list_hr_cases(actor, limit=1, offset=0),
        lambda: service.get_hr_case(record_id, actor),
        lambda: calculate_payroll_snapshot(session, record_id, [uuid4()], actor),
        lambda: read_payroll_snapshot(session, record_id, actor),
        lambda: read_frozen_payroll_source(session, record_id, "time", actor),
        lambda: read_payroll_adjustments(session, record_id, actor),
        lambda: approve_payroll_snapshot(session, record_id, DIGEST, actor),
        lambda: preview_payroll_export(session, record_id, actor),
        lambda: summarize_payroll_settlements(session, record_id, actor),
        lambda: close_payroll_period(session, record_id, closure, actor),
    )
    for call in calls:
        with pytest.raises(AppException) as denied:
            await call()
        assert denied.value.status_code == 403
        assert denied.value.error_code == (
            "PERMISSION_DENIED" if role in permissions.VALID_ROLES else "INVALID_ROLE"
        )
    assert not session.mock_calls


def restricted_requests():
    record_id = str(uuid4())
    run = f"{ROOT}/payroll/runs/{record_id}"
    return (
        ("GET", f"{ROOT}/payroll/policies", None),
        ("GET", f"{ROOT}/payroll/policies/{record_id}", None),
        ("GET", f"{ROOT}/payroll/periods", None),
        ("GET", f"{ROOT}/payroll/runs", None),
        ("GET", run, None),
        ("GET", f"{run}/snapshot", None),
        ("GET", f"{run}/snapshot/sources/time", None),
        ("GET", f"{run}/adjustments", None),
        ("POST", f"{run}/calculate", {"employee_ids": [record_id]}),
        ("POST", f"{run}/approve", {"expected_snapshot_digest": DIGEST}),
        ("GET", f"{run}/payment-export/preview", None),
        ("GET", f"{run}/settlements", None),
        (
            "POST",
            f"{run}/close",
            {
                "expected_snapshot_digest": DIGEST,
                "expected_csv_sha256": DIGEST,
                "expected_settlement_digest": DIGEST,
            },
        ),
        ("GET", f"{ROOT}/compensation/{record_id}?reveal_sensitive=true", None),
        ("GET", f"{ROOT}/advances/{record_id}", None),
        ("GET", f"{ROOT}/cases", None),
    )


@pytest.mark.parametrize("role", sorted(permissions.BUSINESS_ROLES))
@pytest.mark.asyncio
async def test_hr01_authenticated_identity_projection_and_direct_endpoints_stay_disabled(role):
    await skip_if_database_unavailable()
    _, email, password = await _create_portal_user(role)
    async with _client() as client:
        headers = _auth(await _login(client, email, password))
        identity = await client.get("/api/v1/auth/me", headers=headers)
        assert identity.status_code == 200
        assert identity.json()["role"] == role
        assert identity.json()["permissions"] == permissions.permissions_for_role(role)
        assert set(GATED).isdisjoint(identity.json()["permissions"])
        for method, path, body in restricted_requests():
            denied = await client.request(method, path, json=body, headers=headers)
            assert denied.status_code == 403, (method, path, denied.text)
            assert denied.json()["error_code"] == "PERMISSION_DENIED"


@pytest.mark.asyncio
async def test_hr01_direct_endpoints_require_authentication():
    async with _client() as client:
        for method, path, body in restricted_requests():
            denied = await client.request(method, path, json=body)
            assert denied.status_code == 401
            assert denied.json()["error_code"] == "AUTH_REQUIRED"


@pytest.mark.asyncio
async def test_hr01_existing_hr_vault_access_does_not_reveal_payroll_fields():
    await skip_if_database_unavailable()
    actor_id, email, password = await _create_portal_user("hr_manager")
    employee_ids = [uuid4(), uuid4()]
    payroll_fields = (
        "bank_name",
        "bank_branch",
        "bank_account_masked",
        "bank_account_plain",
        "tax_id_masked",
        "tax_id_plain",
        "epf_number_masked",
        "epf_number_plain",
        "etf_number_masked",
        "etf_number_plain",
    )
    async with AsyncSessionLocal() as session:
        for index, employee_id in enumerate(employee_ids):
            session.add(
                HrEmployee(
                    id=employee_id,
                    employee_code=f"SYN-HR01-{uuid4().hex[:10]}",
                    first_name="Synthetic",
                    last_name="Vault",
                    full_name="Synthetic Vault",
                    user_id=UUID(actor_id) if index == 0 else None,
                )
            )
        await session.flush()
        for employee_id in employee_ids:
            session.add(
                HrEmployeePrivate(
                    employee_id=employee_id,
                    bank_name="synthetic-hr01-bank",
                    bank_branch="synthetic-hr01-branch",
                    bank_account_masked="synthetic-mask",
                    bank_account_encrypted=encrypt_hr_value("synthetic-hr01-financial-value"),
                    tax_id_masked="synthetic-mask",
                    epf_number_masked="synthetic-mask",
                    etf_number_masked="synthetic-mask",
                )
            )
        await session.commit()
        actor = await session.get(User, UUID(actor_id))
        assert actor is not None
        for employee_id in employee_ids:
            projection = await HrService(session).get_employee_private(
                employee_id, actor, reveal_sensitive=True
            )
            assert all(getattr(projection, field) is None for field in payroll_fields)
    async with _client() as client:
        headers = _auth(await _login(client, email, password))
        for employee_id in employee_ids:
            response = await client.get(
                f"{ROOT}/employees/{employee_id}/private?reveal_sensitive=true", headers=headers
            )
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            assert all(response.json()[field] is None for field in payroll_fields)
            assert "synthetic-hr01" not in response.text
            assert (
                await client.get(
                    f"{ROOT}/compensation/{employee_id}?reveal_sensitive=true", headers=headers
                )
            ).status_code == 403


@pytest.mark.parametrize("role", sorted(permissions.VALID_ROLES))
@pytest.mark.parametrize(
    "command",
    (
        ["payroll", "policies", "list"],
        ["payroll", "approve", "--run-id"],
        ["compensation", "list", "--employee-id"],
        ["cases", "list"],
    ),
)
def test_hr01_cli_uses_identity_permissions_without_role_elevation(role, command, monkeypatch):
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://hr01.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-hr01-token")
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path))
        assert calls == [("GET", "/api/v1/auth/me")]
        return httpx.Response(
            200,
            json={
                "id": str(uuid4()),
                "role": role,
                "permissions": permissions.permissions_for_role(role),
            },
        )

    arguments = [*command]
    if arguments[-1] in {"--employee-id", "--run-id"}:
        arguments.append(str(uuid4()))
    if arguments[:2] == ["payroll", "approve"]:
        arguments.append("--dry-run")
    stdout, stderr = io.StringIO(), io.StringIO()
    code = garrisonctl.run(
        ["hr", *arguments, "--json"],
        transport=httpx.MockTransport(handler),
        stdout=stdout,
        stderr=stderr,
    )
    assert code == AUTH, stdout.getvalue() + stderr.getvalue()
    assert calls == [("GET", "/api/v1/auth/me")]
    assert json.loads(stdout.getvalue())["changed"] is False


@pytest.mark.parametrize("state", ("inactive", "deleted", "revision", "unsupported", "technical"))
@pytest.mark.asyncio
async def test_hr01_unusable_current_identity_invalidates_ordinary_fixture_token(state):
    await skip_if_database_unavailable()
    actor_id, email, password = await _create_portal_user("hr_manager")
    async with _client() as client:
        headers = _auth(await _login(client, email, password))
        assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200
        async with AsyncSessionLocal() as session:
            actor = await session.get(User, UUID(actor_id))
            assert actor is not None
            if state == "inactive":
                actor.is_active = False
            elif state == "deleted":
                actor.deleted_at = utc_now()
            elif state == "revision":
                actor.access_revision += 1
            else:
                actor.role = "admin" if state == "unsupported" else "super_admin"
            await session.commit()
        for path in ("/api/v1/auth/me", f"{ROOT}/payroll/runs", f"{ROOT}/cases"):
            denied = await client.get(path, headers=headers)
            assert denied.status_code == 401
            assert denied.json()["error_code"] == "INVALID_TOKEN"


@pytest.mark.asyncio
async def test_hr01_current_database_role_overrides_the_ordinary_tokens_earlier_role():
    await skip_if_database_unavailable()
    actor_id, email, password = await _create_portal_user("hr_manager")
    async with _client() as client:
        headers = _auth(await _login(client, email, password))
        # Deliberately preserve the fixture revision to isolate current-role lookup.
        async with AsyncSessionLocal() as session:
            actor = await session.get(User, UUID(actor_id))
            assert actor is not None
            actor.role = "hr_executive_reader"
            await session.commit()
        current = await client.get("/api/v1/auth/me", headers=headers)
        assert current.status_code == 200
        assert current.json()["role"] == "hr_executive_reader"
        assert current.json()["permissions"] == permissions.permissions_for_role(
            "hr_executive_reader"
        )
        assert set(GATED).isdisjoint(current.json()["permissions"])
        for path in (f"{ROOT}/payroll/runs", f"{ROOT}/cases"):
            assert (await client.get(path, headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_hr01_exact_case_fixture_revocation_rechecks_service_api_and_cli(
    synthetic_cases, case_probe, monkeypatch
):
    credentials, ids, cases, _ = synthetic_cases
    monkeypatch.setenv("GARRISON_API_BASE_URL", "http://127.0.0.1:8425")
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)
    case_probe.add(ids["owner"])
    async with _client() as client:
        token = await _login(client, *credentials["owner"][1:])
        headers = _auth(token)
        monkeypatch.setenv("GARRISON_ACCESS_TOKEN", token)
        loop = asyncio.get_running_loop()

        async def send(request):
            assert request.method == "GET"
            return await client.get(request.url.raw_path.decode(), headers=request.headers)

        def transport(request):
            result = asyncio.run_coroutine_threadsafe(send(request), loop).result(timeout=10)
            return httpx.Response(
                result.status_code, headers=result.headers, content=result.content
            )

        async def cli(expected):
            stdout, stderr = io.StringIO(), io.StringIO()
            code = await asyncio.to_thread(
                garrisonctl.run,
                ["hr", "cases", "list", "--json"],
                transport=httpx.MockTransport(transport),
                stdout=stdout,
                stderr=stderr,
            )
            assert code == expected, stdout.getvalue() + stderr.getvalue()
            output = stdout.getvalue() + stderr.getvalue()
            assert cases["owned"].title not in output
            assert "synthetic-cfg15-private" not in output
            return json.loads(stdout.getvalue())

        async with AsyncSessionLocal() as session:
            actor = await session.get(User, ids["owner"])
            assert actor is not None
            rows, total = await HrWorkforceService(session).list_hr_cases(actor, limit=10, offset=0)
            assert total == 2
            assert all(row.details_plain is None and row.resolution_notes is None for row in rows)
        assert (await cli(0))["data"]["total"] == 2
        assert (
            await client.get(f"{ROOT}/cases/{cases['owned'].id}", headers=headers)
        ).status_code == 200
        case_probe.remove(ids["owner"])
        assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 200
        assert (await client.get(f"{ROOT}/cases", headers=headers)).status_code == 403
        await cli(AUTH)
        async with AsyncSessionLocal() as session:
            actor = await session.get(User, ids["owner"])
            assert actor is not None
            with pytest.raises(AppException) as denied:
                await HrWorkforceService(session).list_hr_cases(actor, limit=10, offset=0)
            assert denied.value.status_code == 403
