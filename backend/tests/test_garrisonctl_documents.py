import asyncio
import io
import json
import stat
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from scripts import garrisonctl
from scripts.garrisonctl_support import ORIGIN
from tests.test_daily_reports import setup_project_team
from tests.test_documents import pdf_bytes
from tests.test_quotations import auth, create, payload, pdf
from tests.test_quotations import client as client
from tests.test_support_company_admin import grant_capabilities
from tests.test_support_identity import client as support_client
from tests.test_support_identity import enabled as enabled
from tests.test_support_identity import isolated_engine_pool as isolated_engine_pool
from tests.test_support_identity import seed_operator
from tests.test_support_recovery_sets import login
from tests.test_support_recovery_sets import owner_and_catalog as owner_and_catalog


def cli(args: list[str], transport: httpx.BaseTransport) -> tuple[int, dict]:
    output = io.StringIO()
    code = garrisonctl.run([*args, "--json"], stdout=output, transport=transport)
    return code, json.loads(output.getvalue())


def asgi_bridge(api: httpx.AsyncClient) -> httpx.MockTransport:
    """Drive the synchronous client through the real ASGI router in local tests."""
    loop = asyncio.get_running_loop()

    async def forward(request: httpx.Request) -> httpx.Response:
        return await api.request(
            request.method, str(request.url), headers=request.headers, content=request.content
        )

    def send(request: httpx.Request) -> httpx.Response:
        response = asyncio.run_coroutine_threadsafe(forward(request), loop).result(20)
        return httpx.Response(
            response.status_code, headers=response.headers, content=response.content
        )

    return httpx.MockTransport(send)


def technical_file(path: Path, api: httpx.AsyncClient) -> Path:
    from app.api.v1.support import CSRF_COOKIE, SESSION_COOKIE

    path.touch(mode=0o600)
    path.write_text(
        json.dumps(
            {
                "origin": ORIGIN,
                "support_token": api.cookies[SESSION_COOKIE],
                "support_csrf": api.cookies[CSRF_COOKIE],
            }
        )
    )
    return path


@pytest.mark.asyncio
async def test_document_cli_scoped_register_and_exact_bytes(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    team = await setup_project_team(client)
    assigned = team["manager_token"]
    outsider = await auth(client, "group_project_manager")
    reviewer = await auth(client, "managing_director")
    body = pdf_bytes("synthetic scoped document")
    response = await client.post(
        "/api/v1/documents",
        headers={"Authorization": f"Bearer {team['op_token']}"},
        data={
            "title": "Scoped document",
            "document_type": "wir",
            "project_id": team["project_id"],
            "classification": "operational",
        },
        files={"file": ("test.pdf", body, "application/pdf")},
    )
    assert response.status_code == 201
    record = response.json()
    document, version = record["id"], record["versions"][0]["id"]
    approval = await client.post(
        f"/api/v1/documents/{document}/versions/{version}/approve",
        headers=reviewer,
        json={"comments": "Synthetic independent review"},
    )
    assert approval.status_code == 200
    transport = asgi_bridge(client)
    monkeypatch.setenv("GARRISON_API_BASE_URL", "http://127.0.0.1")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", assigned)
    code, result = await asyncio.to_thread(
        cli, ["documents", "list", "--project-id", team["project_id"]], transport
    )
    assert code == 0 and [row["id"] for row in result["data"]["items"]] == [document]
    selector = ["--document-id", document]
    code, result = await asyncio.to_thread(cli, ["documents", "show", *selector], transport)
    assert code == 0 and result["data"]["versions"][0]["storage_availability"] == "live"
    assert "storage_path" not in result["data"]["versions"][0]
    output = tmp_path / "exact.pdf"
    arguments = ["documents", "download", *selector, "--version-id", version, "--output"]
    code, result = await asyncio.to_thread(cli, [*arguments, str(output)], transport)
    assert code == 0 and result["data"]["version_id"] == version
    assert output.read_bytes() == body and stat.S_IMODE(output.stat().st_mode) == 0o600

    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", outsider["Authorization"].split(" ")[1])
    denied = tmp_path / "denied.pdf"
    code, result = await asyncio.to_thread(cli, [*arguments, str(denied)], transport)
    assert code == 4 and result["errors"][0]["details"]["error_code"] == "DOCUMENT_NOT_FOUND"
    assert not denied.exists()


@pytest.mark.asyncio
async def test_quotation_cli_retained_version_and_cross_owner_denial(
    client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    owner = await auth(client, "group_project_manager")
    foreign = await auth(client, "mep_project_manager")
    file = pdf("retained.pdf")
    response = await create(client, owner, payload(), pdf=file)
    assert response.status_code == 201, response.text
    record = response.json()
    quotation = record["id"]
    attachment = record["attachment"]["id"]
    transport = asgi_bridge(client)
    monkeypatch.setenv("GARRISON_API_BASE_URL", "http://127.0.0.1")
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", owner["Authorization"].split(" ")[1])

    code, page = await asyncio.to_thread(cli, ["quotations", "list", "--limit", "1"], transport)
    assert code == 0 and page["data"]["items"][0]["id"] == quotation
    code, result = await asyncio.to_thread(
        cli, ["quotations", "versions", "--quotation-id", quotation], transport
    )
    assert code == 0 and result["data"]["items"][0]["id"] == attachment
    code, result = await asyncio.to_thread(
        cli, ["quotations", "show", "--quotation-id", quotation], transport
    )
    assert code == 0 and result["data"]["record_revision"] == record["record_revision"]
    assert result["data"]["can_edit"] is True and "client_name" not in result["data"]

    output = tmp_path / "retained.pdf"
    arguments = [
        "quotations",
        "download",
        "--quotation-id",
        quotation,
        "--attachment-id",
        attachment,
        "--output",
        str(output),
    ]
    code, result = await asyncio.to_thread(cli, arguments, transport)
    assert code == 0 and result["data"]["sha256"] == sha256(file[1]).hexdigest()
    assert output.read_bytes() == file[1] and stat.S_IMODE(output.stat().st_mode) == 0o600
    assert (await asyncio.to_thread(cli, arguments, transport))[0] == 2
    assert output.read_bytes() == file[1]

    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", foreign["Authorization"].split(" ")[1])
    denied = tmp_path / "denied.pdf"
    code, result = await asyncio.to_thread(cli, [*arguments[:-1], str(denied)], transport)
    assert code == 4 and result["errors"][0]["details"]["http_status"] == 404
    assert not denied.exists()


@pytest.mark.asyncio
@pytest.mark.usefixtures("isolated_engine_pool", "enabled")
async def test_recovery_cli_owner_status_and_denial(owner_and_catalog, tmp_path: Path) -> None:
    owner, catalog = owner_and_catalog
    second = await seed_operator()
    await grant_capabilities(second[0], "backups.read")
    async with support_client() as owner_api, support_client() as other_api:
        await login(owner_api, owner)
        await login(other_api, second)
        approved = technical_file(tmp_path / "owner.json", owner_api)
        denied = technical_file(tmp_path / "other.json", other_api)
        for token, api, expected in ((approved, owner_api, 0), (denied, other_api, 3)):
            output = tmp_path / f"{token.stem}-status.json"
            command = [
                "support",
                "recovery",
                "status",
                "--session-file",
                str(token),
                "--output",
                str(output),
            ]
            code, reply = await asyncio.to_thread(cli, command, asgi_bridge(api))
            assert code == expected
            assert reply["changed"] is False
            if expected == 0:
                assert json.loads(output.read_bytes())["catalog"] == catalog.model_dump(mode="json")
                assert stat.S_IMODE(output.stat().st_mode) == 0o600
                assert "Super Admin" in reply["data"]["confirm_in"]
            else:
                assert not output.exists()
                error = reply["errors"][0]["details"]
                assert error["error_code"] == "SUPPORT_RECOVERY_OPERATOR_REQUIRED"
    assert not (tmp_path / "inbox/wake").exists()


def test_document_cli_exact_locator_archive_conflict_and_explicit_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-business")
    document, version = (str(uuid4()) for _ in range(2))
    base = f"/api/v1/documents/{document}"
    link = f"{base}/download/content?version_id={version}"
    data = b"exact synthetic bytes"
    state = "archived"
    calls = []

    def http(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.headers["authorization"] == "Bearer synthetic-business"
        calls.append(request.url.path)
        if request.url.path == f"{base}/download":
            assert request.url.params["version_id"] == version
            if state == "archived":
                return httpx.Response(409, json={"error_code": "DOCUMENT_VERSION_ARCHIVED"})
            return httpx.Response(
                200,
                json={
                    "url": "https://storage.example.invalid/private"
                    if state == "redirect"
                    else link,
                    "expires_in_seconds": 0,
                    "requires_auth": True,
                },
            )
        if request.url.path == base:
            return httpx.Response(
                200,
                json={
                    "id": document,
                    "versions": [
                        {"id": version, "size_bytes": len(data), "storage_path": "private-key"}
                    ],
                },
            )
        assert request.url.path == f"{base}/download/content"
        assert request.url.params["version_id"] == version
        if state == "interrupted":
            raise httpx.ReadError("simulated stream disconnect")
        return httpx.Response(200, content=data)

    transport = httpx.MockTransport(http)
    output = tmp_path / "exact.bin"
    arguments = [
        "documents",
        "download",
        "--document-id",
        document,
        "--version-id",
        version,
        "--output",
        str(output),
    ]
    assert cli(arguments, transport)[1]["errors"][0]["details"]["error_code"] == (
        "DOCUMENT_VERSION_ARCHIVED"
    )
    assert calls == [f"{base}/download"]
    state = "redirect"
    assert cli(arguments, transport)[0] == 4
    assert calls == [f"{base}/download"] * 2
    state = "interrupted"
    assert cli(arguments, transport)[0] == 5
    assert calls.count(f"{base}/download/content") == 1 and not output.exists()
    state = "live"
    code, receipt = cli(arguments, transport)
    assert code == 0 and receipt["data"]["sha256"] == sha256(data).hexdigest()
    assert output.read_bytes() == data and calls.count(f"{base}/download/content") == 2
    assert "private-key" not in json.dumps(receipt)


@pytest.mark.parametrize("offer", [False, True], ids=["employee-current", "offer-pinned"])
def test_hr_protected_file_receipt_matches_version_contract(
    offer: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-business")
    record = str(uuid4())
    if offer:
        command = ["hr", "offers", "download-pdf", "--offer-id", record]
        location = f"/api/v1/hr/offers/{record}/document"
    else:
        command = ["hr", "me", "documents", "download", "--document-id", record]
        location = f"/api/v1/hr/me/documents/{record}/download"
    output = tmp_path / "hr.pdf"
    data = pdf_bytes("authorized synthetic file")
    paths: list[str] = []
    version = 0 if offer else 2

    def http(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        paths.append(request.url.path)
        if request.url.path == location:
            return httpx.Response(
                200,
                json={
                    "download_url": location + "/content",
                    "document_id": record,
                    "version_number": version,
                    "requires_auth": True,
                    "expires_in_seconds": 0,
                },
            )
        assert request.url.path == location + "/content"
        return httpx.Response(200, content=data, headers={"Content-Type": "application/pdf"})

    args = [*command, "--output", str(output)]
    transport = httpx.MockTransport(http)
    if offer:
        assert cli(args, transport)[0] == 4
        assert paths == [location] and not output.exists()
        paths.clear()
        version = 2
    code, receipt = cli(args, transport)
    assert code == 0 and output.read_bytes() == data
    assert paths == [location, location + "/content"]
    assert receipt["data"].get("version_number") == (2 if offer else None)


@pytest.mark.parametrize(
    ("command", "route", "params"),
    [
        (
            "hr letters pdf",
            "/hr/employees/{employee_id}/letters/{letter_id}/pdf",
            ("employee_id", "letter_id"),
        ),
        ("hr me letters pdf", "/hr/me/letters/{letter_id}/pdf", ("letter_id",)),
        ("hr me payslips pdf", "/hr/me/payslips/{run_id}/pdf", ("run_id",)),
        ("projects boq-pdf", "/projects/{project_id}/boq.pdf", ("project_id",)),
        ("projects status-pdf", "/projects/{project_id}/status.pdf", ("project_id",)),
        (
            "quotations summary-pdf",
            "/quotations/{quotation_id}/record-summary.pdf",
            ("quotation_id",),
        ),
        (
            "finance invoices record-pdf",
            "/finance/invoices/{invoice_id}/record.pdf",
            ("invoice_id",),
        ),
        (
            "finance payments record-pdf",
            "/finance/invoices/{invoice_id}/payments/{payment_id}/record.pdf",
            ("invoice_id", "payment_id"),
        ),
        ("inventory movements pdf", "/inventory/movements/{movement_id}/pdf", ("movement_id",)),
        (
            "inventory registrations pdf",
            "/inventory/registrations/{registration_id}/pdf",
            ("registration_id",),
        ),
        ("inventory requests pdf", "/inventory/requests/{request_id}/pdf", ("request_id",)),
        ("reports evidence-pdf", "/reports/{report_id}/evidence.pdf", ("report_id",)),
        ("reports supervisor-pdf", "/supervisor-updates/{update_id}/pdf", ("update_id",)),
    ],
)
def test_pdf_cli_verifies_delivered_digest(
    command: str,
    route: str,
    params: tuple[str, ...],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-business")
    values = {name: str(uuid4()) for name in params}
    output = tmp_path / "test.pdf"
    arguments = [*command.split(), "--output", str(output)]
    for param, value in values.items():
        arguments.extend(("--" + param.replace("_", "-"), value))
    expected_path = "/api/v1" + route.format(**values)
    data = pdf_bytes("synthetic CLI export")
    digest = "f" * 64

    def http(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and request.url.path == expected_path
        return httpx.Response(
            200,
            content=data,
            headers={"content-type": "application/pdf", "x-document-sha256": digest},
        )

    transport = httpx.MockTransport(http)
    assert cli(arguments, transport)[0] == 4 and not output.exists()
    digest = sha256(data).hexdigest()
    assert cli(arguments, transport)[1]["data"]["sha256"] == digest
    assert output.read_bytes() == data


@pytest.mark.parametrize(
    ("command", "route", "query"),
    (
        ("projects progress-pdf", "/export/project-progress.pdf", {"date_from": "2026-11-30"}),
        (
            "inventory stock-pdf",
            "/inventory/stock.pdf",
            {"location_id": "uuid", "limit": "50", "offset": "0"},
        ),
        (
            "hr site-attendance pdf",
            "/hr/site-attendance/report.pdf",
            {
                "project_id": "uuid",
                "work_date": "2026-11-30",
                "limit": "30",
                "offset": "0",
            },
        ),
    ),
)
def test_filtered_pdf_cli_passes_exact_scope(
    command, route, query, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GARRISON_ACCESS_TOKEN", "synthetic-business")
    query = {key: str(uuid4()) if value == "uuid" else value for key, value in query.items()}
    arguments = [*command.split(), "--output", str(tmp_path / "scoped.pdf")]
    for key, value in query.items():
        arguments.extend(("--" + key.replace("_", "-"), value))
    data = pdf_bytes("scoped output")

    def http(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET" and request.url.path == f"/api/v1{route}"
        assert dict(request.url.params) == query
        return httpx.Response(
            200,
            content=data,
            headers={
                "content-type": "application/pdf",
                "x-document-sha256": sha256(data).hexdigest(),
            },
        )

    code, result = cli(arguments, httpx.MockTransport(http))
    assert code == 0 and result["data"]["size_bytes"] == len(data)
