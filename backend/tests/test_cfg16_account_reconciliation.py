"""CFG-16 uses synthetic CLI transports; it never reconciles application records."""

import io
import json
import socket
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from scripts import garrisonctl
from scripts.garrisonctl_common import AUTH, CONFLICT, RECONCILIATION, VALIDATION


@pytest.fixture(autouse=True)
def synthetic_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://cfg16.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-cfg16-token")
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)

    def deny_connection(*_args, **_kwargs):
        pytest.fail("CFG-16 fixtures must not open network connections")

    monkeypatch.setattr(socket.socket, "connect", deny_connection)
    monkeypatch.setattr(socket.socket, "connect_ex", deny_connection)


def invoke(arguments, handler):
    stdout, stderr = io.StringIO(), io.StringIO()
    code = garrisonctl.run(
        [*arguments, "--json"],
        transport=httpx.MockTransport(handler),
        stdout=stdout,
        stderr=stderr,
    )
    assert not stderr.getvalue()
    return code, json.loads(stdout.getvalue())


def test_cfg16_located_review_interfaces_have_no_apply_mode() -> None:
    def no_request(_request):
        pytest.fail("Capability discovery must be local")

    code, result = invoke(["capabilities"], no_request)
    assert code == 0
    entries = {row["command"]: row for row in result["data"]["commands"]}
    for command in (
        "auth whoami",
        "roles list",
        "roles permissions",
        "users list",
        "users show",
        "projects list",
        "projects show",
        "projects members list",
        "finance reconcile",
        "hr employees manager-account-review",
    ):
        assert entries[command]["mutates"] is False
        assert entries[command]["supports_preview"] is False


@pytest.mark.parametrize(
    "case",
    (
        "match",
        "role",
        "inactive",
        "active_type",
        "missing",
        "unexpected",
        "membership",
        "duplicate_users",
        "duplicate_members",
    ),
)
def test_cfg16_reconciliation_checks_accounts_and_members_without_private_fields(
    tmp_path: Path,
    case: str,
) -> None:
    user, project, other = (str(uuid4()) for _ in range(3))
    controls = {
        "users": {user: {"role": "quantity_surveyor", "is_active": True}},
        "members": {user: {"role_in_project": "Synthetic QS"}},
    }
    path = tmp_path / "synthetic-controls.json"
    path.write_text(json.dumps(controls))
    users = [
        {
            "id": user,
            "role": "quantity_surveyor",
            "is_active": True,
            "full_name": "CFG16 private fixture name",
            "email": "cfg16-private@example.invalid",
        }
    ]
    members = [{"user_id": user, "role_in_project": "Synthetic QS"}]
    if case == "role":
        users[0]["role"] = "site_supervisor"
    elif case == "inactive":
        users[0]["is_active"] = False
    elif case == "active_type":
        users[0]["is_active"] = "true"
    elif case == "missing":
        users.clear()
    elif case == "unexpected":
        users.append({"id": other, "role": "site_supervisor", "is_active": True})
    elif case == "membership":
        members[0]["role_in_project"] = "Different synthetic duty"
    elif case == "duplicate_users":
        users.append(dict(users[0]))
    elif case == "duplicate_members":
        members.append(dict(members[0]))
    calls = []

    def handler(request):
        assert request.method == "GET"
        assert request.url.host == "cfg16.example.invalid"
        calls.append(request.url.path)
        if request.url.path == "/api/v1/users":
            assert dict(request.url.params) == {"offset": "0", "limit": "200"}
            return httpx.Response(200, json={"items": users, "total": len(users)})
        assert request.url.path == f"/api/v1/projects/{project}/members"
        return httpx.Response(200, json=members)

    code, result = invoke(
        [
            "finance",
            "reconcile",
            "--expected-file",
            str(path),
            "--project-id",
            project,
        ],
        handler,
    )
    assert result["changed"] is False
    serialized = json.dumps(result)
    assert "CFG16 private fixture name" not in serialized
    assert "cfg16-private@example.invalid" not in serialized
    if case.startswith("duplicate_"):
        assert code == CONFLICT
    elif case == "match":
        assert code == 0
        for dataset in ("users", "members"):
            assert result["data"][dataset] == {
                "matched": [user],
                "missing": [],
                "mismatched": [],
                "unexpected": [],
            }
    else:
        assert code == RECONCILIATION
        dataset = "members" if case == "membership" else "users"
        report = result["data"][dataset]
        if case == "missing":
            assert report["missing"] == [user]
        elif case == "unexpected":
            assert report["unexpected"] == [other]
        else:
            field = {
                "role": "role",
                "inactive": "is_active",
                "active_type": "is_active",
                "membership": "role_in_project",
            }[case]
            assert report["mismatched"][0]["id"] == user
            assert [row["field"] for row in report["mismatched"][0]["fields"]] == [field]
    assert len(calls) == (1 if case == "duplicate_users" else 2)


@pytest.mark.parametrize(
    "case",
    (
        "duplicate_control",
        "employee_dataset",
        "operator_dataset",
        "member_without_project",
        "apply_mode",
    ),
)
def test_cfg16_invalid_controls_fail_before_reading_any_account(tmp_path: Path, case: str) -> None:
    user = str(uuid4())
    path = tmp_path / "synthetic-controls.json"
    arguments = ["finance", "reconcile", "--expected-file", str(path)]
    if case == "duplicate_control":
        key = json.dumps(user)
        path.write_text(
            '{"users": {' + key + ': {"is_active": true}, ' + key + ': {"is_active": false}}}'
        )
    elif case == "member_without_project":
        path.write_text(json.dumps({"members": {user: {"role_in_project": "Synthetic"}}}))
    elif case == "apply_mode":
        path.write_text(json.dumps({"users": {user: {"is_active": True}}}))
        arguments.append("--apply")
    else:
        dataset = "employees" if case == "employee_dataset" else "operators"
        path.write_text(json.dumps({dataset: {user: {"is_active": True}}}))

    def no_request(_request):
        pytest.fail("Invalid controls must not read a directory or infer a mapping")

    code, result = invoke(arguments, no_request)
    assert code == VALIDATION and result["changed"] is False


@pytest.mark.parametrize("case", ("unique", "missing", "duplicate", "different_email"))
def test_cfg16_email_lookup_needs_one_exact_identity(case: str) -> None:
    user = str(uuid4())
    email = "synthetic-cfg16@example.invalid"
    account = {"id": user, "email": email, "role": "quantity_surveyor", "is_active": True}
    rows = [dict(account)]
    if case == "missing":
        rows.clear()
    elif case == "duplicate":
        rows.append({**account, "id": str(uuid4())})
    elif case == "different_email":
        rows[0]["email"] = "other-synthetic@example.invalid"
    calls = []

    def handler(request):
        assert request.method == "GET"
        calls.append(request.url.path)
        if request.url.path == "/api/v1/users":
            assert dict(request.url.params) == {"email": email, "limit": "2"}
            return httpx.Response(200, json={"items": rows, "total": len(rows)})
        assert case == "unique" and request.url.path == f"/api/v1/users/{user}"
        return httpx.Response(200, json=account)

    code, result = invoke(["users", "show", "--email", email], handler)
    assert result["changed"] is False
    assert code == (0 if case == "unique" else CONFLICT)
    assert len(calls) == (2 if case == "unique" else 1)


@pytest.mark.parametrize(
    "operation,changed",
    (
        ("role", "actor"),
        ("role", "state"),
        ("employee", "actor"),
        ("project", "actor"),
        ("project", "state"),
    ),
)
def test_cfg16_handoff_plans_reject_changed_actor_or_state_before_writes(
    operation: str,
    changed: str,
) -> None:
    actor, user, employee, project = (str(uuid4()) for _ in range(4))
    account = {
        "id": user,
        "is_active": True,
        "role": "quantity_surveyor",
        "updated_at": "2026-11-28T00:00:00Z",
    }
    detail = {"id": project, "revision": 1, "members": []}

    def handler(request):
        assert request.method == "GET", "A stale synthetic plan must not attempt a write"
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(
                200,
                json={
                    "id": actor,
                    "permissions": ["users:manage", "projects:manage"],
                },
            )
        if request.url.path == "/api/v1/users/roles":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "role": "site_supervisor",
                            "assignable": True,
                            "permissions": [],
                        }
                    ]
                },
            )
        if request.url.path == f"/api/v1/users/{user}":
            return httpx.Response(200, json=account)
        assert request.url.path == f"/api/v1/projects/{project}"
        return httpx.Response(200, json=detail)

    if operation == "role":
        arguments = ["users", "set-role", "--user-id", user, "--role", "site_supervisor"]
    elif operation == "employee":
        arguments = [
            "hr",
            "employees",
            "link-account",
            "--employee-id",
            employee,
            "--user-id",
            user,
        ]
    else:
        arguments = [
            "projects",
            "members",
            "assign",
            "--project-id",
            project,
            "--user-id",
            user,
            "--role-in-project",
            "Synthetic duty",
        ]
    code, preview = invoke([*arguments, "--dry-run"], handler)
    assert code == 0 and preview["changed"] is False
    assert preview["data"]["actor_id"] == actor
    if changed == "actor":
        actor = str(uuid4())
    elif operation == "role":
        account["updated_at"] = "2026-11-28T00:00:01Z"
    else:
        detail["revision"] = 2
    code, result = invoke(
        [
            *arguments,
            "--apply",
            "--expect",
            preview["data"]["plan_sha256"],
        ],
        handler,
    )
    assert code == CONFLICT and result["changed"] is False


@pytest.mark.parametrize(
    "permission", ("platform:access", "operator.manage", "company.access.assign")
)
def test_cfg16_technical_capabilities_do_not_authorize_business_cli_handoffs(
    permission: str,
) -> None:
    actor, user = str(uuid4()), str(uuid4())

    def handler(request):
        assert request.method == "GET" and request.url.path == "/api/v1/auth/me"
        return httpx.Response(200, json={"id": actor, "permissions": [permission]})

    code, result = invoke(
        [
            "users",
            "set-role",
            "--user-id",
            user,
            "--role",
            "site_supervisor",
            "--dry-run",
        ],
        handler,
    )
    assert code == AUTH and result["changed"] is False
