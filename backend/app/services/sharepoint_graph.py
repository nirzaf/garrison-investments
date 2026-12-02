"""Fixed-library Graph transport for isolated archive and backup operators."""

from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import math
import os
import re
import socket
from collections.abc import Callable, Collection, Iterator
from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from queue import Empty, Queue
from random import uniform
from ssl import SSLCertVerificationError
from threading import Thread
from time import monotonic, sleep
from typing import Any, BinaryIO, Literal, Self

import httpx

from app.utils.secret_files import read_private_secret_file

_GRAPH = "https://graph.microsoft.com/v1.0"
_IDENTITY = "https://login.microsoftonline.com"
_UUID = r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}"
_ITEM_ID = r"[A-Za-z0-9_!.\-]{1,255}"
_HOST = r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
_DIGEST = r"[a-f0-9]{64}"
_SET_ID = r"[a-f0-9]{32}"
_RECOVERY_NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"
RECOVERY_ATTEMPTS_FOLDER = "0" * 32
_PDF = "application/pdf"
_BLOCK = 1024 * 1024
_UPLOAD_CHUNK = 10 * _BLOCK
_MAX_FILE = 250_000_000_000
_MAX_JSON = _BLOCK
_MAX_ENUMERATION = 10_000
_PAGE_SIZE = 100
_ATTEMPTS = 5
_ITEM_FIELDS = "id,name,parentReference,eTag,size,file,folder,sharepointIds,remoteItem"
_private_request = ContextVar("sharepoint_private_request", default=False)


class GraphArchiveError(Exception):
    """Safe operator error. Provider payloads, URLs and credentials stay private."""

    def __init__(
        self, code: str, *, status: int | None = None, correlation_id: str | None = None
    ) -> None:
        self.code = code
        self.status = status
        self.correlation_id = correlation_id
        details = f" (HTTP {status})" if status is not None else ""
        if correlation_id is not None:
            details += f" (request {correlation_id})"
        super().__init__(code + details)


class _Transient(GraphArchiveError):
    def __init__(self, *, retry_after: float = 0, **kwargs: Any) -> None:
        self.retry_after = retry_after
        super().__init__("GRAPH_TEMPORARILY_UNAVAILABLE", **kwargs)


@dataclass(frozen=True, slots=True)
class SharePointDestination:
    tenant_id: str
    site_id: str
    list_id: str
    drive_id: str
    root_item_id: str
    purpose: Literal["archive", "recovery"]

    def __post_init__(self) -> None:
        for value, pattern in (
            (self.tenant_id, _UUID),
            (self.site_id, r"[A-Za-z0-9.,-]{1,255}"),
            (self.list_id, r"[A-Za-z0-9_-]{1,128}"),
            (self.drive_id, _ITEM_ID),
            (self.root_item_id, _ITEM_ID),
        ):
            _identifier(value, pattern)
        if self.purpose not in {"archive", "recovery"}:
            raise GraphArchiveError("GRAPH_INVALID_CONFIGURATION")


@dataclass(frozen=True, slots=True)
class GraphItem:
    item_id: str
    name: str
    parent_id: str
    drive_id: str
    etag: str
    size: int
    mime_type: str
    set_id: str | None = None


@dataclass(frozen=True, slots=True)
class _UploadSession:
    url: httpx.URL = field(repr=False)
    expires_at: datetime


class _PrivateTraceFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not _private_request.get()


@contextmanager
def _private_trace() -> Iterator[None]:
    # HTTPTransport avoids httpx's request URL logging. httpcore can still log
    # raw response headers at DEBUG, including a preauthenticated Location.
    loggers = tuple(logging.getLogger(name) for name in ("httpcore.connection", "httpcore.http11"))
    trace_filter = _PrivateTraceFilter()
    state = _private_request.set(True)
    for logger in loggers:
        logger.addFilter(trace_filter)
    try:
        yield
    finally:
        for logger in loggers:
            logger.removeFilter(trace_filter)
        _private_request.reset(state)


def _identifier(value: object, pattern: str) -> str:
    if not isinstance(value, str) or value in {".", ".."} or not re.fullmatch(pattern, value):
        raise GraphArchiveError("GRAPH_INVALID_IDENTIFIER")
    return value


def _remaining(deadline: float) -> float:
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise GraphArchiveError("GRAPH_OPERATION_DEADLINE")
    return seconds


def _retry_after(raw: str | None) -> float:
    if not raw or len(raw) > 100:
        return 0
    try:
        if re.fullmatch(r"[0-9]{1,12}", raw):
            return float(raw)
        timestamp = parsedate_to_datetime(raw)
        if timestamp.tzinfo is not None:
            return max(0.0, (timestamp - datetime.now(UTC)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        pass
    return 0


def _pause(error: _Transient, attempt: int, deadline: float) -> None:
    delay = max(error.retry_after, uniform(0.1, 0.3) * 2**attempt)
    if delay >= _remaining(deadline):
        raise GraphArchiveError("GRAPH_OPERATION_DEADLINE") from None
    sleep(delay)


def _retry[T](operation: Callable[[], T], deadline: float) -> T:
    for attempt in range(_ATTEMPTS):
        try:
            return operation()
        except _Transient as error:
            if attempt == _ATTEMPTS - 1:
                raise
            _pause(error, attempt, deadline)
    raise AssertionError("unreachable")


def _status(response: httpx.Response, allowed: Collection[int]) -> int:
    status = response.status_code
    if status in allowed:
        return status
    correlation_id = response.headers.get("request-id")
    correlation_id = (
        correlation_id if correlation_id and re.fullmatch(_UUID, correlation_id) else None
    )
    if status in {408, 429} or 500 <= status < 600 and status != 507:
        raise _Transient(
            status=status,
            correlation_id=correlation_id,
            retry_after=_retry_after(response.headers.get("retry-after")),
        )
    code = {
        401: "BLOCKED_DESTINATION_PERMISSION",
        403: "BLOCKED_DESTINATION_PERMISSION",
        409: "ARCHIVE_DESTINATION_CONFLICT",
        413: "GRAPH_FILE_LIMIT",
        507: "GRAPH_DESTINATION_QUOTA",
    }.get(status, "GRAPH_UNEXPECTED_RESPONSE")
    raise GraphArchiveError(code, status=status, correlation_id=correlation_id)


def _json(response: httpx.Response, deadline: float) -> dict[str, Any]:
    body = bytearray()
    for block in _response_blocks(response):
        _remaining(deadline)
        if len(body) + len(block) > _MAX_JSON:
            raise GraphArchiveError("GRAPH_RESPONSE_LIMIT")
        body.extend(block)
    try:
        value = json.loads(body)
    except (ValueError, UnicodeError, RecursionError):
        raise GraphArchiveError("GRAPH_INVALID_RESPONSE") from None
    if not isinstance(value, dict):
        raise GraphArchiveError("GRAPH_INVALID_RESPONSE")
    return value


def _response_blocks(response: httpx.Response) -> Iterator[bytes]:
    if response.headers.get("content-encoding", "identity").lower() != "identity":
        raise GraphArchiveError("GRAPH_INVALID_RESPONSE")
    if response.is_stream_consumed:
        # MockTransport may supply a response body already materialized by the fixture.
        yield response.content
    else:
        yield from response.iter_raw()


def _public_ips(host: str, deadline: float) -> tuple[str, ...]:
    results: Queue[tuple[str, ...]] = Queue(maxsize=1)

    def resolve() -> None:
        try:
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            results.put(tuple(dict.fromkeys(str(address[4][0]) for address in addresses)))
        except OSError:
            results.put(())

    Thread(target=resolve, daemon=True).start()
    try:
        return results.get(timeout=min(10, _remaining(deadline)))
    except Empty:
        raise GraphArchiveError("GRAPH_HOST_RESOLUTION_FAILED") from None


class GraphArchiveClient:
    """Synchronous, fixed-scope, create-only transport. One transfer per operator."""

    def __init__(
        self,
        destination: SharePointDestination,
        *,
        client_id: str,
        client_secret_file: str,
        allowed_hosts: Collection[str],
        max_bytes: int,
        deadline_seconds: float = 900,
        expires_at: float | None = None,
        graph_transport: httpx.BaseTransport | None = None,
        transfer_transport: httpx.BaseTransport | None = None,
        resolver: Callable[[str, float], tuple[str, ...]] = _public_ips,
    ) -> None:
        self.destination = destination
        self._client_id = _identifier(client_id, _UUID)
        self._client_secret_file = client_secret_file
        self._allowed_hosts = frozenset(_identifier(host, _HOST) for host in allowed_hosts)
        if (
            not self._allowed_hosts
            or len(self._allowed_hosts) > 32
            or type(max_bytes) is not int
            or not 0 < max_bytes <= _MAX_FILE
            or not math.isfinite(deadline_seconds)
            or deadline_seconds <= 0
            or destination.purpose == "archive"
            and deadline_seconds > 900
        ):
            raise GraphArchiveError("GRAPH_INVALID_CONFIGURATION")
        self._max_bytes = max_bytes
        self._deadline_seconds = deadline_seconds
        self._expires_at_monotonic = expires_at
        self._resolver = resolver
        self._graph_transport = graph_transport or httpx.HTTPTransport(trust_env=False)
        self._transfer_transport = transfer_transport or httpx.HTTPTransport(
            trust_env=False, limits=httpx.Limits(max_connections=1, max_keepalive_connections=0)
        )
        self._token: str | None = None
        self._refresh_at = 0.0
        self._site_list = f"/sites/{destination.site_id}/lists/{destination.list_id}"
        self._drive_items = f"/drives/{destination.drive_id}/items"

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self._token = None
        self._refresh_at = 0
        try:
            self._graph_transport.close()
        finally:
            self._transfer_transport.close()

    def _deadline(self) -> float:
        deadline = monotonic() + self._deadline_seconds
        if self._expires_at_monotonic is not None:
            return min(deadline, self._expires_at_monotonic)
        return deadline

    @contextmanager
    def _request(
        self,
        transport: httpx.BaseTransport,
        method: str,
        url: httpx.URL,
        deadline: float,
        *,
        headers: dict[str, str] | None = None,
        sni_hostname: str | None = None,
        data: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
        content: Iterator[bytes] | None = None,
    ) -> Iterator[httpx.Response]:
        seconds = _remaining(deadline)
        timeout = httpx.Timeout(
            connect=min(seconds, 10),
            read=min(seconds, 60),
            write=min(seconds, 60),
            pool=min(seconds, 10),
        )
        extensions: dict[str, Any] = {"timeout": timeout.as_dict()}
        if sni_hostname is not None:
            extensions["sni_hostname"] = sni_hostname
        request = httpx.Request(
            method,
            url,
            headers={"Accept-Encoding": "identity", **(headers or {})},
            data=data,
            json=payload,
            content=content,
            extensions=extensions,
        )
        with _private_trace():
            try:
                response = transport.handle_request(request)
                with closing(response):
                    response.request = request
                    yield response
            except httpx.TransportError as error:
                if isinstance(error, httpx.ConnectError) and _tls_validation_failure(error):
                    raise GraphArchiveError("GRAPH_TLS_VALIDATION_FAILED") from None
                raise _Transient() from None

    def _access_token(self, deadline: float) -> str:
        if self._token is not None and monotonic() < self._refresh_at:
            return self._token

        def acquire() -> tuple[str, int]:
            try:
                secret = read_private_secret_file(
                    self._client_secret_file,
                    setting_name="SHAREPOINT_CLIENT_SECRET",
                    expected_owner=os.geteuid(),
                    exact_mode=0o600,
                )
            except (ValueError, OSError):
                raise GraphArchiveError("GRAPH_CREDENTIAL_FILE_INVALID") from None
            url = httpx.URL(f"{_IDENTITY}/{self.destination.tenant_id}/oauth2/v2.0/token")
            with self._request(
                self._graph_transport,
                "POST",
                url,
                deadline,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": secret,
                    "scope": "https://graph.microsoft.com/.default",
                },
            ) as response:
                if response.status_code == 400:
                    raise GraphArchiveError("BLOCKED_DESTINATION_PERMISSION", status=400)
                _status(response, {200})
                result = _json(response, deadline)
            token, expiry = result.get("access_token"), result.get("expires_in")
            if (
                not isinstance(token, str)
                or not re.fullmatch(r"[A-Za-z0-9._~+/=\-]{1,32768}", token)
                or str(result.get("token_type", "")).lower() != "bearer"
                or type(expiry) is not int
                or not 0 < expiry <= 86_400
            ):
                raise GraphArchiveError("GRAPH_INVALID_TOKEN_RESPONSE")
            return token, expiry

        issued = monotonic()
        self._token, expiry = _retry(acquire, deadline)
        self._refresh_at = issued + expiry - min(120, expiry / 2)
        return self._token

    @contextmanager
    def _graph(
        self, method: str, path: str, deadline: float, *, payload: dict[str, Any] | None = None
    ) -> Iterator[httpx.Response]:
        headers = {"Authorization": f"Bearer {self._access_token(deadline)}"}
        with self._request(
            self._graph_transport,
            method,
            httpx.URL(_GRAPH + path),
            deadline,
            headers=headers,
            payload=payload,
        ) as response:
            yield response

    def _metadata(
        self, path: str, deadline: float, *, missing: bool = False
    ) -> dict[str, Any] | None:
        def read() -> dict[str, Any] | None:
            with self._graph("GET", path, deadline) as response:
                if missing and response.status_code == 404:
                    return None
                _status(response, {200})
                return _json(response, deadline)

        return _retry(read, deadline)

    def _trusted_url(self, raw: object) -> httpx.URL:
        if not isinstance(raw, str) or not 0 < len(raw) <= 16_384 or not raw.isascii():
            raise GraphArchiveError("GRAPH_UNTRUSTED_TRANSFER_URL")
        try:
            if "\\" in raw or any(ord(char) <= 32 or ord(char) == 127 for char in raw):
                raise ValueError
            url = httpx.URL(raw)
            if (
                url.scheme != "https"
                or url.host not in self._allowed_hosts
                or url.port not in (None, 443)
                or url.userinfo
                or url.fragment
            ):
                raise ValueError
        except (httpx.InvalidURL, ValueError):
            raise GraphArchiveError("GRAPH_UNTRUSTED_TRANSFER_URL") from None
        return url

    @contextmanager
    def _transfer(
        self,
        method: str,
        url: httpx.URL,
        deadline: float,
        *,
        headers: dict[str, str] | None = None,
        content: Iterator[bytes] | None = None,
    ) -> Iterator[httpx.Response]:
        addresses = self._resolver(url.host, deadline)
        if not addresses:
            raise GraphArchiveError("GRAPH_HOST_RESOLUTION_FAILED")
        try:
            parsed = tuple(ipaddress.ip_address(address) for address in addresses)
        except ValueError:
            raise GraphArchiveError("GRAPH_UNTRUSTED_TRANSFER_URL") from None
        if any(
            not address.is_global
            or address.is_multicast
            or address.is_reserved
            or isinstance(address, ipaddress.IPv6Address)
            and address.scope_id is not None
            for address in parsed
        ):
            raise GraphArchiveError("GRAPH_UNTRUSTED_TRANSFER_URL")
        # Pin the validated IP for this request. Preserve the tenant host for
        # TLS verification and HTTP routing. Transfer connections are not pooled.
        address = parsed[0]
        with self._request(
            self._transfer_transport,
            method,
            url.copy_with(host=str(address)),
            deadline,
            sni_hostname=url.host,
            headers={"Host": url.host, **(headers or {})},
            content=content,
        ) as response:
            yield response

    def check_destination(self) -> None:
        self._check_destination(self._deadline())

    def _check_destination(self, deadline: float) -> None:
        drive = self._metadata(
            f"{self._site_list}/drive?$select=id,driveType", deadline, missing=True
        )
        if drive is None:
            raise GraphArchiveError("BLOCKED_DESTINATION_PERMISSION", status=404)
        if (
            drive.get("id") != self.destination.drive_id
            or drive.get("driveType") != "documentLibrary"
        ):
            raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")
        root = self._metadata(
            f"{self._drive_items}/{self.destination.root_item_id}?$select={_ITEM_FIELDS}",
            deadline,
            missing=True,
        )
        if root is None:
            raise GraphArchiveError("BLOCKED_DESTINATION_PERMISSION", status=404)
        parent = root.get("parentReference")
        sharepoint = root.get("sharepointIds")
        root_scope = (
            isinstance(parent, dict)
            and parent.get("driveId") == self.destination.drive_id
            or not parent
            and isinstance(sharepoint, dict)
            and sharepoint.get("listId") == self.destination.list_id
            and sharepoint.get("tenantId") == self.destination.tenant_id
        )
        if (
            root.get("id") != self.destination.root_item_id
            or not isinstance(root.get("folder"), dict)
            or not root_scope
        ):
            raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")

    def _name(self, name: str, set_id: str | None) -> str:
        if self.destination.purpose == "archive" and set_id is None:
            return _identifier(name, rf"{_UUID}--{_UUID}\.pdf")
        if self.destination.purpose == "recovery" and set_id is not None:
            _identifier(set_id, _SET_ID)
            name = _identifier(name, _RECOVERY_NAME)
            if name.endswith("."):
                raise GraphArchiveError("GRAPH_INVALID_IDENTIFIER")
            return name
        raise GraphArchiveError("GRAPH_INVALID_IDENTIFIER")

    def _reference(self, row: dict[str, Any], name: str, parent_id: str) -> str:
        parent = row.get("parentReference")
        if (
            row.get("name") != name
            or not isinstance(parent, dict)
            or parent.get("id") != parent_id
            or parent.get("driveId") != self.destination.drive_id
            or row.get("remoteItem") is not None
        ):
            raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")
        return _identifier(row.get("id"), _ITEM_ID)

    def _item(
        self, row: dict[str, Any], name: str, parent_id: str, set_id: str | None
    ) -> GraphItem:
        item_id = self._reference(row, name, parent_id)
        etag, size, file = row.get("eTag"), row.get("size"), row.get("file")
        mime = file.get("mimeType") if isinstance(file, dict) else None
        if (
            not isinstance(etag, str)
            or not 0 < len(etag) <= 512
            or not etag.isascii()
            or any(not char.isprintable() for char in etag)
            or type(size) is not int
            or size < 1
            or not isinstance(mime, str)
            or not re.fullmatch(r"[a-z0-9.+\-]{1,64}/[a-z0-9.+\-]{1,64}", mime)
            or row.get("folder") is not None
        ):
            raise GraphArchiveError("GRAPH_INVALID_RESPONSE")
        return GraphItem(
            item_id, name, parent_id, self.destination.drive_id, etag, size, mime, set_id
        )

    def _lookup(self, parent_id: str, name: str, deadline: float) -> dict[str, Any] | None:
        return self._metadata(
            f"{self._drive_items}/{parent_id}:/{name}?$select={_ITEM_FIELDS}",
            deadline,
            missing=True,
        )

    def _set_parent(self, set_id: str, deadline: float, *, create: bool = False) -> str | None:
        _identifier(set_id, _SET_ID)
        if self.destination.purpose != "recovery":
            raise GraphArchiveError("GRAPH_INVALID_IDENTIFIER")
        root = self.destination.root_item_id

        def resolve() -> dict[str, Any] | None:
            row = self._lookup(root, set_id, deadline)
            if row is not None or not create:
                return row
            with self._graph(
                "POST",
                f"{self._drive_items}/{root}/children",
                deadline,
                payload={"name": set_id, "folder": {}, "@microsoft.graph.conflictBehavior": "fail"},
            ) as response:
                if _status(response, {201, 409}) == 201:
                    return _json(response, deadline)
            row = self._lookup(root, set_id, deadline)
            if row is None:
                raise GraphArchiveError("ARCHIVE_DESTINATION_CONFLICT")
            return row

        row = _retry(resolve, deadline)
        if row is None:
            return None
        if not isinstance(row.get("folder"), dict) or row.get("file") is not None:
            raise GraphArchiveError("ARCHIVE_DESTINATION_CONFLICT")
        return self._reference(row, set_id, root)

    def _parent(self, set_id: str | None, deadline: float, *, create: bool = False) -> str | None:
        if set_id is None:
            return self.destination.root_item_id
        return self._set_parent(set_id, deadline, create=create)

    def _lookup_item(
        self,
        parent_id: str,
        name: str,
        set_id: str | None,
        deadline: float,
    ) -> GraphItem | None:
        row = self._lookup(parent_id, name, deadline)
        return self._item(row, name, parent_id, set_id) if row is not None else None

    def lookup_by_name(self, name: str, *, set_id: str | None = None) -> GraphItem | None:
        self._name(name, set_id)
        deadline = self._deadline()
        self._check_destination(deadline)
        parent_id = self._parent(set_id, deadline)
        if parent_id is None:
            return None
        return self._lookup_item(parent_id, name, set_id, deadline)

    def _children(self, parent_id: str, limit: int, deadline: float) -> Iterator[dict[str, Any]]:
        if type(limit) is not int or not 0 < limit <= _MAX_ENUMERATION:
            raise GraphArchiveError("GRAPH_ENUMERATION_LIMIT")
        base = f"{self._drive_items}/{parent_id}/children"
        page_size = min(limit, _PAGE_SIZE)
        path = f"{base}?$top={page_size}&$select={_ITEM_FIELDS}"
        seen: set[str] = set()
        remaining = limit
        while path:
            if remaining == 0 or len(seen) > limit or path in seen:
                raise GraphArchiveError("GRAPH_ENUMERATION_LIMIT")
            seen.add(path)
            row = self._metadata(path, deadline)
            values = row.get("value") if row else None
            if not isinstance(values, list) or any(not isinstance(value, dict) for value in values):
                raise GraphArchiveError("GRAPH_INVALID_RESPONSE")
            if len(values) > min(remaining, page_size):
                raise GraphArchiveError("GRAPH_ENUMERATION_LIMIT")
            yield from values
            remaining -= len(values)
            cursor = row.get("@odata.nextLink") if row else None
            if cursor is None:
                break
            prefix = _GRAPH + base + "?"
            if (
                not values
                or not isinstance(cursor, str)
                or not cursor.startswith(prefix)
                or len(cursor) > 8192
                or not cursor.isascii()
                or any(ord(char) <= 32 or char in "\\#" for char in cursor)
            ):
                raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")
            path = cursor[len(_GRAPH) :]

    def list_items(self, *, set_id: str | None = None, limit: int = 1000) -> tuple[GraphItem, ...]:
        if (set_id is None) != (self.destination.purpose == "archive"):
            raise GraphArchiveError("GRAPH_INVALID_IDENTIFIER")
        deadline = self._deadline()
        self._check_destination(deadline)
        parent = self._parent(set_id, deadline)
        if parent is None:
            return ()
        return tuple(
            self._item(row, self._name(row.get("name", ""), set_id), parent, set_id)
            for row in self._children(parent, limit, deadline)
        )

    def list_sets(self, *, limit: int = 1000) -> tuple[str, ...]:
        if self.destination.purpose != "recovery":
            raise GraphArchiveError("GRAPH_INVALID_IDENTIFIER")
        deadline = self._deadline()
        self._check_destination(deadline)
        root = self.destination.root_item_id
        names = []
        for row in self._children(root, limit, deadline):
            if not isinstance(row.get("folder"), dict) or row.get("file") is not None:
                raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")
            name = _identifier(row.get("name"), _SET_ID)
            self._reference(row, name, root)
            names.append(name)
        if len(set(names)) != len(names):
            raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")
        return tuple(names)

    def latest_recovery_attempt(self) -> GraphItem | None:
        deadline = self._deadline()
        self._check_destination(deadline)
        parent = self._set_parent(RECOVERY_ATTEMPTS_FOLDER, deadline)
        if parent is None:
            return None
        # Attempt names begin with a fixed-width UTC timestamp, followed by a digest.
        row = self._metadata(
            f"{self._drive_items}/{parent}/children?$top=1&$orderby=name%20desc&$select={_ITEM_FIELDS}",
            deadline,
        )
        items = row.get("value") if row else None
        if not isinstance(items, list) or len(items) > 1:
            raise GraphArchiveError("GRAPH_INVALID_RESPONSE")
        if not items:
            return None
        item = items[0]
        if not isinstance(item, dict):
            raise GraphArchiveError("GRAPH_INVALID_RESPONSE")
        name = _identifier(item.get("name"), rf"attempt-[0-9]{{20}}-{_DIGEST}\.json")
        return self._item(item, name, parent, RECOVERY_ATTEMPTS_FOLDER)

    def _expires_at(self, result: dict[str, Any]) -> datetime:
        raw = result.get("expirationDateTime")
        try:
            expires = datetime.fromisoformat(raw) if isinstance(raw, str) else None
        except ValueError:
            expires = None
        if expires is None or expires.tzinfo is None or expires <= datetime.now(UTC):
            raise GraphArchiveError("GRAPH_UPLOAD_SESSION_EXPIRED")
        return expires

    def _create_upload_session(
        self,
        parent_id: str,
        name: str,
        deadline: float,
    ) -> _UploadSession | None:
        path = f"{self._drive_items}/{parent_id}:/{name}:/createUploadSession"
        # Graph accepts item.fileSize only for personal OneDrive accounts.
        with self._graph(
            "POST",
            path,
            deadline,
            payload={
                "item": {
                    "@microsoft.graph.conflictBehavior": "fail",
                    "name": name,
                }
            },
        ) as response:
            if _status(response, {200, 409}) == 409:
                return None
            result = _json(response, deadline)
        return _UploadSession(
            self._trusted_url(result.get("uploadUrl")),
            self._expires_at(result),
        )

    def _resume_offset(self, result: dict[str, Any], size: int) -> int:
        ranges = result.get("nextExpectedRanges")
        if isinstance(ranges, list) and len(ranges) == 1 and isinstance(ranges[0], str):
            match = re.fullmatch(r"([0-9]{1,12})-", ranges[0])
            if match is not None and (offset := int(match[1])) < size:
                return offset
        raise GraphArchiveError("GRAPH_INVALID_UPLOAD_RANGE")

    def _upload_chunks(
        self,
        session: _UploadSession,
        parent: str,
        name: str,
        set_id: str | None,
        source: BinaryIO,
        size: int,
        deadline: float,
    ) -> GraphItem:
        offset = 0
        expires = session.expires_at
        while offset < size:
            _remaining(deadline)
            end = min(offset + _UPLOAD_CHUNK, size)
            for attempt in range(_ATTEMPTS):
                if datetime.now(UTC) >= expires:
                    raise GraphArchiveError("GRAPH_UPLOAD_SESSION_EXPIRED")
                ambiguous: _Transient | None = None
                status: int | None
                try:
                    with self._transfer(
                        "PUT",
                        session.url,
                        deadline,
                        headers={
                            "Content-Length": str(end - offset),
                            "Content-Range": f"bytes {offset}-{end - 1}/{size}",
                        },
                        content=self._source_range(source, offset, end, deadline),
                    ) as response:
                        status = _status(response, {200, 201, 202, 404, 409, 416})
                        if status in {200, 201}:
                            uploaded = self._item(_json(response, deadline), name, parent, set_id)
                            if end != size:
                                raise GraphArchiveError("GRAPH_INVALID_UPLOAD_RANGE")
                            return uploaded
                        if status == 202:
                            result = _json(response, deadline)
                            if self._resume_offset(result, size) != end:
                                raise GraphArchiveError("GRAPH_INVALID_UPLOAD_RANGE")
                            expires = self._expires_at(result)
                            break
                except _Transient as error:
                    ambiguous = error
                    status = error.status
                    _pause(error, attempt, deadline)
                item = self._lookup_item(parent, name, set_id, deadline)
                if item is not None:
                    return item
                if status == 409:
                    raise GraphArchiveError("ARCHIVE_DESTINATION_CONFLICT", status=409)
                if status == 404:
                    raise GraphArchiveError("GRAPH_UPLOAD_SESSION_EXPIRED", status=404)

                def inspect() -> dict[str, Any] | None:
                    with self._transfer("GET", session.url, deadline) as response:
                        if _status(response, {200, 404}) == 404:
                            return None
                        return _json(response, deadline)

                progress = _retry(inspect, deadline)
                if progress is None:
                    item = self._lookup_item(parent, name, set_id, deadline)
                    if item is not None:
                        return item
                    raise GraphArchiveError("GRAPH_UPLOAD_SESSION_EXPIRED", status=404)
                expires = self._expires_at(progress)
                confirmed = self._resume_offset(progress, size)
                if confirmed == end:
                    break
                if confirmed != offset or ambiguous is None:
                    raise GraphArchiveError("GRAPH_INVALID_UPLOAD_RANGE")
                if attempt == _ATTEMPTS - 1:
                    raise ambiguous
            offset = end
        raise GraphArchiveError("GRAPH_UPLOAD_NOT_COMMITTED")

    def _source_range(
        self,
        source: BinaryIO,
        offset: int,
        end: int,
        deadline: float,
    ) -> Iterator[bytes]:
        source.seek(offset)
        while offset < end:
            _remaining(deadline)
            size = min(_BLOCK, end - offset)
            block = source.read(size)
            if len(block) != size:
                raise GraphArchiveError("GRAPH_SOURCE_CHANGED")
            yield block
            offset += size

    def _validate_file(self, size: int, digest: str, mime_type: str | None) -> None:
        _identifier(digest, _DIGEST)
        if type(size) is not int or not 0 < size <= self._max_bytes:
            raise GraphArchiveError("GRAPH_FILE_LIMIT")
        if self.destination.purpose == "archive" and mime_type != _PDF:
            raise GraphArchiveError("GRAPH_FILE_TYPE_INVALID")

    def upload_verified(
        self,
        name: str,
        source: BinaryIO,
        *,
        size: int,
        sha256: str,
        mime_type: str | None = None,
        set_id: str | None = None,
        expires_at: float | None = None,
    ) -> GraphItem:
        self._name(name, set_id)
        self._validate_file(size, sha256, mime_type)
        deadline = self._deadline()
        if expires_at is not None:
            deadline = min(deadline, expires_at)
        self._check_destination(deadline)
        source.seek(0)
        if self.destination.purpose == "archive" and source.read(5) != b"%PDF-":
            raise GraphArchiveError("GRAPH_FILE_TYPE_INVALID")
        source.seek(0)
        digest = hashlib.sha256()
        count = 0
        while block := source.read(_BLOCK):
            _remaining(deadline)
            count += len(block)
            if count > size:
                raise GraphArchiveError("GRAPH_SOURCE_CHANGED")
            digest.update(block)
        if count != size or digest.hexdigest() != sha256:
            raise GraphArchiveError("GRAPH_SOURCE_CHANGED")
        parent = self._parent(set_id, deadline, create=True)
        if parent is None:
            raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")

        def begin() -> GraphItem | _UploadSession:
            existing = self._lookup_item(parent, name, set_id, deadline)
            if existing is not None:
                return existing
            session = self._create_upload_session(parent, name, deadline)
            if session is not None:
                return session
            existing = self._lookup_item(parent, name, set_id, deadline)
            if existing is None:
                raise GraphArchiveError("ARCHIVE_DESTINATION_CONFLICT")
            return existing

        result = _retry(begin, deadline)
        item = (
            self._upload_chunks(result, parent, name, set_id, source, size, deadline)
            if isinstance(result, _UploadSession)
            else result
        )
        try:
            self._read_verified(item, None, size, sha256, mime_type, deadline)
        except GraphArchiveError as error:
            if error.code in {"GRAPH_FILE_TYPE_INVALID", "GRAPH_CONTENT_MISMATCH"}:
                raise GraphArchiveError("ARCHIVE_DESTINATION_CONFLICT") from None
            raise
        return item

    def _same_item(self, expected: GraphItem, deadline: float) -> None:
        self._name(expected.name, expected.set_id)
        parent = self._parent(expected.set_id, deadline)
        if parent is None or parent != expected.parent_id:
            raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")
        actual = self._lookup_item(parent, expected.name, expected.set_id, deadline)
        if actual != expected:
            raise GraphArchiveError("GRAPH_DESTINATION_IDENTITY_CHANGED")

    def _download(
        self, item: GraphItem, output: BinaryIO | None, type_check: str | None, deadline: float
    ) -> str:
        self._same_item(item, deadline)
        with self._graph(
            "GET", f"{self._drive_items}/{item.item_id}/content", deadline
        ) as response:
            _status(response, {302})
            url = self._trusted_url(response.headers.get("location"))
        digest = hashlib.sha256()
        count = 0
        signature = bytearray()
        with self._transfer("GET", url, deadline) as response:
            _status(response, {200})
            length = response.headers.get("content-length")
            if length is not None and length != str(item.size):
                raise GraphArchiveError("GRAPH_CONTENT_MISMATCH")
            received_type = response.headers.get("content-type", "").partition(";")[0].lower()
            if type_check is not None and received_type not in {
                type_check,
                "application/octet-stream",
            }:
                raise GraphArchiveError("GRAPH_FILE_TYPE_INVALID")
            for block in _response_blocks(response):
                _remaining(deadline)
                count += len(block)
                if count > item.size:
                    raise GraphArchiveError("GRAPH_CONTENT_MISMATCH")
                digest.update(block)
                if type_check == _PDF and len(signature) < 5:
                    signature.extend(block[: 5 - len(signature)])
                if output is not None:
                    if output.write(block) != len(block):
                        raise GraphArchiveError("GRAPH_SPOOL_WRITE_FAILED")
        if count != item.size:
            raise GraphArchiveError("GRAPH_CONTENT_MISMATCH")
        if type_check == _PDF and signature != b"%PDF-":
            raise GraphArchiveError("GRAPH_FILE_TYPE_INVALID")
        self._same_item(item, deadline)
        return digest.hexdigest()

    def _finish_read(
        self,
        item: GraphItem,
        output: BinaryIO | None,
        deadline: float,
        *,
        mime_type: str | None = None,
        sha256: str | None = None,
    ) -> str:
        def reset() -> None:
            if output is not None:
                output.seek(0)
                output.truncate(0)

        def read() -> str:
            reset()
            digest = self._download(item, output, mime_type, deadline)
            if sha256 is not None and digest != sha256:
                raise GraphArchiveError("GRAPH_CONTENT_MISMATCH")
            return digest

        success = False
        try:
            digest = _retry(read, deadline)
            success = True
            return digest
        finally:
            if not success:
                reset()

    def _read_verified(
        self,
        item: GraphItem,
        output: BinaryIO | None,
        size: int,
        digest: str,
        mime_type: str | None,
        deadline: float,
    ) -> None:
        if item.size != size:
            raise GraphArchiveError("GRAPH_CONTENT_MISMATCH")
        if mime_type is not None and item.mime_type != mime_type:
            raise GraphArchiveError("GRAPH_FILE_TYPE_INVALID")
        self._finish_read(item, output, deadline, mime_type=mime_type, sha256=digest)

    def read_verified(
        self,
        item: GraphItem,
        output: BinaryIO | None,
        *,
        size: int,
        sha256: str,
        mime_type: str | None = None,
    ) -> GraphItem:
        self._validate_file(size, sha256, mime_type)
        deadline = self._deadline()
        self._check_destination(deadline)
        self._read_verified(item, output, size, sha256, mime_type, deadline)
        return item

    def read_content(self, item: GraphItem, output: BinaryIO | None, *, limit: int) -> str:
        if (
            self.destination.purpose != "recovery"
            or type(limit) is not int
            or type(item.size) is not int
            or not 0 < item.size <= min(limit, self._max_bytes)
        ):
            raise GraphArchiveError("GRAPH_FILE_LIMIT")
        deadline = self._deadline()
        self._check_destination(deadline)
        return self._finish_read(item, output, deadline)


def _tls_validation_failure(error: BaseException) -> bool:
    cause: BaseException | None = error
    while cause is not None:
        if isinstance(cause, SSLCertVerificationError):
            return True
        cause = cause.__cause__
    return False
