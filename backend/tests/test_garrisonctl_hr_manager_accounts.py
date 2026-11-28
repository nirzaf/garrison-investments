"""CFG-07 CLI readback cannot mistake an unrelated revision for an applied mapping."""

import io
import json
from typing import Any
from uuid import uuid4

import httpx
import pytest

from scripts import garrisonctl


@pytest.fixture(autouse=True)
def synthetic_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-cfg07-token")
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)


def invoke(arguments, handler):
    stdout, stderr = io.StringIO(), io.StringIO()
    code = garrisonctl.run(
        [*arguments, "--json"], transport=httpx.MockTransport(handler),
        stdout=stdout, stderr=stderr,
    )
    assert not stderr.getvalue()
    return code, json.loads(stdout.getvalue())


@pytest.mark.parametrize("operation", ["update", "link-account"])
def test_mapping_result_must_match_the_reviewed_target(operation: str) -> None:
    actor, subject, manager, account = (str(uuid4()) for _ in range(4))
    current: dict[str, Any] = {
        "id": subject, "record_revision": 1, "manager_employee_id": None, "user_id": None,
    }
    writes = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(200, json={
                "id": actor, "permissions": ["hr:employees:manage", "users:manage"],
            })
        assert request.url.path in {
            f"/api/v1/hr/employees/{subject}",
            f"/api/v1/hr/employees/{subject}/link-account",
        }
        if request.method != "GET":
            writes.append(json.loads(request.content))
            current["record_revision"] += 1  # An unrelated edit is not the requested mapping.
        return httpx.Response(200, json=current)

    arguments = ["hr", "employees", operation, "--employee-id", subject]
    if operation == "update":
        arguments += ["--expected-revision", "1", "--manager-employee-id", manager]
    else:
        arguments += ["--user-id", account]
    code, preview = invoke([*arguments, "--dry-run"], handler)
    assert code == 0 and not writes
    code, result = invoke(
        [*arguments, "--apply", "--expect", preview["data"]["plan_sha256"]], handler
    )
    assert code == 6, result
    assert result["changed"] is None
    assert result["data"] == {"verification": "mismatch"}
    assert len(writes) == 1


def test_review_command_is_read_only_scoped_and_minimal() -> None:
    actor, subject = str(uuid4()), str(uuid4())
    calls = []
    page = {
        "items": [], "total": 0, "unresolved": 0, "issue_counts": {}, "limit": 1, "offset": 3,
        "unrelated_private_email": "synthetic-private@example.com",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        assert request.method == "GET"
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(200, json={
                "id": actor, "permissions": ["hr:employees:sensitive"],
            })
        assert request.url.path == "/api/v1/hr/manager-account-review"
        assert dict(request.url.params) == {"employee_id": subject, "limit": "1", "offset": "3"}
        return httpx.Response(200, json=page)

    arguments = [
        "hr", "employees", "manager-account-review", "--employee-id", subject,
        "--limit", "1", "--offset", "3",
    ]
    code, result = invoke(arguments, handler)
    assert code == 0 and result["changed"] is False
    assert "unrelated_private_email" not in result["data"]
    assert len(calls) == 2
    # This report has no application mode or write counterpart.
    assert invoke([*arguments, "--apply"], handler)[0] == 2
    assert len(calls) == 2
    code, capabilities = invoke(["capabilities"], handler)
    entry = next(row for row in capabilities["data"]["commands"]
                 if row["command"] == "hr employees manager-account-review")
    assert code == 0 and entry["mutates"] is False and entry["supports_preview"] is False


@pytest.mark.parametrize("permission", ["hr:employees:read", "users:manage", "platform:access"])
def test_review_cli_never_reads_hr_mappings_without_sensitive_permission(permission) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/auth/me"
        return httpx.Response(200, json={"id": str(uuid4()), "permissions": [permission]})

    code, result = invoke(["hr", "employees", "manager-account-review"], handler)
    assert code == 3 and result["changed"] is False


@pytest.mark.parametrize("argument,value", [
    ("--limit", "0"), ("--limit", "101"), ("--offset", "-1"),
])
def test_review_cli_rejects_unbounded_pages(argument, value) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/auth/me"
        return httpx.Response(200, json={
            "id": str(uuid4()), "permissions": ["hr:employees:sensitive"],
        })

    assert invoke(["hr", "employees", "manager-account-review", argument, value], handler)[0] == 2


@pytest.mark.parametrize("operation", ["update", "link-account"])
def test_successful_mapping_preserves_roles_and_independent_read_permissions(operation) -> None:
    actor, subject, manager, account = (str(uuid4()) for _ in range(4))
    current = {"id": subject, "record_revision": 1, "manager_employee_id": None, "user_id": None}
    methods = []

    def handler(request: httpx.Request) -> httpx.Response:
        methods.append(request.method)
        if request.url.path == "/api/v1/auth/me":
            # The director linking an account has no HR directory read permission.
            permission = "users:manage" if operation == "link-account" else "hr:employees:manage"
            return httpx.Response(200, json={"id": actor, "permissions": [permission]})
        if request.method == "GET":
            assert operation == "update"
        elif request.method == "PATCH":
            payload = json.loads(request.content)
            assert payload == {"expected_revision": 1, "manager_employee_id": manager}
            current.update(manager_employee_id=manager, record_revision=2)
        else:
            assert request.method == "POST" and request.url.path.endswith("/link-account")
            assert json.loads(request.content) == {"user_id": account}
            current.update(user_id=account, record_revision=2)
        return httpx.Response(200, json=current)

    arguments = ["hr", "employees", operation, "--employee-id", subject]
    if operation == "update":
        arguments += ["--expected-revision", "1", "--manager-employee-id", manager]
    else:
        arguments += ["--user-id", account]
    code, preview = invoke([*arguments, "--dry-run"], handler)
    assert code == 0
    code, result = invoke(
        [*arguments, "--apply", "--expect", preview["data"]["plan_sha256"]], handler
    )
    assert code == 0 and result["changed"] is True and result["data"] == current
    assert methods.count("PATCH") + methods.count("POST") == 1


@pytest.mark.parametrize("receipt", [[], {}, {"id": "different-synthetic-employee"}])
def test_link_cli_rejects_malformed_or_foreign_receipts(receipt) -> None:
    actor, subject, user = (str(uuid4()) for _ in range(3))

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(200, json={"id": actor, "permissions": ["users:manage"]})
        assert request.method == "POST"
        assert request.url.path == f"/api/v1/hr/employees/{subject}/link-account"
        return httpx.Response(200, json=receipt)

    arguments = ["hr", "employees", "link-account", "--employee-id", subject, "--user-id", user]
    code, preview = invoke([*arguments, "--dry-run"], handler)
    assert code == 0
    code, result = invoke(
        [*arguments, "--apply", "--expect", preview["data"]["plan_sha256"]], handler
    )
    assert code == 6 and result["changed"] is None
