import io
import json
from typing import Any
from uuid import uuid4

import httpx
import pytest

from scripts import garrisonctl


def test_leave_cli_uses_single_request_and_verifies_persisted_reversal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-token")
    monkeypatch.delenv("GARRISON_ENVIRONMENT", raising=False)
    operator, leave = (str(uuid4()) for _ in range(2))
    path = f"/api/v1/hr/leave/requests/{leave}/decision"
    row: dict[str, Any] = {
        "id": leave, "status": "approved", "record_revision": 3,
        "manager_recommendation": None, "decided_by_id": operator,
        "approval_route": "supervisor", "route_status": "final", "allowed_actions": ["cancel"],
    }
    private_notes = "Synthetic private absence notes"
    writes = []

    def request_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(
                200, json={"id": operator, "permissions": ["hr:leave:approve"]}
            )
        assert request.url.path == path
        if request.method == "GET":
            return httpx.Response(200, json=row)
        assert request.method == "POST"
        payload = json.loads(request.content)
        assert payload == {
            "decision": "cancelled", "expected_revision": row["record_revision"],
            "notes": private_notes,
        }
        writes.append(payload)
        row.update(status="cancelled", record_revision=row["record_revision"] + 1)
        return httpx.Response(200, json={**row, "decision_notes": private_notes})

    def invoke(*options: str) -> tuple[int, dict]:
        stdout, stderr = io.StringIO(), io.StringIO()
        code = garrisonctl.run(
            [
                "hr", "leave", "requests", "decide", "--leave-request-id", leave,
                "--decision", "cancelled", "--notes", private_notes, *options, "--json",
            ],
            transport=httpx.MockTransport(request_handler),
            stdout=stdout,
            stderr=stderr,
        )
        assert private_notes not in stdout.getvalue() + stderr.getvalue()
        return code, json.loads(stdout.getvalue())

    code, preview = invoke("--dry-run")
    assert code == 0 and not writes
    assert preview["data"]["approval_route"] == "supervisor"
    assert preview["data"]["allowed_actions"] == ["cancel"]
    assert "manager_recommendation" not in preview["data"]
    row["record_revision"] += 1
    assert invoke("--apply", "--expect", preview["data"]["plan_sha256"])[0] == 4
    assert not writes
    code, preview = invoke("--dry-run")
    assert code == 0
    code, result = invoke("--apply", "--expect", preview["data"]["plan_sha256"])
    assert code == 0 and result["changed"]
    assert result["data"]["status"] == row["status"]
    assert result["data"]["decided_by_id"] == operator
    assert row["status"] == "cancelled" and len(writes) == 1


def test_supervisor_leave_review_cli_uses_current_scoped_revision_without_hr_grant(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-token")
    operator, leave = str(uuid4()), str(uuid4())
    item: dict[str, Any] = {
        "id": leave,
        "employee_name": "Synthetic Worker",
        "start_date": "2026-12-01",
        "end_date": "2026-12-02",
        "chargeable_units": "2.00",
        "is_half_day": False,
        "status": "submitted",
        "record_revision": 1,
        "allowed_actions": ["approve", "reject"],
        "route_status": "pending_supervisor",
    }
    writes: list[dict[str, Any]] = []

    def request_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(200, json={"id": operator, "permissions": []})
        if request.url.path == "/api/v1/hr/me/leave-reviews" and request.method == "GET":
            return httpx.Response(
                200,
                json={"items": [item] if item["status"] == "submitted" else [],
                      "total": int(item["status"] == "submitted"), "offset": 0, "limit": 100},
            )
        assert request.url.path == f"/api/v1/hr/me/leave-reviews/{leave}/decision"
        assert request.method == "POST"
        payload = json.loads(request.content)
        assert payload == {
            "decision": "approved",
            "expected_revision": item["record_revision"],
            "notes": None,
        }
        writes.append(payload)
        item.update(status="approved", record_revision=item["record_revision"] + 1)
        return httpx.Response(
            200,
            json={
                **item,
                "allowed_actions": [],
                "route_status": "final",
                "decided_by_id": operator,
            },
        )

    def invoke(*options: str) -> tuple[int, dict[str, Any]]:
        stdout, stderr = io.StringIO(), io.StringIO()
        code = garrisonctl.run(
            [
                "hr",
                "leave",
                "reviews",
                "decide",
                "--leave-request-id",
                leave,
                "--expected-revision",
                str(item["record_revision"]),
                "--decision",
                "approved",
                *options,
                "--json",
            ],
            transport=httpx.MockTransport(request_handler),
            stdout=stdout,
            stderr=stderr,
        )
        return code, json.loads(stdout.getvalue())

    code, preview = invoke("--dry-run")
    assert code == 0 and preview["outcome"] == "preview" and not writes
    # A stale plan must not decide the newly revised request.
    item["record_revision"] = 2
    stale_code = garrisonctl.run(
        [
            "hr",
            "leave",
            "reviews",
            "decide",
            "--leave-request-id",
            leave,
            "--expected-revision",
            "1",
            "--decision",
            "approved",
            "--apply",
            "--expect",
            preview["data"]["plan_sha256"],
            "--json",
        ],
        transport=httpx.MockTransport(request_handler),
        stdout=io.StringIO(),
        stderr=io.StringIO(),
    )
    assert stale_code == 4 and not writes

    code, current_preview = invoke("--dry-run")
    assert code == 0
    code, result = invoke("--apply", "--expect", current_preview["data"]["plan_sha256"])
    assert code == 0 and result["data"]["status"] == "approved"
    assert result["data"]["record_revision"] == 3
    assert result["data"]["route_status"] == "final"
    assert len(writes) == 1


@pytest.mark.parametrize("readback_case", [
    "ok", "mismatch", "missing", "duplicate", "foreign_employee", "foreign_year", "unavailable",
    "wrong_actor", "wrong_digest", "partial_receipt",
])
def test_leave_baseline_cli_binds_apply_to_preview_and_reads_back_receipt(
    monkeypatch: pytest.MonkeyPatch, readback_case: str,
) -> None:
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-token")
    monkeypatch.setenv("GARRISON_ENVIRONMENT", "local")
    operator, employee, leave_type = (str(uuid4()) for _ in range(3))
    digest, receipt = "a" * 64, str(uuid4())
    policy = str(uuid4())
    private_reference = "Synthetic private baseline source reference"
    applied = False
    balance_reads = 0

    def request_handler(request: httpx.Request) -> httpx.Response:
        nonlocal applied, balance_reads
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(
                200, json={"id": operator, "permissions": ["hr:leave:approve"]}
            )
        if request.url.path == f"/api/v1/hr/leave/balances/{employee}":
            assert applied and request.method == "GET"
            assert request.url.params["leave_year"] == "2026"
            balance_reads += 1
            if readback_case == "unavailable":
                return httpx.Response(503, json={"detail": "Synthetic readback unavailable"})
            item = {
                "leave_type_id": leave_type, "leave_year": 2026,
                "balance_days": "1.00" if readback_case == "mismatch" else "2.00",
            }
            if readback_case == "foreign_year":
                item["leave_year"] = 2025
            items = [] if readback_case == "missing" else [item]
            if readback_case == "duplicate":
                items.append(item.copy())
            return httpx.Response(200, json={
                "employee_id": str(uuid4()) if readback_case == "foreign_employee" else employee,
                "items": items,
            })
        if request.url.path == "/api/v1/hr/leave/entitlement-baseline/preview":
            return httpx.Response(
                200,
                json={
                    "employee_id": employee,
                    "leave_type_id": leave_type,
                    "year": 2026,
                    "policy_id": policy,
                    "as_of_date": "2026-11-26",
                    "current_balance": "2.00" if applied else "3.00",
                    "verified_balance": "2.00",
                    "adjustment_days": "-1.00",
                    "recognized_due_dates": [],
                    "supporting_reference": private_reference,
                    "digest": None if applied else digest,
                    "receipt_id": receipt if applied else None,
                    **({} if applied and readback_case == "partial_receipt" else {
                        "reviewed_by_id": (
                            str(uuid4()) if readback_case == "wrong_actor" else operator
                        ) if applied else None,
                        "receipt_digest": (
                            "b" * 64 if readback_case == "wrong_digest" else digest
                        ) if applied else None,
                    }),
                },
            )
        assert request.url.path == "/api/v1/hr/leave/entitlement-baseline/apply"
        assert request.method == "POST"
        payload = json.loads(request.content)
        assert payload["expected_digest"] == digest
        applied = True
        return httpx.Response(
            200,
            json={
                "employee_id": employee,
                "leave_type_id": leave_type,
                "year": 2026,
                "policy_id": policy,
                "as_of_date": "2026-11-26",
                "current_balance": "3.00",
                "verified_balance": "2.00",
                "adjustment_days": "-1.00",
                "recognized_due_dates": [],
                "supporting_reference": private_reference,
                "digest": None,
                "receipt_id": receipt,
                "reviewed_by_id": operator,
                "receipt_digest": digest,
            },
        )

    args = [
        "hr",
        "leave",
        "baseline",
        "apply",
        "--employee-id",
        employee,
        "--leave-type-id",
        leave_type,
        "--year",
        "2026",
        "--as-of-date",
        "2026-11-26",
        "--verified-balance",
        "2.00",
        "--supporting-reference",
        private_reference,
    ]

    def invoke(*options: str) -> tuple[int, dict[str, Any]]:
        stdout, stderr = io.StringIO(), io.StringIO()
        code = garrisonctl.run(
            [*args, *options, "--json"],
            transport=httpx.MockTransport(request_handler),
            stdout=stdout,
            stderr=stderr,
        )
        assert private_reference not in stdout.getvalue() + stderr.getvalue()
        return code, json.loads(stdout.getvalue())

    code, preview = invoke("--dry-run")
    assert code == 0 and preview["outcome"] == "preview" and not applied
    assert balance_reads == 0
    code, result = invoke("--apply", "--expect", preview["data"]["plan_sha256"])
    assert applied and balance_reads == 1
    if readback_case == "ok":
        assert code == 0 and result["changed"]
        assert result["data"]["receipt_id"] == receipt
        assert result["data"]["balance_days"] == "2.00"
    else:
        assert code != 0 and result["changed"] is None
        assert result["data"]["verification"] == (
            "unavailable" if readback_case == "unavailable" else "mismatch"
        )


@pytest.mark.parametrize(
    ("command", "route_action", "route_status", "extra", "expected_payload"),
    [
        (
            "fallback",
            "fallback",
            "pending_hr",
            [
                "--reason-code",
                "manager_absent",
                "--reason",
                "Synthetic manager absence",
            ],
            {
                "reason_code": "manager_absent",
                "reason": "Synthetic manager absence",
                "until": None,
            },
        ),
        (
            "refresh-route",
            "refresh",
            "pending_supervisor",
            [],
            {},
        ),
    ],
)
def test_leave_route_cli_requires_preview_and_reads_back_current_revision(
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    route_action: str,
    route_status: str,
    extra: list[str],
    expected_payload: dict[str, Any],
) -> None:
    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-token")
    monkeypatch.setenv("GARRISON_ENVIRONMENT", "local")
    operator, leave = str(uuid4()), str(uuid4())
    revision = 4
    decision_state: dict[str, Any] = {
        "id": leave,
        "status": "submitted",
        "record_revision": revision,
        "route_status": "pending_supervisor",
        "approval_route": "supervisor",
        "decided_by_id": None,
        "manager_recommendation": "support",
        "allowed_actions": ["route_to_hr_fallback", "refresh_route"],
    }
    writes: list[dict[str, Any]] = []
    endpoint_action = "fallback" if route_action == "fallback" else "route-refresh"
    expected_route = f"/api/v1/hr/leave/requests/{leave}/{endpoint_action}"

    def request_handler(request: httpx.Request) -> httpx.Response:
        nonlocal decision_state
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(
                200,
                json={"id": operator, "permissions": ["hr:leave:approve"]},
            )
        if request.method == "GET":
            assert request.url.path == f"/api/v1/hr/leave/requests/{leave}/decision"
            return httpx.Response(200, json=decision_state)
        assert request.method == "POST"
        assert request.url.path == expected_route
        payload = json.loads(request.content)
        assert payload["expected_revision"] == revision
        assert {key: payload.get(key) for key in expected_payload} == expected_payload
        writes.append(payload)
        decision_state = {
            **decision_state,
            "record_revision": revision + 1,
            "route_status": route_status,
            "approval_route": "hr_fallback" if route_action == "fallback" else "supervisor",
            "allowed_actions": ["approve", "reject", "refresh_route"],
            "fallback_reason_code": "manager_absent" if route_action == "fallback" else None,
            "fallback_recorded_by_id": operator if route_action == "fallback" else None,
        }
        return httpx.Response(200, json=decision_state)

    args = [
        "hr",
        "leave",
        "requests",
        command,
        "--leave-request-id",
        leave,
        "--expected-revision",
        str(revision),
        *extra,
    ]

    def invoke(*options: str) -> tuple[int, dict[str, Any]]:
        stdout, stderr = io.StringIO(), io.StringIO()
        code = garrisonctl.run(
            [*args, *options, "--json"],
            transport=httpx.MockTransport(request_handler),
            stdout=stdout,
            stderr=stderr,
        )
        return code, json.loads(stdout.getvalue())

    code, preview = invoke("--dry-run")
    assert code == 0 and preview["outcome"] == "preview" and not writes
    code, result = invoke("--apply", "--expect", preview["data"]["plan_sha256"])
    assert code == 0 and result["changed"]
    assert result["data"]["record_revision"] == revision + 1
    assert result["data"]["route_status"] == route_status
    assert len(writes) == 1


@pytest.fixture
def review_cli(monkeypatch: pytest.MonkeyPatch):
    """Synthetic HTTP only; no business grant or dependency is overridden."""
    from types import SimpleNamespace

    monkeypatch.setenv("GARRISON_API_BASE_URL", "https://portal.example.invalid")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-token")
    monkeypatch.setenv("GARRISON_ENVIRONMENT", "local")
    state = SimpleNamespace(
        actor=str(uuid4()), leave=str(uuid4()), writes=[], readbacks=0, response_case="ok",
        permissions=["hr:leave:approve"], decision="approved",
    )
    state.row = {
        "id": state.leave, "employee_name": "Synthetic Worker", "start_date": "2026-12-01",
        "end_date": "2026-12-02", "chargeable_units": "2.00", "is_half_day": False,
        "status": "submitted", "record_revision": 1, "manager_recommendation": None,
        "decided_by_id": None, "approval_route": "supervisor",
        "route_status": "pending_supervisor",
        "allowed_actions": ["approve", "reject", "route_to_hr_fallback", "refresh_route"],
    }

    def transport(request):
        if request.url.path == "/api/v1/auth/me":
            return httpx.Response(200, json={"id": state.actor, "permissions": state.permissions})
        if request.method == "GET":
            if request.url.path == "/api/v1/hr/me/leave-reviews":
                if state.writes:
                    state.readbacks += 1
                    if state.response_case == "unavailable":
                        return httpx.Response(503)
                items = [state.row] if not state.writes or state.response_case == "pending" else []
                return httpx.Response(200, json={
                    "items": items, "total": len(items), "offset": 0, "limit": 100,
                })
            assert request.url.path.endswith(f"/{state.leave}/decision")
            row = dict(state.row)
            if state.writes:
                state.readbacks += 1
                if state.response_case == "wrong_actions":
                    row["allowed_actions"] = ["refresh_route"]
                if state.response_case == "wrong_actor":
                    row["fallback_recorded_by_id"] = str(uuid4())
            return httpx.Response(200, json=row)
        assert request.method == "POST"
        payload = json.loads(request.content)
        state.writes.append(payload)
        if request.url.path.endswith("/decision"):
            state.row.update(
                status=state.decision, record_revision=2, route_status="final",
                allowed_actions=[], decided_by_id=state.actor,
            )
        else:
            state.row.update(
                record_revision=2, approval_route="hr_fallback", route_status="pending_hr",
                allowed_actions=["refresh_route", "approve", "reject"],
                fallback_reason_code="manager_absent", fallback_recorded_by_id=state.actor,
                fallback_until=None,
            )
        response = dict(state.row)
        if state.response_case == "partial":
            response.pop("allowed_actions")
        if state.response_case == "wrong_actor" and "/me/" in request.url.path:
            response["decided_by_id"] = str(uuid4())
        return httpx.Response(200, json=response)

    def invoke(command="reviews", action="decide", *options):
        args = ["hr", "leave", command, action, "--leave-request-id", state.leave]
        if command == "reviews" or action != "decide":
            args += ["--expected-revision", "1"]
        if action == "decide":
            args += ["--decision", state.decision]
        if action == "fallback":
            args += ["--reason-code", "manager_absent", "--reason", "Private synthetic reason"]
        stdout, stderr = io.StringIO(), io.StringIO()
        code = garrisonctl.run(
            [*args, *options, "--json"], transport=httpx.MockTransport(transport),
            stdout=stdout, stderr=stderr,
        )
        assert "Private synthetic reason" not in stdout.getvalue() + stderr.getvalue()
        return code, json.loads(stdout.getvalue())

    state.invoke = invoke
    return state


@pytest.mark.parametrize("action", ["decide", "fallback", "refresh-route"])
@pytest.mark.parametrize("change", ["actor", "actions", "revision", "route", "payload"])
def test_leave_cli_refuses_changed_actor_plan_or_target_before_write(review_cli, action, change):
    state = review_cli
    family = "reviews" if action == "decide" else "requests"
    code, preview = state.invoke(family, action, "--dry-run")
    assert code == 0 and not state.writes
    if change == "actor":
        state.actor = str(uuid4())
    elif change == "actions":
        state.row["allowed_actions"] = []
    elif change == "revision":
        state.row["record_revision"] = 2
    elif change == "route":
        state.row["approval_route"] = "hr_fallback"
        state.row["route_status"] = "pending_hr"
    else:
        state.row["chargeable_units"] = "3.00"
    code, _ = state.invoke(family, action, "--apply", "--expect", preview["data"]["plan_sha256"])
    assert code == 4 and not state.writes


@pytest.mark.parametrize("case", ["partial", "wrong_actor", "pending", "unavailable", "ok"])
def test_supervisor_cli_checks_committed_actor_and_queue_readback(review_cli, case):
    state = review_cli
    state.permissions = []
    state.response_case = case
    code, preview = state.invoke("reviews", "decide", "--dry-run")
    assert code == 0
    code, result = state.invoke(
        "reviews", "decide", "--apply", "--expect", preview["data"]["plan_sha256"]
    )
    assert len(state.writes) == 1
    if case == "ok":
        assert code == 0 and result["changed"] is True and state.readbacks == 1
        assert result["data"]["decided_by_id"] == state.actor
        assert state.invoke("reviews", "decide", "--apply", "--expect",
                            preview["data"]["plan_sha256"])[0] == 4
        assert len(state.writes) == 1
    else:
        assert code != 0 and result["changed"] is None


@pytest.mark.parametrize("case", ["partial", "wrong_actions", "wrong_actor"])
def test_fallback_cli_does_not_claim_incomplete_or_different_readback(review_cli, case):
    state = review_cli
    state.response_case = case
    code, preview = state.invoke("requests", "fallback", "--dry-run")
    assert code == 0
    code, result = state.invoke(
        "requests", "fallback", "--apply", "--expect", preview["data"]["plan_sha256"]
    )
    assert len(state.writes) == 1
    assert code != 0 and result["changed"] is None


@pytest.mark.parametrize("action", ["decide", "fallback", "refresh-route"])
def test_hr_leave_cli_requires_existing_permission_and_explicit_assent(review_cli, action):
    state = review_cli
    state.permissions = []
    assert state.invoke("requests", action, "--dry-run")[0] == 3
    assert not state.writes
    state.permissions = ["hr:leave:approve"]
    assert state.invoke("requests", action, "--apply")[0] == 2
    assert state.invoke("requests", action)[0] == 2
    assert not state.writes
