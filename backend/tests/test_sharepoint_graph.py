from __future__ import annotations

import hashlib
import json
import logging
import os
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from io import BytesIO
from pathlib import Path
from ssl import SSLCertVerificationError
from urllib.parse import parse_qs

import httpx
import pytest

from app.services import sharepoint_graph as graph
from app.services.sharepoint_graph import (
    RECOVERY_ATTEMPTS_FOLDER,
    GraphArchiveClient,
    GraphArchiveError,
    GraphItem,
    SharePointDestination,
)
from app.utils.secret_files import read_private_secret_file

TENANT = "10000000-0000-0000-0000-000000000001"
OTHER_TENANT = "10000000-0000-0000-0000-000000000099"
CLIENT = "10000000-0000-0000-0000-000000000002"
SITE = "example.sharepoint.com,site-id,web-id"
LIST = "library-id"
DRIVE = "b!document-drive"
ROOT = "archive-root"
SET = "d" * 32
NAME = f"{TENANT}--{CLIENT}.pdf"
PUBLIC_IP = "93.184.216.34"
TRANSFER_HOST = "example.sharepoint.com"
UPLOAD_URL = f"https://{TRANSFER_HOST}/up?credential=synthetic-upload"
DOWNLOAD_URL = f"https://{TRANSFER_HOST}/down?credential=synthetic-download"
TOKEN = "synthetic-token"
SECRET = "synthetic-client-secret"
EXPIRATION = "2099-01-01T00:00:00+00:00"
PDF = b"%PDF-synthetic bytes"
DRIVE_PATH = f"/v1.0/drives/{DRIVE}/items"
LIST_PATH = f"/v1.0/sites/{SITE}/lists/{LIST}/drive"


class DownloadStream(httpx.SyncByteStream):
    def __init__(
        self,
        contents: bytes,
        *,
        dropped: bool = False,
        canceled: bool = False,
    ) -> None:
        self.contents = contents
        self.dropped = dropped
        self.canceled = canceled
        self.closed = False

    def __iter__(self) -> Iterator[bytes]:
        yield self.contents[:4]
        if self.dropped:
            raise httpx.ReadError(DOWNLOAD_URL)
        if self.canceled:
            raise KeyboardInterrupt
        yield self.contents[4:]

    def close(self) -> None:
        self.closed = True


@dataclass
class GraphFixture:
    credential: Path
    purpose: str = "archive"
    contents: bytes = PDF
    expected_name: str = NAME
    recovery_folder: str = SET
    available: bool = False
    folder_exists: bool = False
    drive_status: int = 200
    drive_id: str = DRIVE
    download_url: str = DOWNLOAD_URL
    upload_url: str = UPLOAD_URL
    expiry: str = EXPIRATION
    destination_etag: int = 1
    drift_during_read: bool = False
    drop_first_download: bool = False
    cancel_download: bool = False
    invalid_certificate: bool = False
    lose_final_response: bool = False
    lose_first_fragment: bool = False
    next_range: str | None = None
    upload_status: int | None = None
    transfer_status: int | None = None
    resolve_addresses: tuple[str, ...] = (PUBLIC_IP,)
    pagination_cursor: str | None = None
    uploads: list[str] = field(default_factory=list)
    streams: list[DownloadStream] = field(default_factory=list)
    token_requests: int = 0
    sessions: int = 0
    download_requests: int = 0
    progress_requests: int = 0
    folder_creates: int = 0
    transfer_requests: int = 0
    uploaded: bytearray = field(default_factory=bytearray)
    retry_after: str | None = None

    @property
    def parent(self) -> str:
        return ROOT if self.purpose == "archive" else "recovery-set"

    @property
    def item(self) -> dict[str, object]:
        mime = "application/pdf" if self.purpose == "archive" else "application/octet-stream"
        return {
            "id": "stored-file",
            "name": self.expected_name,
            "parentReference": {"driveId": DRIVE, "id": self.parent},
            "eTag": f'"etag-{self.destination_etag}"',
            "file": {"mimeType": mime},
            "size": len(self.contents),
        }

    @property
    def folder(self) -> dict[str, object]:
        return {
            "id": "recovery-set",
            "name": self.recovery_folder,
            "parentReference": {"driveId": DRIVE, "id": ROOT},
            "folder": {},
        }

    @property
    def set_id(self) -> str | None:
        return None if self.purpose == "archive" else self.recovery_folder

    def connection(self, *, override_tenant: str = TENANT) -> GraphArchiveClient:
        return GraphArchiveClient(
            SharePointDestination(
                override_tenant,
                SITE,
                LIST,
                DRIVE,
                ROOT,
                "archive" if self.purpose == "archive" else "recovery",
            ),
            client_id=CLIENT,
            client_secret_file=str(self.credential),
            allowed_hosts=[TRANSFER_HOST],
            max_bytes=20 * 1024 * 1024,
            resolver=lambda host, _: self.resolve_addresses if host == TRANSFER_HOST else (),
            graph_transport=httpx.MockTransport(self.graph_request),
            transfer_transport=httpx.MockTransport(self.transfer_request),
        )

    def graph_request(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        assert "authorization" not in request.url.params
        if request.url.host == "login.microsoftonline.com":
            self.token_requests += 1
            assert request.method == "POST"
            assert "authorization" not in request.headers
            assert parse_qs(request.content.decode()) == {
                "grant_type": ["client_credentials"],
                "client_id": [CLIENT],
                "client_secret": [SECRET],
                "scope": ["https://graph.microsoft.com/.default"],
            }
            if path != f"/{TENANT}/oauth2/v2.0/token":
                return httpx.Response(400, json={"error_description": SECRET})
            return httpx.Response(
                200,
                json={"access_token": TOKEN, "expires_in": 3600, "token_type": "Bearer"},
            )
        assert request.url.host == "graph.microsoft.com"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        if path == LIST_PATH:
            return httpx.Response(
                self.drive_status,
                json={"id": self.drive_id, "driveType": "documentLibrary"},
            )
        if path == f"{DRIVE_PATH}/{ROOT}":
            return httpx.Response(
                200,
                json={"id": ROOT, "folder": {}, "parentReference": {"driveId": DRIVE}},
            )
        if path == f"{DRIVE_PATH}/{ROOT}:/{self.recovery_folder}":
            return (
                httpx.Response(200, json=self.folder) if self.folder_exists else httpx.Response(404)
            )
        if request.method == "POST" and path == f"{DRIVE_PATH}/{ROOT}/children":
            assert self.purpose == "recovery"
            self.folder_creates += 1
            assert json.loads(request.content) == {
                "name": self.recovery_folder,
                "folder": {},
                "@microsoft.graph.conflictBehavior": "fail",
            }
            self.folder_exists = True
            return httpx.Response(201, json=self.folder)
        if path == f"{DRIVE_PATH}/{ROOT}/children":
            response: dict[str, object] = {"value": [self.folder] if self.folder_exists else []}
            if self.pagination_cursor is not None:
                response["@odata.nextLink"] = self.pagination_cursor
            return httpx.Response(200, json=response)
        if path == f"{DRIVE_PATH}/{self.parent}/children":
            assert self.recovery_folder == RECOVERY_ATTEMPTS_FOLDER
            assert request.url.params["$top"] == "1"
            assert request.url.params["$orderby"] == "name desc"
            return httpx.Response(200, json={"value": [self.item] if self.available else []})
        if path == f"{DRIVE_PATH}/{self.parent}:/{self.expected_name}":
            return httpx.Response(200, json=self.item) if self.available else httpx.Response(404)
        if path == f"{DRIVE_PATH}/{self.parent}:/{self.expected_name}:/createUploadSession":
            self.sessions += 1
            assert request.method == "POST"
            assert json.loads(request.content) == {
                "item": {
                    "@microsoft.graph.conflictBehavior": "fail",
                    "name": self.expected_name,
                },
            }
            if self.upload_status is not None:
                return httpx.Response(self.upload_status, content=b"Untrusted provider details")
            return httpx.Response(
                200,
                json={"uploadUrl": self.upload_url, "expirationDateTime": self.expiry},
            )
        if path == f"{DRIVE_PATH}/stored-file/content":
            self.download_requests += 1
            logging.getLogger("httpcore.http11").debug(DOWNLOAD_URL)
            return httpx.Response(302, headers={"location": self.download_url})
        raise AssertionError("Unexpected synthetic Graph request")

    def transfer_request(self, request: httpx.Request) -> httpx.Response:
        self.transfer_requests += 1
        assert request.url.host == PUBLIC_IP
        assert request.headers["host"] == TRANSFER_HOST
        assert request.extensions["sni_hostname"] == TRANSFER_HOST
        assert not ({"authorization", "cookie", "proxy-authorization"} & request.headers.keys())
        assert request.headers["accept-encoding"] == "identity"
        if self.invalid_certificate:
            raise httpx.ConnectError(UPLOAD_URL) from SSLCertVerificationError(SECRET)
        if self.transfer_status is not None:
            headers = {"request-id": CLIENT, "retry-after": self.retry_after or "0"}
            return httpx.Response(self.transfer_status, headers=headers)
        if request.url.path == "/down":
            assert request.method == "GET"
            assert request.url.params["credential"] == "synthetic-download"
            if self.drift_during_read:
                self.destination_etag += 1
            stream = DownloadStream(
                self.contents,
                dropped=self.drop_first_download and not self.streams,
                canceled=self.cancel_download,
            )
            self.streams.append(stream)
            return httpx.Response(
                200,
                stream=stream,
                headers={"content-type": "application/octet-stream"},
            )
        assert request.url.path == "/up"
        assert request.url.params["credential"] == "synthetic-upload"
        if request.method == "GET":
            self.progress_requests += 1
            return httpx.Response(
                200,
                json={
                    "nextExpectedRanges": [f"{len(self.uploaded)}-"],
                    "expirationDateTime": EXPIRATION,
                },
            )
        assert request.method == "PUT"
        assert "transfer-encoding" not in request.headers
        assert request.headers["content-length"] == str(len(request.content))
        end = len(self.uploaded) + len(request.content)
        expected_range = f"bytes {len(self.uploaded)}-{end - 1}/{len(self.contents)}"
        assert request.headers["content-range"] == expected_range
        self.uploads.append(expected_range)
        self.uploaded.extend(request.content)
        if end < len(self.contents):
            if self.lose_first_fragment and end == graph._UPLOAD_CHUNK:
                raise httpx.ReadError(UPLOAD_URL)
            return httpx.Response(
                202,
                json={
                    "nextExpectedRanges": [self.next_range or f"{end}-"],
                    "expirationDateTime": EXPIRATION,
                },
            )
        self.available = True
        assert bytes(self.uploaded) == self.contents
        if self.lose_final_response:
            raise httpx.ReadError(UPLOAD_URL)
        return httpx.Response(201, json=self.item)


@pytest.fixture
def provider(tmp_path: Path) -> GraphFixture:
    credential = tmp_path / "client-secret"
    credential.write_text(SECRET, encoding="ascii")
    credential.chmod(0o600)
    return GraphFixture(credential)


@pytest.fixture(autouse=True)
def fast_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(graph, "sleep", lambda _: None)


def upload(
    client: GraphArchiveClient,
    provider: GraphFixture,
    contents: bytes | None = None,
) -> GraphItem:
    raw = provider.contents if contents is None else contents
    return client.upload_verified(
        provider.expected_name,
        BytesIO(raw),
        size=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
        mime_type="application/pdf" if provider.purpose == "archive" else None,
        set_id=provider.set_id,
    )


@pytest.mark.parametrize("lost_final", [False, True])
def test_archive_upload_stable_retry_verifies_full_bytes(
    provider: GraphFixture,
    lost_final: bool,
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider.lose_final_response = lost_final
    with caplog.at_level(logging.DEBUG), provider.connection() as client:
        client.check_destination()
        receipt = upload(client, provider)
        confirmed = upload(client, provider)
        restored = BytesIO()
        assert (
            client.read_verified(
                receipt,
                restored,
                size=len(PDF),
                sha256=hashlib.sha256(PDF).hexdigest(),
                mime_type="application/pdf",
            )
            == confirmed
        )
    assert restored.getvalue() == PDF
    assert receipt.item_id == "stored-file"
    assert provider.token_requests == 1
    assert provider.sessions == 1
    assert provider.uploads == [f"bytes 0-{len(PDF) - 1}/{len(PDF)}"]
    assert provider.download_requests == 3
    assert all(stream.closed for stream in provider.streams)
    assert all(marker not in caplog.text for marker in (SECRET, TOKEN, DOWNLOAD_URL, UPLOAD_URL))


def test_multirange_upload_reconciles_unacknowledged_first_fragment(provider: GraphFixture) -> None:
    provider.contents = PDF + b"x" * graph._UPLOAD_CHUNK
    provider.lose_first_fragment = True
    with provider.connection() as client:
        item = upload(client, provider)
    assert item.size == len(provider.contents)
    assert provider.progress_requests == 1
    assert provider.uploads == [
        f"bytes 0-{graph._UPLOAD_CHUNK - 1}/{item.size}",
        f"bytes {graph._UPLOAD_CHUNK}-{item.size - 1}/{item.size}",
    ]


def test_invalid_provider_range_blocks_next_write(provider: GraphFixture) -> None:
    provider.contents = PDF + b"x" * graph._UPLOAD_CHUNK
    provider.next_range = "3-"
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_INVALID_UPLOAD_RANGE",
        ),
    ):
        upload(client, provider)
    assert len(provider.uploads) == 1
    assert not provider.available


def test_conflicting_content_is_not_replaced(provider: GraphFixture) -> None:
    provider.available = True
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="ARCHIVE_DESTINATION_CONFLICT",
        ),
    ):
        upload(client, provider, PDF[:-1] + b"!")
    assert provider.sessions == 0
    assert provider.uploads == []


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (401, "BLOCKED_DESTINATION_PERMISSION"),
        (403, "BLOCKED_DESTINATION_PERMISSION"),
        (413, "GRAPH_FILE_LIMIT"),
        (507, "GRAPH_DESTINATION_QUOTA"),
    ],
)
def test_permanent_upload_failures_do_not_retry(
    provider: GraphFixture,
    status: int,
    code: str,
) -> None:
    provider.upload_status = status
    with provider.connection() as client, pytest.raises(GraphArchiveError, match=code):
        upload(client, provider)
    assert provider.sessions == 1
    assert provider.transfer_requests == 0


def test_wrong_tenant_and_ungranted_or_changed_library_fail_closed(provider: GraphFixture) -> None:
    with (
        provider.connection(override_tenant=OTHER_TENANT) as client,
        pytest.raises(
            GraphArchiveError,
            match="BLOCKED_DESTINATION_PERMISSION",
        ) as error,
    ):
        client.check_destination()
    assert SECRET not in str(error.value)
    for status in (403, 404):
        provider.drive_status = status
        with (
            provider.connection() as client,
            pytest.raises(GraphArchiveError, match="BLOCKED_DESTINATION_PERMISSION"),
        ):
            client.check_destination()
    provider.drive_status = 200
    provider.drive_id = "unrelated-library"
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_DESTINATION_IDENTITY_CHANGED",
        ),
    ):
        client.check_destination()
    assert provider.sessions == 0
    assert provider.transfer_requests == 0


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://example.sharepoint.com/x",
        "https://another.sharepoint.com/x",
        "https://user@example.sharepoint.com/x",
        "https://example.sharepoint.com:444/x",
        "https://example.sharepoint.com/x#fragment",
        "https://example.sharepoint.com./x",
    ],
)
def test_unapproved_preauthenticated_upload_url_is_never_requested(
    provider: GraphFixture,
    bad_url: str,
) -> None:
    provider.upload_url = bad_url
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_UNTRUSTED_TRANSFER_URL",
        ) as error,
    ):
        upload(client, provider)
    assert provider.transfer_requests == 0
    assert bad_url not in str(error.value)


@pytest.mark.parametrize("address", ["127.0.0.1", "10.1.2.3", "169.254.1.1", "::1", "224.0.0.1"])
def test_dns_disallowed_even_when_exact_transfer_host_is_approved(
    provider: GraphFixture,
    address: str,
) -> None:
    provider.resolve_addresses = (PUBLIC_IP, address)
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_UNTRUSTED_TRANSFER_URL",
        ),
    ):
        upload(client, provider)
    assert provider.transfer_requests == 0


def test_download_retried_from_start_and_followup_redirect_is_rejected(
    provider: GraphFixture,
) -> None:
    provider.available = True
    provider.drop_first_download = True
    with provider.connection() as client:
        item = client.lookup_by_name(NAME)
        assert item is not None
        sink = BytesIO()
        client.read_verified(
            item,
            sink,
            size=len(PDF),
            sha256=hashlib.sha256(PDF).hexdigest(),
            mime_type="application/pdf",
        )
        assert sink.getvalue() == PDF
        assert len(provider.streams) == 2
        assert all(stream.closed for stream in provider.streams)
        provider.transfer_status = 302
        prior = provider.transfer_requests
        with pytest.raises(GraphArchiveError, match="GRAPH_UNEXPECTED_RESPONSE"):
            client.read_verified(
                item,
                sink,
                size=len(PDF),
                sha256=hashlib.sha256(PDF).hexdigest(),
                mime_type="application/pdf",
            )
        assert provider.transfer_requests == prior + 1
        assert sink.getvalue() == b""


def test_cancellation_closes_stream_and_clears_output(provider: GraphFixture) -> None:
    provider.available = True
    provider.cancel_download = True
    with provider.connection() as client:
        item = client.lookup_by_name(NAME)
        assert item is not None
        sink = BytesIO()
        with pytest.raises(KeyboardInterrupt):
            client.read_verified(
                item,
                sink,
                size=len(PDF),
                sha256=hashlib.sha256(PDF).hexdigest(),
                mime_type="application/pdf",
            )
        assert sink.getvalue() == b""
    assert provider.transfer_requests == 1
    assert provider.streams[0].closed


def test_invalid_tls_certificate_is_not_retried_or_disclosed(provider: GraphFixture) -> None:
    provider.invalid_certificate = True
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_TLS_VALIDATION_FAILED",
        ) as error,
    ):
        upload(client, provider)
    assert provider.transfer_requests == 1
    assert UPLOAD_URL not in str(error.value)
    assert SECRET not in str(error.value)
    assert error.value.__suppress_context__


def test_download_rejects_changed_etag_and_forged_parent(provider: GraphFixture) -> None:
    provider.available = True
    provider.drift_during_read = True
    with provider.connection() as client:
        item = client.lookup_by_name(NAME)
        assert item is not None
        sink = BytesIO()
        for expected in (replace(item, parent_id="foreign-parent"), item):
            with pytest.raises(GraphArchiveError, match="GRAPH_DESTINATION_IDENTITY_CHANGED"):
                client.read_verified(
                    expected,
                    sink,
                    size=len(PDF),
                    sha256=hashlib.sha256(PDF).hexdigest(),
                    mime_type="application/pdf",
                )
            assert sink.getvalue() == b""
    assert provider.download_requests == 1
    assert provider.streams[0].closed


def test_retry_after_and_exhaustion_are_bounded(
    provider: GraphFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays: list[float] = []
    monkeypatch.setattr(graph, "sleep", delays.append)
    monkeypatch.setattr(graph, "uniform", lambda _low, _high: 0.2)
    provider.available = True
    provider.transfer_status = 429
    provider.retry_after = "2"
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_TEMPORARILY_UNAVAILABLE",
        ) as error,
    ):
        upload(client, provider)
    assert provider.transfer_requests == 5
    assert delays == [2, 2, 2, 2]
    assert error.value.correlation_id == CLIENT
    assert error.value.status == 429


def test_recovery_uses_exact_set_folder_and_size_limited_unknown_hash(
    provider: GraphFixture,
) -> None:
    provider.purpose = "recovery"
    provider.contents = b"synthetic encrypted content"
    provider.expected_name = "database.dump.enc"
    with provider.connection() as client:
        assert client.list_sets() == ()
        item = upload(client, provider)
        assert client.list_sets() == (SET,)
        assert client.lookup_by_name(provider.expected_name, set_id=SET) == item
        assert client.read_content(item, None, limit=item.size) == (
            hashlib.sha256(provider.contents).hexdigest()
        )
        with pytest.raises(GraphArchiveError, match="GRAPH_FILE_LIMIT"):
            client.read_content(item, None, limit=item.size - 1)
        with pytest.raises(GraphArchiveError, match="GRAPH_INVALID_IDENTIFIER"):
            client.lookup_by_name("../database.dump.enc", set_id=SET)
        with pytest.raises(GraphArchiveError, match="GRAPH_INVALID_IDENTIFIER"):
            client.lookup_by_name(provider.expected_name, set_id="../foreign")
        provider.pagination_cursor = "https://graph.microsoft.com/v1.0/drives/foreign/items"
        with pytest.raises(GraphArchiveError, match="GRAPH_DESTINATION_IDENTITY_CHANGED"):
            client.list_sets()
    assert provider.folder_creates == 1
    assert provider.sessions == 1


def test_latest_scheduled_attempt_uses_bounded_approved_folder_listing(
    provider: GraphFixture,
) -> None:
    provider.purpose = "recovery"
    provider.recovery_folder = RECOVERY_ATTEMPTS_FOLDER
    provider.contents = b"synthetic signed receipt"
    provider.expected_name = f"attempt-20261201123456000000-{'a' * 64}.json"
    with provider.connection() as client:
        assert client.latest_recovery_attempt() is None
        item = upload(client, provider)
        assert client.latest_recovery_attempt() == item
        provider.expected_name = "unexpected.json"
        with pytest.raises(GraphArchiveError, match="GRAPH_INVALID_IDENTIFIER"):
            client.latest_recovery_attempt()


def test_secret_file_mode_owner_symlink_and_fifo_fail_closed(provider: GraphFixture) -> None:
    provider.credential.chmod(0o400)
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_CREDENTIAL_FILE_INVALID",
        ),
    ):
        client.check_destination()
    assert provider.token_requests == 0
    provider.credential.chmod(0o600)
    with pytest.raises(ValueError, match="wrong owner"):
        read_private_secret_file(
            str(provider.credential),
            setting_name="SHAREPOINT_CLIENT_SECRET",
            expected_owner=os.geteuid() + 1,
            exact_mode=0o600,
        )
    link = provider.credential.parent / "credential-link"
    link.symlink_to(provider.credential)
    pipe = provider.credential.parent / "credential-fifo"
    os.mkfifo(pipe, 0o600)
    for invalid in (link, pipe):
        with pytest.raises(ValueError, match="regular file"):
            read_private_secret_file(
                str(invalid),
                setting_name="SHAREPOINT_CLIENT_SECRET",
                expected_owner=os.geteuid(),
                exact_mode=0o600,
            )


def test_expired_upload_session_never_sends_bytes(provider: GraphFixture) -> None:
    provider.expiry = "2000-01-01T00:00:00+00:00"
    with (
        provider.connection() as client,
        pytest.raises(
            GraphArchiveError,
            match="GRAPH_UPLOAD_SESSION_EXPIRED",
        ),
    ):
        upload(client, provider)
    assert provider.transfer_requests == 0
