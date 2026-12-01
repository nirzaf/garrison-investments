import asyncio
import os
import re
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
from dataclasses import dataclass
from functools import lru_cache, partial
from hashlib import sha256
from typing import Literal
from urllib.parse import quote
from uuid import UUID, uuid4
from weakref import WeakKeyDictionary

import certifi
import structlog
import urllib3
from minio import Minio
from minio.datatypes import Object
from minio.error import S3Error
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import Response, StreamingResponse

from app.config import Settings
from app.database import AsyncSessionLocal
from app.models.auth import AuthSession
from app.models.user import User
from app.utils.exceptions import AppException
from app.utils.permissions import BUSINESS_ROLES
from app.utils.security import utc_now

logger = structlog.get_logger(__name__)

STORAGE_CONCURRENCY_LIMIT = 4
STORAGE_CONNECT_TIMEOUT_SECONDS = 5.0
STORAGE_READ_TIMEOUT_SECONDS = 30.0
CONTENT_CHUNK_SIZE = 1024 * 1024
_loop_semaphores: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
    WeakKeyDictionary()
)


def storage_semaphore() -> asyncio.Semaphore:
    """Return the storage concurrency limiter owned by the running event loop."""
    loop = asyncio.get_running_loop()
    semaphore = _loop_semaphores.get(loop)
    if semaphore is None:
        semaphore = asyncio.Semaphore(STORAGE_CONCURRENCY_LIMIT)
        _loop_semaphores[loop] = semaphore
    return semaphore


async def settle_storage_operation[T](operation: Coroutine[object, object, T]) -> T:
    """Wait for a shielded operation to finish before propagating cancellation."""
    task = asyncio.create_task(operation)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                continue
            except Exception:
                break
        if not task.cancelled():
            task.exception()
        raise


async def run_storage_operation[T](operation: Callable[[], T]) -> T:
    """Execute blocking storage work off the event loop under a loop-local permit."""
    async with storage_semaphore():
        return await settle_storage_operation(asyncio.to_thread(operation))


async def original_digest(
    client: Minio, bucket: str, key: str, size: int, limit: int
) -> str:
    def digest() -> str:
        if not 0 < size <= limit:
            raise ValueError("Invalid stored size")
        response = client.get_object(bucket, key)
        try:
            hasher = sha256()
            remaining = size
            while remaining:
                chunk = response.read(min(remaining, 1024 * 1024))
                if not chunk:
                    raise ValueError("Incomplete original")
                remaining -= len(chunk)
                hasher.update(chunk)
            if response.read(1):
                raise ValueError("Original exceeds recorded size")
            return hasher.hexdigest()
        finally:
            try:
                response.close()
            finally:
                response.release_conn()

    try:
        return await run_storage_operation(digest)
    except Exception as error:
        raise AppException(
            "The original upload could not be verified. Retry the same upload.",
            status_code=503,
            error_code="UPLOAD_REPLAY_UNAVAILABLE",
        ) from error


async def discard_new_uploads(client: Minio, bucket: str, object_keys: list[str]) -> list[str]:
    """Attempt best-effort removal of uncommitted keys and return any keys not removed."""
    failed: list[str] = []
    attempt_id = uuid4().hex
    for object_key in object_keys:
        try:
            await run_storage_operation(partial(client.remove_object, bucket, object_key))
        except Exception as error:
            failed.append(object_key)
            logger.warning(
                "upload_cleanup_failed",
                error_type=type(error).__name__,
                attempt_id=attempt_id,
            )
    return failed


async def stat_verified_object(
    client: Minio,
    bucket: str,
    object_key: str,
    *,
    expected_size: int | None = None,
    expected_mime: str | None = None,
) -> Object:
    """Verify an object exists in storage and matches expected authoritative metadata."""
    try:
        info = await run_storage_operation(lambda: client.stat_object(bucket, object_key))
    except S3Error as error:
        if error.code in {"NoSuchKey", "NoSuchObject"}:
            raise AppException(
                "The requested file is missing from storage.",
                status_code=404,
                error_code="FILE_OBJECT_MISSING",
            ) from error
        logger.warning("storage_stat_failed", error_code=error.code)
        raise AppException(
            "File storage is temporarily unavailable.",
            status_code=503,
            error_code="FILE_STORAGE_UNAVAILABLE",
        ) from error
    except AppException:
        raise
    except Exception as error:
        logger.warning("storage_stat_failed", error_type=type(error).__name__)
        raise AppException(
            "File storage is temporarily unavailable.",
            status_code=503,
            error_code="FILE_STORAGE_UNAVAILABLE",
        ) from error

    if expected_size is not None and getattr(info, "size", None) != expected_size:
        raise AppException(
            "The stored file metadata is invalid.",
            status_code=503,
            error_code="FILE_OBJECT_INVALID",
        )
    if expected_mime is not None and getattr(info, "content_type", None) != expected_mime:
        raise AppException(
            "The stored file metadata is invalid.",
            status_code=503,
            error_code="FILE_OBJECT_INVALID",
        )
    return info


@dataclass(frozen=True, slots=True)
class ProtectedContent:
    key: str
    size: int | None
    mime: str | frozenset[str]
    filename: str
    disposition: Literal["attachment", "inline"]
    identity: tuple[object, ...]


def content_range(header: str, size: int) -> tuple[int, int] | None:
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", header.strip())
    if match is None:
        return None
    first, last = match.groups()
    if not first:
        if not last or int(last) == 0:
            return None
        return max(size - int(last), 0), size - 1
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    return (start, end) if start <= end else None


async def stream_protected_content(
    session: AsyncSession,
    actor: User,
    *,
    client: Minio,
    bucket: str,
    limit: int,
    range_header: str | None,
    authorize: Callable[[AsyncSession, User], Awaitable[ProtectedContent]],
    audit_download: Callable[[AsyncSession, User], Awaitable[None]],
    object_error_codes: tuple[str, str] = ("FILE_OBJECT_MISSING", "FILE_OBJECT_INVALID"),
) -> Response:
    actor_id, role, revision = actor.id, actor.role, actor.access_revision
    session_id = actor_auth_session(actor)
    target = await authorize(session, actor)
    await release_read_preflight(session)
    try:
        info = await stat_verified_object(
            client, bucket, target.key, expected_size=target.size,
            expected_mime=target.mime if isinstance(target.mime, str) else None
        )
    except AppException as error:
        codes = dict(zip(("FILE_OBJECT_MISSING", "FILE_OBJECT_INVALID"), object_error_codes,
                         strict=True))
        code = codes.get(error.error_code)
        if code is None or code == error.error_code:
            raise
        raise AppException("The attached file is unavailable. Contact support.",
                           status_code=error.status_code, error_code=code) from error
    size = info.size
    mime = info.content_type
    type_allowed = mime == target.mime if isinstance(target.mime, str) else mime in target.mime
    if size is None or not 0 < size <= limit or not info.etag or not type_allowed:
        raise AppException(
            "The stored file metadata is invalid.", status_code=503,
            error_code=object_error_codes[1],
        )

    async def confirm(*, record_download: bool = False) -> None:
        async with AsyncSessionLocal() as fresh:
            current = await reload_verified_actor(
                fresh, actor_id=actor_id, expected_role=role, expected_access_revision=revision,
                auth_session_id=session_id,
            )
            if await authorize(fresh, current) != target:
                raise AppException(
                    "The requested file changed.", status_code=409,
                    error_code=object_error_codes[1],
                )
            if record_download:
                await audit_download(fresh, current)
                await fresh.commit()

    await confirm()
    headers = {
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Accept-Ranges": "bytes",
    }
    bounds = content_range(range_header, size) if range_header is not None else (0, size - 1)
    if bounds is None:
        return Response(status_code=416, headers={**headers, "Content-Range": f"bytes */{size}"})
    start, end = bounds
    filename = target.filename.replace("\\", "/").rsplit("/", 1)[-1]
    filename = "".join(char for char in filename if char.isprintable()).strip() or "download"
    headers["Content-Disposition"] = (
        f"{target.disposition}; filename*=UTF-8''{quote(filename, safe='')}"
    )
    headers["Content-Length"] = str(end - start + 1)
    if range_header is not None:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"

    def read_chunk(offset: int, length: int) -> bytes:
        response = client.get_object(
            bucket, target.key, offset=offset, length=length,
            request_headers={"If-Match": f'"{info.etag}"'},
        )
        try:
            chunk = response.read(length + 1)
            if len(chunk) != length:
                raise ValueError("Unexpected stored response length")
            return chunk
        finally:
            try:
                response.close()
            finally:
                response.release_conn()

    async def body() -> AsyncIterator[bytes]:
        try:
            for offset in range(start, end + 1, CONTENT_CHUNK_SIZE):
                if offset != start:
                    await confirm()
                length = min(end - offset + 1, CONTENT_CHUNK_SIZE)
                chunk = await run_storage_operation(partial(read_chunk, offset, length))
                await confirm(record_download=offset == start)
                yield chunk
        except Exception as error:
            logger.warning("protected_content_interrupted", error_type=type(error).__name__)
            raise RuntimeError("Protected content transfer interrupted.") from None

    return StreamingResponse(
        body(), headers=headers, media_type=mime,
        status_code=206 if range_header is not None else 200,
    )


async def release_read_preflight(session: AsyncSession) -> None:
    """Release a clean read-only preflight transaction before blocking I/O or CPU work."""
    if not session.in_transaction():
        return
    if session.new or session.dirty or session.deleted:
        return
    # Detach clean identity-mapped objects (such as current_user) before rollback so
    # scalar attributes remain readable without triggering synchronous lazy reloads.
    session.expunge_all()
    await session.rollback()


def attach_auth_session(user: User, session_id: UUID | None) -> None:
    """Attach verified auth session id to an actor instance without altering ORM schema."""
    user.__dict__["_auth_session_id"] = session_id


def actor_auth_session(user: User) -> UUID | None:
    """Read the verified auth session id attached during authentication or actor reload."""
    value = user.__dict__.get("_auth_session_id")
    return value if isinstance(value, UUID) else None


async def reload_verified_actor(
    session: AsyncSession,
    *,
    actor_id: UUID,
    expected_role: str,
    expected_access_revision: int,
    auth_session_id: UUID | None = None,
) -> User:
    """Reload actor after ending a preflight transaction and verify active authorization."""
    user = await session.scalar(
        select(User).where(User.id == actor_id).execution_options(populate_existing=True)
    )
    if (
        user is None
        or not user.is_active
        or user.deleted_at is not None
        or user.role != expected_role
        or user.role not in BUSINESS_ROLES
        or user.access_revision != expected_access_revision
    ):
        raise AppException(
            "Invalid or expired session.",
            status_code=401,
            error_code="INVALID_TOKEN",
        )
    if auth_session_id is not None:
        auth_session = await session.scalar(
            select(AuthSession)
            .where(AuthSession.id == auth_session_id, AuthSession.user_id == actor_id)
            .execution_options(populate_existing=True)
        )
        if not auth_session or auth_session.revoked_at or auth_session.expires_at <= utc_now():
            raise AppException(
                "Invalid or expired session.",
                status_code=401,
                error_code="INVALID_TOKEN",
            )
    attach_auth_session(user, auth_session_id)
    return user


def minio_client(settings: Settings) -> Minio:
    return _client(
        settings.minio_endpoint,
        settings.minio_root_user,
        settings.minio_root_password,
        settings.minio_secure,
    )


def minio_upload_client(settings: Settings) -> Minio:
    """Return an upload/stat MinIO client with bounded connect/read timeouts and no retry loop."""
    return _bounded_client(
        settings.minio_endpoint,
        settings.minio_root_user,
        settings.minio_root_password,
        settings.minio_secure,
    )


@lru_cache(maxsize=8)
def _client(endpoint: str, access_key: str, secret_key: str, secure: bool) -> Minio:
    return Minio(
        endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=secure,
        region="us-east-1",
    )


@lru_cache(maxsize=8)
def _bounded_client(endpoint: str, access_key: str, secret_key: str, secure: bool) -> Minio:
    http_client = urllib3.PoolManager(
        timeout=urllib3.Timeout(
            connect=STORAGE_CONNECT_TIMEOUT_SECONDS,
            read=STORAGE_READ_TIMEOUT_SECONDS,
        ),
        maxsize=10,
        cert_reqs="CERT_REQUIRED",
        ca_certs=os.environ.get("SSL_CERT_FILE") or certifi.where(),
        retries=urllib3.Retry(total=0, raise_on_status=False),
    )
    return Minio(
        endpoint,
        access_key=access_key,
        secret_key=secret_key,
        secure=secure,
        region="us-east-1",
        http_client=http_client,
    )
