import asyncio
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import delete

from app.database import AsyncSessionLocal
from app.models.hr import HrEmployee
from app.models.support_cases import SupportOperatorGrant
from scripts import garrisonctl_mcp
from scripts.garrisonctl_common import CLIError
from scripts.garrisonctl_support import ORIGIN
from tests.test_daily_reports import setup_project_team
from tests.test_documents import pdf_bytes
from tests.test_garrisonctl_documents import asgi_bridge, cli, technical_file
from tests.test_garrisonctl_hr_leave_api import _leave
from tests.test_garrisonctl_hr_leave_api import leave_cli_api as leave_cli_api
from tests.test_hr_recruitment_existing_behavior import _offer, _reissue
from tests.test_hr_recruitment_existing_behavior import recruitment_context as recruitment_context
from tests.test_quotations import auth, create, payload, pdf
from tests.test_quotations import client as client
from tests.test_support_company_admin import grant_capabilities
from tests.test_support_identity import client as support_client
from tests.test_support_identity import enabled as enabled
from tests.test_support_identity import isolated_engine_pool as isolated_engine_pool
from tests.test_support_identity import seed_operator
from tests.test_support_recovery_sets import login
from tests.test_support_recovery_sets import owner_and_catalog as owner_and_catalog


def test_mcp_realm_origins_are_separate():
    for argv in (
        ["--realm", "support", "--base-url", "http://127.0.0.1"],
        ["--realm", "support", "--token-file", "private"],
        ["--realm", "business", "--base-url", ORIGIN],
    ):
        with pytest.raises(CLIError):
            garrisonctl_mcp._origin(garrisonctl_mcp.build_parser().parse_args(argv))


@pytest.mark.parametrize(
    ("name", "parameter", "path", "fields", "expected"),
    (
        (
            "garrisons_document_status",
            "document_id",
            "/documents/{id}",
            {
                "title": "fixture private fields",
                "versions": [
                    {
                        "version": 1,
                        "storage_availability": "archived",
                        "storage_path": "fixture private fields",
                    }
                ],
            },
            {"versions": [{"version": 1, "storage_availability": "archived"}]},
        ),
        (
            "garrisons_hr_offer_status",
            "offer_id",
            "/hr/offers/{id}",
            {
                "allowed_actions": ["reissue", "invalid"],
                "notes": "fixture private fields",
            },
            {"allowed_actions": ["reissue"]},
        ),
        (
            "garrisons_hr_leave_review_status",
            "request_id",
            "/hr/leave/requests/{id}/decision",
            {
                "approval_route": "hr",
                "record_revision": 3,
                "reason": "fixture private fields",
            },
            {"approval_route": "hr", "record_revision": 3},
        ),
    ),
)
@pytest.mark.asyncio
async def test_mcp_metadata_uses_documented_record_argument(
    name, parameter, path, fields, expected, monkeypatch: pytest.MonkeyPatch
):
    memory = pytest.importorskip("mcp.shared.memory")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-business")
    record_id = str(uuid4())
    opts = garrisonctl_mcp.build_parser().parse_args(["--base-url", "http://127.0.0.1"])
    calls = []

    def http(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        assert request.method == "GET" and request.url.path == "/api/v1" + path.format(id=record_id)
        assert request.headers["authorization"] == "Bearer synthetic-business"
        return httpx.Response(200, json={"id": record_id, **fields})

    server = garrisonctl_mcp.build_server(opts, transport=httpx.MockTransport(http))
    async with memory.create_connected_server_and_client_session(server) as mcp:
        result = await mcp.call_tool(name, {parameter: record_id})
        assert not result.isError and result.structuredContent["data"] == {
            "id": record_id,
            **expected,
        }
        assert "fixture private fields" not in str(result)
        result = await mcp.call_tool(name, {parameter: "untrusted-record"})
        assert result.isError and "untrusted-record" not in str(result)
    assert calls == ["GET"]


@pytest.mark.asyncio
async def test_mcp_authenticated_business_discovery_scope_and_input_validation(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    memory = pytest.importorskip("mcp.shared.memory")
    owner = await auth(client, "group_project_manager")
    owner_refresh = client.cookies.get("refresh_token")
    assert owner_refresh
    outsider = await auth(client, "mep_project_manager")
    response = await create(client, owner, payload(), pdf=pdf("business-mcp.pdf"))
    assert response.status_code == 201
    quote_id = response.json()["id"]
    token = tmp_path / "bearer"
    token.touch(mode=0o600)
    monkeypatch.delenv("GARRISON_ACCESS_TOKEN", raising=False)
    opts = garrisonctl_mcp.build_parser().parse_args(
        ["--base-url", "http://127.0.0.1", "--token-file", str(token)]
    )
    requests: list[str] = []
    upstream = asgi_bridge(client)

    def capture(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        requests.append(request.url.path)
        return upstream.handle_request(request)

    server = garrisonctl_mcp.build_server(opts, transport=httpx.MockTransport(capture))
    async with memory.create_connected_server_and_client_session(server) as mcp:
        tools = {tool.name: tool for tool in (await mcp.list_tools()).tools}
        assert set(tools) == set(garrisonctl_mcp.BUSINESS_TOOLS)
        assert all(tool.annotations.readOnlyHint is True for tool in tools.values())
        assert tools["garrisons_quotation_versions"].inputSchema["additionalProperties"] is False
        assert (await mcp.call_tool("garrisons_session", {})).isError
        assert not requests

        token.write_text(owner["Authorization"].split(" ")[1])
        who = await mcp.call_tool("garrisons_session", {})
        assert who.structuredContent["data"] == {"authenticated": True, "realm": "business"}
        status = await mcp.call_tool("garrisons_quotation_status", {"quotation_id": quote_id})
        assert status.structuredContent["data"] == {
            "id": quote_id,
            "status": "pending",
            "record_revision": 1,
            "can_edit": True,
        }
        versions = await mcp.call_tool(
            "garrisons_quotation_versions", {"quotation_id": quote_id, "limit": 1}
        )
        assert (
            versions.structuredContent["data"]["items"][0]["id"]
            == response.json()["attachment"]["id"]
        )
        assert not versions.isError and "business-mcp.pdf" not in str(versions)
        before = list(requests)
        invalid = await mcp.call_tool(
            "garrisons_quotation_versions",
            {"quotation_id": quote_id, "limit": 0, "url": "untrusted-tool-argument"},
        )
        assert invalid.isError and requests == before
        assert "untrusted-tool-argument" not in str(invalid)

        token.write_text(outsider["Authorization"].split(" ")[1])
        quotation_tools = ("garrisons_quotation_status", "garrisons_quotation_versions")
        for name in quotation_tools:
            denied = await mcp.call_tool(name, {"quotation_id": quote_id})
            assert denied.isError
            assert denied.structuredContent["errors"][0]["details"]["http_status"] == 404
            assert denied.structuredContent["data"] is None

        token.write_text(owner["Authorization"].split(" ")[1])
        signed_out = await client.post(
            "/api/v1/auth/logout", headers={"Cookie": f"refresh_token={owner_refresh}"}
        )
        assert signed_out.status_code == 200
        for name, arguments in (
            ("garrisons_session", {}),
            *((tool, {"quotation_id": quote_id}) for tool in quotation_tools),
        ):
            revoked = await mcp.call_tool(name, arguments)
            assert revoked.isError and revoked.structuredContent["data"] is None
            details = revoked.structuredContent["errors"][0]["details"]
            assert details["http_status"] == 401
            assert details["error_code"] == "INVALID_TOKEN"


@pytest.mark.asyncio
async def test_mcp_and_cli_hr_quality_same_sensitive_read_gate(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    memory = pytest.importorskip("mcp.shared.memory")
    manager = await auth(client, "hr_manager")
    reader = await auth(client, "hr_executive_reader")
    path = "/api/v1/hr/employee-data-quality"
    reference = await client.get(path, headers=manager, params={"limit": 1})
    assert reference.status_code == 200
    before = reference.json()
    tag = f"000-{uuid4().hex}"
    async with AsyncSessionLocal.begin() as db:
        employee = HrEmployee(
            employee_code=tag,
            first_name="Synthetic",
            last_name="Quality",
            full_name="Synthetic Quality",
        )
        db.add(employee)
        await db.flush()
        employee_id = str(employee.id)

    token = tmp_path / "bearer"
    token.touch(mode=0o600)
    monkeypatch.delenv("GARRISON_ACCESS_TOKEN", raising=False)
    monkeypatch.setenv("GARRISON_API_BASE_URL", "http://127.0.0.1")
    opts = garrisonctl_mcp.build_parser().parse_args(["--token-file", str(token)])
    transport = asgi_bridge(client)
    server = garrisonctl_mcp.build_server(opts, transport=transport)
    command = ["hr", "employees", "data-quality", "--limit", "1", "--token-file", str(token)]
    async with memory.create_connected_server_and_client_session(server) as mcp:
        token.write_text(manager["Authorization"].split(" ")[1])
        code, page = await asyncio.to_thread(cli, command, transport)
        assert code == 0 and page["data"]["total"] == before["total"] + 1
        assert page["data"]["items"] == [
            {
                "employee_id": employee_id,
                "issue_codes": ["missing_birth_date", "employment_start_unverified"],
            }
        ]
        result = await mcp.call_tool("garrisons_hr_data_quality_summary", {})
        assert not result.isError
        assert result.structuredContent["data"] == {
            "total": page["data"]["total"],
            "issue_counts": page["data"]["issue_counts"],
        }
        assert employee_id not in str(result) and "Synthetic Quality" not in str(result)

        token.write_text(reader["Authorization"].split(" ")[1])
        code, fault = await asyncio.to_thread(cli, command, transport)
        assert code == 3
        assert fault["errors"][0]["details"]["error_code"] == "PERMISSION_DENIED"
        result = await mcp.call_tool("garrisons_hr_data_quality_summary", {})
        assert result.isError and result.structuredContent["data"] is None
        assert result.structuredContent["errors"][0]["details"]["http_status"] == 403


@pytest.mark.asyncio
async def test_mcp_document_metadata_rechecks_current_project_membership(
    client, monkeypatch: pytest.MonkeyPatch
):
    memory = pytest.importorskip("mcp.shared.memory")
    team = await setup_project_team(client, confirm_progress=False)
    project_id = team["project_id"]
    operator = {"Authorization": f"Bearer {team['op_token']}"}
    assigned = {"Authorization": f"Bearer {team['manager_token']}"}
    created = await client.post(
        "/api/v1/documents",
        headers=operator,
        data={
            "title": "Synthetic document scope",
            "document_type": "wir",
            "project_id": project_id,
            "classification": "operational",
        },
        files={"file": ("synthetic.pdf", pdf_bytes("MCP scope test"), "application/pdf")},
    )
    assert created.status_code == 201
    document = created.json()
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", team["manager_token"])
    opts = garrisonctl_mcp.build_parser().parse_args(["--base-url", "http://127.0.0.1"])
    server = garrisonctl_mcp.build_server(opts, transport=asgi_bridge(client))
    async with memory.create_connected_server_and_client_session(server) as mcp:
        args = {"document_id": document["id"]}
        result = await mcp.call_tool("garrisons_document_status", args)
        assert not result.isError
        data = result.structuredContent["data"]
        assert data["id"] == document["id"]
        assert data["versions"][0]["id"] == document["versions"][0]["id"]
        assert document["title"] not in str(result)
        assert "storage_path" not in str(result)

        actor = await client.get("/api/v1/auth/me", headers=assigned)
        project = await client.get(f"/api/v1/projects/{project_id}", headers=operator)
        assert actor.status_code == project.status_code == 200
        revoked = await client.delete(
            f"/api/v1/projects/{project_id}/members/{actor.json()['id']}",
            headers=operator,
            params={"expected_revision": project.json()["revision"]},
        )
        assert revoked.status_code == 200
        rejected = await mcp.call_tool("garrisons_document_status", args)
        assert rejected.isError and rejected.structuredContent["data"] is None
        details = rejected.structuredContent["errors"][0]["details"]
        assert details["http_status"] == 404
        assert details["error_code"] == "DOCUMENT_NOT_FOUND"


@pytest.mark.asyncio
@pytest.mark.usefixtures("isolated_engine_pool")
async def test_mcp_hr_offer_uses_current_record_actions_and_read_permission(
    recruitment_context, monkeypatch: pytest.MonkeyPatch
):
    memory = pytest.importorskip("mcp.shared.memory")
    context = recruitment_context
    offer = await _offer(context)
    options = garrisonctl_mcp.build_parser().parse_args(["--base-url", "http://127.0.0.1"])
    server = garrisonctl_mcp.build_server(options, transport=asgi_bridge(context.client))
    async with memory.create_connected_server_and_client_session(server) as mcp:
        args = {"offer_id": offer["id"]}
        monkeypatch.setenv("GARRISON_ACCESS_TOKEN", context.tokens["maker"])
        current = await mcp.call_tool("garrisons_hr_offer_status", args)
        assert not current.isError
        assert current.structuredContent["data"]["id"] == offer["id"]
        assert "reissue" in current.structuredContent["data"]["allowed_actions"]
        assert offer["proposed_title"] not in str(current)

        await _reissue(context, offer)
        prior = await mcp.call_tool("garrisons_hr_offer_status", args)
        assert not prior.isError
        assert prior.structuredContent["data"]["status"] == "superseded"
        assert prior.structuredContent["data"]["allowed_actions"] == []

        monkeypatch.setenv("GARRISON_ACCESS_TOKEN", context.tokens["unrelated"])
        denied = await mcp.call_tool("garrisons_hr_offer_status", args)
        assert denied.isError and denied.structuredContent["data"] is None
        assert denied.structuredContent["errors"][0]["details"]["error_code"] == "PERMISSION_DENIED"


@pytest.mark.asyncio
@pytest.mark.usefixtures("isolated_engine_pool")
async def test_mcp_hr_leave_status_obeys_existing_hr_decision_view(
    leave_cli_api, monkeypatch: pytest.MonkeyPatch
):
    memory = pytest.importorskip("mcp.shared.memory")
    context = leave_cli_api
    leave = await _leave(context)
    options = garrisonctl_mcp.build_parser().parse_args(["--base-url", "http://127.0.0.1"])
    server = garrisonctl_mcp.build_server(options, transport=asgi_bridge(context.client))
    async with memory.create_connected_server_and_client_session(server) as mcp:
        args = {"request_id": leave["id"]}
        monkeypatch.setenv("GARRISON_ACCESS_TOKEN", context.tokens["hr"])
        current = await mcp.call_tool("garrisons_hr_leave_review_status", args)
        assert not current.isError
        assert current.structuredContent["data"] == {
            "id": leave["id"],
            "status": "submitted",
            "record_revision": 1,
            "approval_route": "supervisor",
            "route_status": leave["route_status"],
            "allowed_actions": ["refresh_route", "route_to_hr_fallback"],
        }

        monkeypatch.setenv("GARRISON_ACCESS_TOKEN", context.tokens["supervisor"])
        denied = await mcp.call_tool("garrisons_hr_leave_review_status", args)
        assert denied.isError and denied.structuredContent["data"] is None
        assert denied.structuredContent["errors"][0]["details"]["error_code"] == "PERMISSION_DENIED"


@pytest.mark.asyncio
@pytest.mark.usefixtures("isolated_engine_pool", "enabled")
async def test_mcp_technical_recovery_status_retry_and_sole_operator(
    owner_and_catalog, tmp_path: Path
):
    memory = pytest.importorskip("mcp.shared.memory")
    owner, catalog = owner_and_catalog
    other = await seed_operator()
    await grant_capabilities(other[0], "backups.read")
    async with support_client() as owner_api, support_client() as other_api:
        await login(owner_api, owner)
        await login(other_api, other)
        for actor, api in (("owner", owner_api), ("other", other_api)):
            token = technical_file(tmp_path / f"{actor}.json", api)
            opts = garrisonctl_mcp.build_parser().parse_args(
                ["--realm", "support", "--session-file", str(token)]
            )
            upstream = asgi_bridge(api)
            attempts = 0

            def capture(
                request: httpx.Request, actor: str = actor, upstream: httpx.MockTransport = upstream
            ) -> httpx.Response:
                nonlocal attempts
                assert request.method == "GET" and "authorization" not in request.headers
                assert str(request.url).startswith(ORIGIN + "/api/v1/support/")
                if request.url.path.endswith("/recovery/sets"):
                    attempts += 1
                    if actor == "owner" and attempts == 1:
                        return httpx.Response(503, json={"error_code": "UNAVAILABLE"})
                return upstream.handle_request(request)

            server = garrisonctl_mcp.build_server(opts, transport=httpx.MockTransport(capture))
            async with memory.create_connected_server_and_client_session(server) as mcp:
                assert {row.name for row in (await mcp.list_tools()).tools} == {
                    "garrisons_session",
                    "garrisons_recovery_status",
                }
                who = await mcp.call_tool("garrisons_session", {})
                assert who.structuredContent["data"]["recovery_available"] is (actor == "owner")
                unpublished = await mcp.call_tool("garrisons_restore", {"set": "not-a-tool"})
                assert unpublished.isError and attempts == 0
                first = await mcp.call_tool("garrisons_recovery_status", {})
                assert first.isError and attempts == 1
                expected_status = 503 if actor == "owner" else 403
                assert first.structuredContent["errors"][0]["details"]["http_status"] == (
                    expected_status
                )
                if actor == "owner":
                    retry = await mcp.call_tool("garrisons_recovery_status", {})
                    result = retry.structuredContent["data"]
                    assert not retry.isError and attempts == 2
                    assert result["verified_restore_points"][0]["backup_set_id"] == (
                        catalog.points[0].backup_set_id
                    )
                    assert result["busy"] is False and result["progress"] is None
                    assert "Super Admin" in result["confirm_in"]
                    assert catalog.isolated_restore is not None
                    assert catalog.isolated_restore.label not in json.dumps(result)
                    async with AsyncSessionLocal.begin() as db:
                        await db.execute(
                            delete(SupportOperatorGrant).where(
                                SupportOperatorGrant.operator_id == owner[0],
                                SupportOperatorGrant.capability == "backups.read",
                            )
                        )
                    who = await mcp.call_tool("garrisons_session", {})
                    assert who.structuredContent["data"]["recovery_available"] is False
                    denied = await mcp.call_tool("garrisons_recovery_status", {})
                    assert denied.isError and denied.structuredContent["data"] is None
                    assert denied.structuredContent["errors"][0]["details"]["error_code"] == (
                        "SUPPORT_RECOVERY_OPERATOR_REQUIRED"
                    )
                else:
                    assert first.structuredContent["errors"][0]["details"]["error_code"] == (
                        "SUPPORT_RECOVERY_OPERATOR_REQUIRED"
                    )
    assert not (tmp_path / "inbox/wake").exists()


@pytest.mark.asyncio
async def test_mcp_stdio_entrypoint(tmp_path: Path):
    mcp = pytest.importorskip("mcp")
    stdio = pytest.importorskip("mcp.client.stdio")

    class SyntheticPortal(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path != "/api/v1/auth/me" or self.headers.get("Authorization") != (
                "Bearer synthetic-stdio-token"
            ):
                self.send_error(401)
                return
            data = b'{"id":"synthetic-identity","email":"private@example.test"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    token = tmp_path / "token"
    token.touch(mode=0o600)
    token.write_text("synthetic-stdio-token")
    with ThreadingHTTPServer(("127.0.0.1", 0), SyntheticPortal) as portal:
        thread = Thread(target=portal.serve_forever, daemon=True)
        thread.start()
        try:
            config = mcp.StdioServerParameters(
                command=sys.executable,
                args=[
                    "-m",
                    "scripts.garrisonctl_mcp",
                    "--base-url",
                    f"http://127.0.0.1:{portal.server_port}",
                    "--token-file",
                    str(token),
                ],
                cwd=Path(__file__).resolve().parents[1],
            )
            async with stdio.stdio_client(config) as (read, write):
                async with mcp.ClientSession(read, write) as session:
                    initialized = await session.initialize()
                    assert initialized.serverInfo.name == "garrisons"
                    assert initialized.serverInfo.version == garrisonctl_mcp.VERSION
                    result = await session.call_tool("garrisons_session", {})
                    assert not result.isError
                    assert result.structuredContent["data"]["authenticated"] is True
                    assert "private@example.test" not in str(result)
        finally:
            portal.shutdown()
            thread.join()
