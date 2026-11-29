import asyncio
from collections.abc import Coroutine
from functools import lru_cache
from hashlib import sha256

import structlog
from minio import Minio

from app.config import Settings
from app.utils.exceptions import AppException

logger = structlog.get_logger(__name__)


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
        return await settle_storage_operation(asyncio.to_thread(digest))
    except Exception as error:
        raise AppException(
            "The original upload could not be verified. Retry the same upload.",
            status_code=503,
            error_code="UPLOAD_REPLAY_UNAVAILABLE",
        ) from error


async def discard_new_uploads(client: Minio, bucket: str, object_keys: list[str]) -> None:
    for object_key in object_keys:
        try:
            await asyncio.to_thread(client.remove_object, bucket, object_key)
        except Exception as error:
            logger.warning("upload_cleanup_failed", error_type=type(error).__name__)


def minio_client(settings: Settings) -> Minio:
    return _client(
        settings.minio_endpoint,
        settings.minio_root_user,
        settings.minio_root_password,
        settings.minio_secure,
    )


def minio_signed_url_client(settings: Settings) -> Minio:
    return _client(
        settings.minio_signed_url_endpoint,
        settings.minio_root_user,
        settings.minio_root_password,
        settings.minio_signed_url_secure,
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
