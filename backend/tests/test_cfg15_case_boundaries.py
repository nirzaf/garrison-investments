"""CFG-15 probes of existing controls; synthetic actors are not policy approvals.

The dormant opener path needs a test-local, exact-actor capability stub. Neither
the role catalogue nor any account, assignment or approval is granted authority.
"""

import asyncio
import io
import json
import stat
from copy import deepcopy
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models.activity_log import ActivityLog
from app.models.hr import HrCase, HrDocument, HrEmployee
from app.models.user import User
from app.schemas.hr import HrCaseCloseRequest, HrCaseCreateRequest, HrCaseResponse
from app.services.hr_crypto import encrypt_hr_value
from app.services.hr_workforce_service import HrWorkforceService
from app.utils import permissions
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from scripts import garrisonctl, garrisonctl_access
from scripts.garrisonctl_common import AUTH, CONFLICT
from tests.test_hr import _auth, _client, _create_portal_user, _login, skip_if_database_unavailable
from tests.test_hr import hr_fernet_env as hr_fernet_env
from tests.test_hr import isolated_engine_pool as isolated_engine_pool

CASES = "/api/v1/hr/cases"
CASE_PERMISSION = "hr:cases:restricted"
BUSINESS_ROLES = (
    "managing_director",
    "operations_director",
    "group_project_manager",
    "mep_project_manager",
    "quantity_surveyor",
    "senior_site_supervisor",
    "site_supervisor",
    "hr_manager",
    "administrative_executive",
    "hr_executive_reader",
)
PRIVATE_DETAIL = "synthetic-cfg15-private-narrative"
PRIVATE_NOTE = "synthetic-cfg15-private-resolution"


@pytest.fixture
def case_probe(monkeypatch):
    """Model the existing capability for chosen fixture UUIDs, never an HR role."""
    catalogue = deepcopy(permissions.ROLE_PERMISSIONS)
    eligible = set()
    original = permissions.has_permission
    original_cli = garrisonctl_access.has_cli_permission

    def capability(actor, permission):
        if permission == CASE_PERMISSION:
            return actor.id in eligible
        return original(actor, permission)

    def cli_capability(ctx, permission):
        if permission == CASE_PERMISSION:
            return UUID(ctx.identity()["id"]) in eligible
        return original_cli(ctx, permission)

    monkeypatch.setattr(permissions, "has_permission", capability)
    monkeypatch.setattr(garrisonctl_access, "has_cli_permission", cli_capability)
    yield eligible
    assert permissions.ROLE_PERMISSIONS == catalogue
    assert permissions.roles_with_permission(CASE_PERMISSION) == set()


@pytest.mark.parametrize("role", (*BUSINESS_ROLES, "super_admin", "admin", "unknown"))
@pytest.mark.parametrize("operation", ("create", "list", "get", "close"))
@pytest.mark.asyncio
async def test_cfg15_catalogue_denies_before_case_lookup(role, operation):
    assert permissions.roles_with_permission(CASE_PERMISSION) == set()
    actor = User(id=uuid4(), role=role, is_active=True)
    session = AsyncMock(spec=AsyncSession)
    service = HrWorkforceService(session)
    if operation == "create":
        call = service.create_hr_case(
            HrCaseCreateRequest(
                case_code="SYN-CFG15",
                case_type="other",
                title="Synthetic case",
                details=PRIVATE_DETAIL,
            ),
            actor,
        )
    elif operation == "list":
        call = service.list_hr_cases(actor, limit=1, offset=0)
    elif operation == "get":
        call = service.get_hr_case(uuid4(), actor)
    else:
        call = service.close_hr_case(
            uuid4(), HrCaseCloseRequest(status="closed", expected_state_sha256="0" * 64), actor
        )
    with pytest.raises(AppException) as denied:
        await call
    assert denied.value.status_code == 403
    assert denied.value.error_code == (
        "INVALID_ROLE" if role in {"admin", "unknown"} else "PERMISSION_DENIED"
    )
    assert not session.mock_calls


@pytest.mark.parametrize("state", ("inactive", "deleted"))
@pytest.mark.asyncio
async def test_cfg15_unusable_actor_denied_even_with_fixture_capability(state, case_probe):
    actor = User(id=uuid4(), role="hr_manager", is_active=state != "inactive")
    actor.deleted_at = utc_now() if state == "deleted" else None
    case_probe.add(actor.id)
    session = AsyncMock(spec=AsyncSession)
    with pytest.raises(AppException) as denied:
        await HrWorkforceService(session).get_hr_case(uuid4(), actor)
    assert denied.value.status_code == 403
    assert not session.mock_calls


@pytest.fixture
async def synthetic_cases():
    await skip_if_database_unavailable()
    credentials = {
        key: await _create_portal_user("hr_manager") for key in ("owner", "other", "subject")
    }
    ids = {key: UUID(value[0]) for key, value in credentials.items()}
    subject_id, owner_employee_id, document_id = uuid4(), uuid4(), uuid4()
    async with AsyncSessionLocal() as session:
        for employee_id, key in ((subject_id, "subject"), (owner_employee_id, "owner")):
            session.add(
                HrEmployee(
                    id=employee_id,
                    user_id=ids[key],
                    employee_code=f"SYN-CFG15-{uuid4().hex[:8]}",
                    first_name="Synthetic",
                    last_name=key,
                    full_name=f"Synthetic {key}",
                )
            )
        await session.flush()
        cases = {}
        for label, opener, employee in (
            ("owned", ids["owner"], subject_id),
            ("second", ids["owner"], None),
            ("foreign", ids["other"], None),
            ("self_subject", ids["owner"], owner_employee_id),
            ("subject_opener", ids["subject"], subject_id),
            ("orphan", None, None),
        ):
            row = HrCase(
                id=uuid4(),
                case_code=f"SYN-CFG15-{uuid4().hex[:12]}",
                employee_id=employee,
                case_type="grievance",
                severity="medium",
                title=f"Synthetic private {label}",
                opened_by_id=opener,
                details_encrypted=encrypt_hr_value(PRIVATE_DETAIL),
                status="open",
                resolution_notes="hr-case-fernet-v1:" + encrypt_hr_value(PRIVATE_NOTE),
            )
            session.add(row)
            cases[label] = row
        session.add(
            HrDocument(
                id=document_id,
                employee_id=subject_id,
                title="Synthetic disciplinary evidence",
                category="disciplinary",
                document_type="disciplinary",
            )
        )
        await session.commit()
        frozen = {
            row.id: (row.status, row.details_encrypted, row.resolution_notes, row.opened_by_id)
            for row in cases.values()
        }
    yield credentials, ids, cases, document_id
    async with AsyncSessionLocal() as session:
        # Reads and rejected mutations must preserve every seeded case, including legacy scope.
        for case_id, expected in frozen.items():
            row = await session.get(HrCase, case_id)
            assert row is not None
            assert (
                row.status,
                row.details_encrypted,
                row.resolution_notes,
                row.opened_by_id,
            ) == expected


@pytest.mark.parametrize("role", BUSINESS_ROLES)
@pytest.mark.asyncio
async def test_cfg15_authenticated_business_roles_have_no_case_access(role):
    await skip_if_database_unavailable()
    _, email, password = await _create_portal_user(role)
    async with _client() as client:
        headers = _auth(await _login(client, email, password))
        for method, path, body in (
            ("GET", CASES, None),
            ("GET", f"{CASES}/{uuid4()}", None),
            (
                "POST",
                CASES,
                {
                    "case_code": "SYN-CFG15",
                    "case_type": "other",
                    "title": "Synthetic title",
                    "details": PRIVATE_DETAIL,
                },
            ),
            (
                "POST",
                f"{CASES}/{uuid4()}/close",
                {"status": "closed", "expected_state_sha256": "0" * 64},
            ),
        ):
            response = await client.request(method, path, json=body, headers=headers)
            assert response.status_code == 403
            assert response.headers["cache-control"] == "no-store"
            assert PRIVATE_DETAIL not in response.text


@pytest.mark.asyncio
async def test_cfg15_no_authentication_fails_closed():
    async with _client() as client:
        for method, path in (
            ("GET", CASES),
            ("GET", f"{CASES}/{uuid4()}"),
            ("POST", CASES),
            ("POST", f"{CASES}/{uuid4()}/close"),
        ):
            response = await client.request(method, path, json={})
            assert response.status_code == 401
            assert response.headers["cache-control"] == "no-store"


@pytest.mark.asyncio
async def test_cfg15_opener_scope_subject_exclusion_and_bounded_lists(synthetic_cases, case_probe):
    credentials, ids, cases, _ = synthetic_cases
    case_probe.update(ids.values())
    async with _client() as client:
        tokens = {
            key: _auth(await _login(client, value[1], value[2]))
            for key, value in credentials.items()
        }
        for key, expected in (
            ("owner", {cases["owned"].id, cases["second"].id}),
            ("other", {cases["foreign"].id}),
            ("subject", set()),
        ):
            response = await client.get(CASES, headers=tokens[key])
            assert response.status_code == 200
            assert response.headers["cache-control"] == "no-store"
            listing = response.json()
            assert listing["total"] == len(expected)
            assert {UUID(row["id"]) for row in listing["items"]} == expected
            assert PRIVATE_DETAIL not in response.text and PRIVATE_NOTE not in response.text
            for row in listing["items"]:
                assert row["details_plain"] is None and row["resolution_notes"] is None

        pages = [
            await client.get(CASES, headers=tokens["owner"], params={"limit": 1, "offset": offset})
            for offset in (0, 1, 2)
        ]
        assert [len(page.json()["items"]) for page in pages] == [1, 1, 0]
        assert {UUID(page.json()["items"][0]["id"]) for page in pages[:2]} == {
            cases["owned"].id,
            cases["second"].id,
        }
        for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
            assert (
                await client.get(CASES, headers=tokens["owner"], params=params)
            ).status_code == 422

        for key, label in (
            ("owner", "foreign"),
            ("owner", "self_subject"),
            ("owner", "orphan"),
            ("other", "owned"),
            ("subject", "owned"),
            ("subject", "subject_opener"),
        ):
            for method, suffix, body in (
                ("GET", "", None),
                (
                    "POST",
                    "/close",
                    {
                        "status": "closed",
                        "expected_state_sha256": "0" * 64,
                    },
                ),
            ):
                response = await client.request(
                    method, f"{CASES}/{cases[label].id}{suffix}", json=body, headers=tokens[key]
                )
                assert response.status_code == 404
                assert PRIVATE_DETAIL not in response.text and PRIVATE_NOTE not in response.text
                assert response.headers["cache-control"] == "no-store"
        missing = await client.get(f"{CASES}/{uuid4()}", headers=tokens["owner"])
        concealed = await client.get(f"{CASES}/{cases['foreign'].id}", headers=tokens["owner"])
        assert missing.json() == concealed.json()
        # Employee association is re-evaluated, rather than frozen at case creation.
        async with AsyncSessionLocal() as session:
            previous = await session.get(HrEmployee, cases["self_subject"].employee_id)
            previous.user_id = None
            await session.flush()  # Preserve the one-current-employee-per-account constraint.
            employee = await session.get(HrEmployee, cases["owned"].employee_id)
            employee.user_id = ids["owner"]
            await session.commit()
        assert (
            await client.get(f"{CASES}/{cases['owned'].id}", headers=tokens["owner"])
        ).status_code == 404


@pytest.mark.asyncio
async def test_cfg15_subject_is_rechecked_under_employee_lock(case_probe):
    actor = User(id=uuid4(), role="hr_manager", is_active=True)
    case_probe.add(actor.id)
    case = HrCase(id=uuid4(), employee_id=uuid4(), opened_by_id=actor.id)
    session = AsyncMock(spec=AsyncSession)
    session.scalar.side_effect = [case, HrEmployee(id=case.employee_id, user_id=actor.id)]
    with pytest.raises(AppException) as denied:
        await HrWorkforceService(session).get_hr_case(case.id, actor)
    assert denied.value.status_code == 404
    session.commit.assert_not_awaited()
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_cfg15_existing_updates_encrypt_notes_reject_stale_and_preserve_closed(
    synthetic_cases, case_probe, caplog, capsys
):
    credentials, ids, cases, _ = synthetic_cases
    case_probe.add(ids["owner"])
    async with _client() as client:
        owner = _auth(await _login(client, *credentials["owner"][1:]))
        # Being linked as subject is forbidden even for the synthetic capability holder.
        payload = {
            "case_code": f"SYN-CFG15-{uuid4().hex[:12]}",
            "case_type": "other",
            "employee_id": str(cases["self_subject"].employee_id),
            "title": "Synthetic private title",
            "details": PRIVATE_DETAIL,
        }
        assert (await client.post(CASES, headers=owner, json=payload)).status_code == 403
        payload["employee_id"] = str(cases["owned"].employee_id)
        opened = await client.post(CASES, headers=owner, json=payload)
        assert opened.status_code == 201
        assert opened.headers["cache-control"] == "no-store"
        case_id = UUID(opened.json()["id"])
        path = f"{CASES}/{case_id}"
        detail = await client.get(path, headers=owner)
        assert detail.json()["details_plain"] == PRIVATE_DETAIL
        digest = detail.headers["x-hr-case-review"]
        assert digest == HrCaseResponse.model_validate(detail.json()).reviewed_state_sha256()
        for bad in ({"status": "closed"}, {"status": "closed", "expected_state_sha256": "bad"}):
            assert (await client.post(f"{path}/close", headers=owner, json=bad)).status_code == 422
        updated = await client.post(
            f"{path}/close",
            headers=owner,
            json={
                "status": "investigating",
                "resolution_notes": PRIVATE_NOTE,
                "expected_state_sha256": digest,
            },
        )
        assert updated.status_code == 200
        assert updated.headers["cache-control"] == "no-store"
        stale = await client.post(
            f"{path}/close",
            headers=owner,
            json={
                "status": "closed",
                "expected_state_sha256": digest,
            },
        )
        assert stale.status_code == 409 and stale.json()["error_code"] == "HR_CASE_REVIEW_STALE"
        current = await client.get(path, headers=owner)
        assert current.json()["resolution_notes"] == PRIVATE_NOTE
        closed = await asyncio.gather(
            *[
                client.post(
                    f"{path}/close",
                    headers=owner,
                    json={
                        "status": "closed",
                        "expected_state_sha256": current.headers["x-hr-case-review"],
                    },
                )
                for _ in range(2)
            ]
        )
        assert sorted(response.status_code for response in closed) == [200, 409]
        retained = await client.get(path, headers=owner)
        assert retained.json()["resolution_notes"] == PRIVATE_NOTE
        replay = await client.post(
            f"{path}/close",
            headers=owner,
            json={
                "status": "investigating",
                "resolution_notes": "Synthetic overwritten note",
                "expected_state_sha256": retained.headers["x-hr-case-review"],
            },
        )
        assert replay.status_code == 409 and replay.json()["error_code"] == "HR_CASE_CLOSED"
        assert (await client.get(path, headers=owner)).json() == retained.json()
    async with AsyncSessionLocal() as session:
        saved = await session.get(HrCase, case_id)
        assert saved.status == "closed" and saved.closed_by_id == ids["owner"]
        assert saved.closed_at is not None
        assert PRIVATE_DETAIL not in saved.details_encrypted
        assert saved.resolution_notes.startswith("hr-case-fernet-v1:")
        assert PRIVATE_NOTE not in saved.resolution_notes
        events = list(
            await session.scalars(
                select(ActivityLog).where(
                    ActivityLog.entity_type == "hr_cases",
                    ActivityLog.entity_id == case_id,
                )
            )
        )
        assert sum(event.action == "hr.case.closed" for event in events) == 1
        assert sum(event.action == "hr.case.opened" for event in events) == 1
        assert sum(event.action == "hr.case.investigating" for event in events) == 1
        audit = repr(
            [
                (event.old_values, event.new_values, event.comments, event.context_payload)
                for event in events
            ]
        )
        assert PRIVATE_DETAIL not in audit and PRIVATE_NOTE not in audit
    captured = capsys.readouterr()
    logs = caplog.text + captured.out + captured.err
    assert PRIVATE_DETAIL not in logs and PRIVATE_NOTE not in logs


@pytest.mark.parametrize("key_state", ("missing", "wrong"))
@pytest.mark.asyncio
async def test_cfg15_unavailable_decryption_never_leaks_content(
    synthetic_cases, case_probe, monkeypatch, key_state
):
    credentials, ids, cases, _ = synthetic_cases
    case_probe.add(ids["owner"])
    monkeypatch.setenv(
        "HR_ENCRYPTION_KEY", "" if key_state == "missing" else Fernet.generate_key().decode()
    )
    get_settings.cache_clear()
    async with _client() as client:
        owner = _auth(await _login(client, *credentials["owner"][1:]))
        listed = await client.get(CASES, headers=owner)
        assert listed.status_code == 200 and listed.json()["total"] == 2
        response = await client.get(f"{CASES}/{cases['owned'].id}", headers=owner)
        assert response.status_code == 503
        assert response.json()["error_code"] == (
            "HR_ENCRYPTION_UNAVAILABLE" if key_state == "missing" else "HR_DECRYPTION_FAILED"
        )
        assert response.headers["cache-control"] == "no-store"
        assert PRIVATE_DETAIL not in response.text and PRIVATE_NOTE not in response.text


@pytest.mark.asyncio
async def test_cfg15_case_capability_does_not_open_disciplinary_vault(
    synthetic_cases, case_probe, monkeypatch
):
    credentials, ids, _, document_id = synthetic_cases
    case_probe.add(ids["owner"])
    storage = AsyncMock(side_effect=AssertionError("Disciplinary evidence must not reach storage"))
    monkeypatch.setattr("app.services.storage_service.stat_verified_object", storage)
    async with _client() as client:
        owner = _auth(await _login(client, *credentials["owner"][1:]))
        for suffix in (
            "", "/download", "/download?version_number=1",
            "/download/content", "/download/content?version_number=1",
        ):
            response = await client.get(
                f"/api/v1/hr/documents/{document_id}{suffix}", headers=owner
            )
            assert response.status_code == 404
            assert "Synthetic disciplinary evidence" not in response.text
            assert response.headers["cache-control"] == "no-store"
    storage.assert_not_awaited()


@pytest.mark.asyncio
async def test_cfg15_cli_denial_and_private_read_projection(
    synthetic_cases, case_probe, monkeypatch, tmp_path: Path
):
    credentials, ids, cases, _ = synthetic_cases
    monkeypatch.setenv("GARRISON_API_BASE_URL", "http://127.0.0.1:8425")
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)
    async with _client() as api:
        token = await _login(api, *credentials["owner"][1:])
        monkeypatch.setenv("GARRISON_ACCESS_TOKEN", token)
        loop = asyncio.get_running_loop()

        async def send(request):
            assert request.method == "GET"
            return await api.request(
                request.method, request.url.raw_path.decode(), headers=request.headers
            )

        def transport(request):
            result = asyncio.run_coroutine_threadsafe(send(request), loop).result(timeout=10)
            return httpx.Response(
                result.status_code, headers=result.headers, content=result.content
            )

        async def invoke(*args, expected=0):
            stdout, stderr = io.StringIO(), io.StringIO()
            status_code = await asyncio.to_thread(
                garrisonctl.run,
                ["hr", "cases", *args, "--json"],
                transport=httpx.MockTransport(transport),
                stdout=stdout,
                stderr=stderr,
            )
            output = stdout.getvalue() + stderr.getvalue()
            assert status_code == expected, output
            for secret in (
                PRIVATE_DETAIL,
                PRIVATE_NOTE,
                cases["owned"].title,
                cases["owned"].case_code,
                str(cases["owned"].employee_id),
            ):
                assert secret not in output
            return json.loads(stdout.getvalue())

        await invoke("list", expected=AUTH)
        case_probe.add(ids["owner"])
        listing = (await invoke("list"))["data"]
        assert listing["total"] == 2
        review = tmp_path / "synthetic-case.json"
        await invoke("show", "--case-id", str(cases["owned"].id), "--output", str(review))
        assert stat.S_IMODE(review.stat().st_mode) == 0o600
        content = review.read_bytes()
        assert json.loads(content)["details_plain"] == PRIVATE_DETAIL
        assert json.loads(content)["resolution_notes"] == PRIVATE_NOTE
        await invoke("show", "--case-id", str(cases["foreign"].id), expected=CONFLICT)
        await invoke(
            "show", "--case-id", str(cases["owned"].id), "--output", str(review), expected=2
        )
        assert review.read_bytes() == content
