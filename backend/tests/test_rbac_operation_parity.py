"""Snapshot entry points separately from independently reviewed authorization cases."""

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest
from fastapi.dependencies.models import Dependant

from app.config import Settings
from app.database import AsyncSessionLocal, engine
from app.main import create_app
from app.models.auth import AuthSession
from app.tasks.celery_app import celery_app
from app.utils.security import decode_access_token, utc_now
from scripts.garrisonctl import build_parser
from tests.test_session_revocation import create_user, open_session

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("rbac_operation_cases.json")
HTTP_METHODS = {"delete", "get", "head", "options", "patch", "post", "put", "trace"}


def _dependencies(dep: Dependant | None) -> list[str]:
    if dep is None:
        return []
    names = {
        getattr(child.call, "__name__", type(child.call).__name__) for child in dep.dependencies
    }
    for child in dep.dependencies:
        names.update(_dependencies(child))
    return sorted(names)


def _routes(routes: list[Any]) -> Iterator[Any]:
    for route in routes:
        if hasattr(route, "effective_route_contexts"):
            yield from route.effective_route_contexts()
        else:
            yield route


def _cli_commands(parser: argparse.ArgumentParser) -> Iterator[tuple[str, str]]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for child in action.choices.values():
                yield from _cli_commands(child)
    name = parser.get_default("command_name")
    if name:
        yield name, parser.get_default("command_scope")


def registered_operations() -> dict[str, Any]:
    app = create_app()
    http = {}
    for route in _routes(app.routes):
        endpoint = route.endpoint
        path = getattr(route, "path_format", None) or route.path
        for method in route.methods or []:
            operation = f"{method} {path}"
            assert operation not in http, f"Duplicate route {operation}"
            http[operation] = {
                "handler": f"{endpoint.__module__}.{endpoint.__name__}",
                "dependencies": _dependencies(getattr(route, "dependant", None)),
            }
    openapi = sorted(
        f"{method.upper()} {path}"
        for path, methods in app.openapi()["paths"].items()
        for method in methods
        if method in HTTP_METHODS
    )
    celery_app.loader.import_default_modules()
    jobs = sorted(
        name
        for name in celery_app.tasks
        if celery_app.tasks[name].__module__.startswith("app.tasks.")
    )
    ui = (ROOT / "frontend/src/App.tsx").read_text()
    shell = (ROOT / "frontend/src/pages/support/SupportShell.tsx").read_text()
    cockpit = (ROOT / "frontend/src/pages/support/SupportCockpit.tsx").read_text()
    tool_type = re.search(r"export type SupportTool =([^;]+);", cockpit)
    assert tool_type
    return {
        "http": dict(sorted(http.items())),
        "openapi": openapi,
        "business_routes": sorted(re.findall(r'<Route\s+path="([^"]+)"', ui)),
        "technical_sections": sorted(re.findall(r"\{ key: '([a-z]+)', label:", shell)),
        "cli": dict(sorted(_cli_commands(build_parser()))),
        "technical_tools": sorted(re.findall(r"'([^']+)'", tool_type[1])),
        "worker_tasks": jobs,
    }


def test_registered_operations_match_reviewed_inventory() -> None:
    manifest = json.loads(MANIFEST.read_text())
    assert manifest["inventory"] == registered_operations()
    openapi = json.loads((ROOT / "docs/openapi.json").read_text())
    assert manifest["inventory"]["openapi"] == sorted(
        f"{method.upper()} {path}"
        for path, methods in openapi["paths"].items()
        for method in methods
        if method in HTTP_METHODS
    )


def test_reviewed_cases_reference_registered_operations() -> None:
    manifest = json.loads(MANIFEST.read_text())
    ids = set()
    for case in manifest["cases"]:
        assert case["id"] not in ids
        ids.add(case["id"])
        for operation in case["operations"]:
            assert operation in manifest["inventory"]["http"]
        assert case["evidence"] in {"entry", "record", "delivery"}
        if codes := case.get("status_codes"):
            assert case["trace_http"] is True
            assert set(codes) <= set(case["operations"])
            assert all(
                statuses and all(100 <= code <= 599 for code in statuses)
                for statuses in codes.values()
            )
        for field in ("actor", "scope", "state", "policy", "expected"):
            assert case[field]
    covered = {operation for case in manifest["cases"] for operation in case["operations"]}
    assert set(manifest["inventory"]["http"]) - covered == set()


def test_non_http_surfaces_are_bound_by_evidence_type() -> None:
    manifest = json.loads(MANIFEST.read_text())
    inventory = manifest["inventory"]
    bound: dict[str, set[str]] = {}
    for case in manifest["non_http_cases"]:
        assert case["evidence"] in {"registration", "execution"}
        for field in ("actor", "scope", "state", "policy", "expected"):
            assert case[field]
        bound.setdefault(case["surface"], set()).update(case["entries"])
    for surface in (
        "business_routes",
        "technical_sections",
        "technical_tools",
        "cli",
        "worker_tasks",
    ):
        assert bound.get(surface, set()) == set(inventory[surface]), surface


def test_reviewed_evidence_nodes_are_collected() -> None:
    manifest = json.loads(MANIFEST.read_text())
    named_nodes = {case["test"] for case in manifest["cases"] + manifest["non_http_cases"]}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", *sorted(named_nodes)],
        cwd=ROOT / "backend",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    collected = {line for line in result.stdout.splitlines() if line.startswith("tests/")}
    collected |= {node.split("[", 1)[0] for node in collected}
    assert named_nodes <= collected, sorted(named_nodes - collected)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "identity", ("anonymous", "inactive", "deleted", "stale", "revoked", "expired")
)
async def test_registered_business_operations_enforce_current_identity(
    monkeypatch: pytest.MonkeyPatch,
    identity: str,
) -> None:
    """Check the common authentication boundary; this is not a record-scope test."""
    disabled = {
        "GET /api/v1/hr/me/overtime",
        "GET /api/v1/hr/me/timesheets",
        "POST /api/v1/hr/me/overtime",
        "POST /api/v1/hr/me/timesheets",
        "PUT /api/v1/hr/me/timesheets/{timesheet_id}/submission",
    }
    monkeypatch.setattr(
        "app.api.v1.hr.get_settings",
        lambda: Settings(app_env="test", hr_self_time_submission_enabled=False),
    )
    operations = json.loads(MANIFEST.read_text())["inventory"]["http"]
    business = {
        operation
        for operation, entry in operations.items()
        if "get_current_user" in entry["dependencies"]
    }
    assert disabled <= business
    headers = await _boundary_headers(identity)
    unauthorized = (401, "AUTH_REQUIRED" if identity == "anonymous" else "INVALID_TOKEN")
    differences = {}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="http://testserver"
    ) as client:
        client.headers.update(headers)
        for operation in sorted(business):
            method, path = operation.split(" ", 1)
            path = re.sub(r"\{[^}]+\}", "00000000-0000-4000-8000-000000000001", path)
            result = await client.request(method, path)
            expected = (
                (404, "SELF-SERVICE TIME SUBMISSION_NOT_FOUND")
                if operation in disabled
                else unauthorized
            )
            actual = (result.status_code, result.json().get("error_code"))
            if actual != expected:
                differences[operation] = actual
    assert differences == {}


async def _boundary_headers(identity: str) -> dict[str, str]:
    await engine.dispose()
    if identity == "anonymous":
        return {}
    actor = await create_user("managing_director")
    token, _ = await open_session(actor.email)
    async with AsyncSessionLocal.begin() as session:
        attached = await session.get_one(type(actor), actor.id)
        if identity in ("revoked", "expired"):
            auth_id = UUID(decode_access_token(token)["sid"])
            auth_session = await session.get_one(AuthSession, auth_id)
            if identity == "revoked":
                auth_session.revoked_at = utc_now()
            else:
                auth_session.expires_at = utc_now()
        elif identity == "inactive":
            attached.is_active = False
        elif identity == "deleted":
            attached.deleted_at = utc_now()
        else:
            assert identity == "stale"
            attached.access_revision += 1
    return {"Authorization": f"Bearer {token}"}
