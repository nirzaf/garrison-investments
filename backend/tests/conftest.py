"""Keep CI shards isolated and check the HTTP evidence cited by the RBAC manifest."""

import json
from collections import Counter, defaultdict
from collections.abc import Generator
from copy import copy
from functools import cache
from pathlib import Path
from re import Pattern
from typing import Any

import httpx
import pytest
from starlette.routing import compile_path
from starlette.types import Receive, Scope, Send

# Twelve longest modules in the combined JUnit reports for CI run 46915950047.
# Durations include fixture setup and teardown, rounded to the nearest 100 ms.
SLOW_MODULE_MS = {
    "tests/test_so05_approval_entrypoint.py": 390_000,
    "tests/test_support_business_actions.py": 94_000,
    "tests/test_rbac_operation_parity.py": 68_700,
    "tests/test_hr.py": 61_100,
    "tests/test_capture_recovery_wrapper.py": 58_000,
    "tests/test_inventory.py": 51_600,
    "tests/test_daily_reports.py": 49_000,
    "tests/test_hr_scheduled_leave_accrual.py": 43_800,
    "tests/test_so03_attendance_locks.py": 43_100,
    "tests/test_garrisonctl.py": 32_400,
    "tests/test_authorization_matrix.py": 31_400,
    "tests/test_projects.py": 31_100,
}


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--garrison-shard",
        type=int,
        choices=(1, 2),
        help="Run one of two CI shards. Each needs its own database, Redis and S3 services.",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    shard = config.getoption("--garrison-shard")
    if shard is None:
        return

    # Keep each module together and preserve its collected order. Use case
    # counts for modules without a measured runtime.
    sizes = Counter(item.path.relative_to(config.rootpath) for item in items)
    costs = {path: SLOW_MODULE_MS.get(path.as_posix(), count * 50) for path, count in sizes.items()}
    assignments: dict[Path, int] = {}
    totals = [0, 0]
    for path, cost in sorted(costs.items(), key=lambda module: (-module[1], module[0])):
        slot = 0 if totals[0] <= totals[1] else 1
        assignments[path] = slot + 1
        totals[slot] += cost

    selected: list[pytest.Item] = []
    deselected: list[pytest.Item] = []
    for item in items:
        path = item.path.relative_to(config.rootpath)
        (selected if assignments[path] == shard else deselected).append(item)
    if not selected:
        raise pytest.UsageError(f"CI shard {shard} did not select any tests")
    config.hook.pytest_deselected(items=deselected)
    items[:] = selected


@cache
def _reviewed_http_cases() -> tuple[
    dict[str, list[dict[str, Any]]],
    dict[str, str],
    dict[str, list[tuple[Pattern[str], str]]],
]:
    manifest = json.loads(Path(__file__).with_name("rbac_operation_cases.json").read_text())
    expectations: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in manifest["cases"]:
        if case.get("trace_http"):
            expectations[case["test"]].append(case)
    registered = {
        operation: entry["handler"] for operation, entry in manifest["inventory"]["http"].items()
    }
    templates: dict[str, list[tuple[Pattern[str], str]]] = defaultdict(list)
    for operation in sorted(registered, key=lambda entry: (entry.count("{"), -len(entry), entry)):
        method, path = operation.split(" ", 1)
        if "{" in path:
            templates[method].append((compile_path(path)[0], operation))
    return expectations, registered, templates


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, Any, Any]:
    expectations, registered, templates = _reviewed_http_cases()
    expected = expectations.get(item.nodeid, [])
    base_node = item.nodeid.partition("[")[0]
    if base_node != item.nodeid:
        expected = expected + expectations.get(base_node, [])
    if not expected:
        return (yield)

    requested = {operation for case in expected for operation in case["operations"]}
    exact = {
        operation for case in expected if "scenario" in case for operation in case["operations"]
    }
    observed: dict[str, set[int]] = defaultdict(set)
    routed: dict[str, set[tuple[int, str | None]]] = defaultdict(set)
    send = httpx.ASGITransport.handle_async_request

    async def observe(transport: httpx.ASGITransport, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        operation = f"{request.method} {path}"
        if operation not in registered:
            operation = next(
                (
                    entry
                    for pattern, entry in templates.get(request.method, ())
                    if pattern.fullmatch(path)
                ),
                "",
            )
        if operation not in exact:
            response = await send(transport, request)
        else:
            dispatched: Scope = {}

            async def capture_route(scope: Scope, receive: Receive, emit: Send) -> None:
                # Keep the request's scope so the gateway's actual route and
                # endpoint can be checked after dispatch, including on errors.
                nonlocal dispatched
                dispatched = scope
                await transport.app(scope, receive, emit)

            traced = copy(transport)
            traced.app = capture_route
            response = await send(traced, request)
            route = dispatched.get("route")
            endpoint = dispatched.get("endpoint")
            handler = f"{getattr(endpoint, '__module__', '')}.{getattr(endpoint, '__name__', '')}"
            effective = dispatched.get("fastapi", {}).get("effective_route_context")
            route_path = getattr(effective or route, "path_format", None)
            if (
                operation.partition(" ")[2] == route_path
                and handler == registered[operation]
                and request.method in (getattr(route, "methods", None) or ())
            ):
                error = None
                if response.is_error and "application/json" in response.headers.get(
                    "content-type", ""
                ):
                    await response.aread()
                    payload = response.json()
                    if isinstance(payload, dict) and isinstance(payload.get("error_code"), str):
                        error = payload["error_code"]
                routed[operation].add((response.status_code, error))
        if operation in requested:
            observed[operation].add(response.status_code)
        return response

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(httpx.ASGITransport, "handle_async_request", observe)
        result = yield
    for case in expected:
        for operation in case["operations"]:
            statuses = set(case.get("status_codes", {}).get(operation, []))
            if "scenario" in case:
                errors = case["scenario"]["error_codes"].get(operation, {})
                outcomes = {(status, errors.get(str(status))) for status in statuses}
                actual = routed.get(operation, set())
                assert actual == outcomes, (
                    f"RBAC scenario {case['id']} {operation}: "
                    f"expected {outcomes}, observed {actual}"
                )
            else:
                assert operation in observed and statuses <= observed[operation], (
                    f"RBAC case {case['id']} missing declared HTTP evidence for {operation}: "
                    f"expected {statuses}, observed {observed.get(operation, set())}"
                )
    return result
