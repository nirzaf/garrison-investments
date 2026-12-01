"""Bounded rendering and private delivery for route-owned document snapshots."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, Literal
from urllib.parse import quote
from uuid import UUID
from weakref import WeakKeyDictionary

import structlog
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.types import Receive, Scope, Send

from app.database import AsyncSessionLocal
from app.models.user import User
from app.services.audit_service import AuditService
from app.services.pdf_rendering import (
    PDF_CONTENT_TYPE,
    TEMPLATE_VERSION,
    PdfDocumentSpec,
    RenderedPdf,
    canonical_pdf_digest,
    render_document,
)
from app.services.storage_service import (
    actor_auth_session,
    release_read_preflight,
    reload_verified_actor,
    settle_storage_operation,
)
from app.utils.exceptions import AppErrorResponse, AppException, ValidationErrorResponse

PDF_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {PDF_CONTENT_TYPE: {"schema": {"type": "string", "format": "binary"}}},
        "headers": {
            "Content-Disposition": {"schema": {"type": "string"}},
            "X-Document-SHA256": {"schema": {"type": "string", "pattern": "^[0-9a-f]{64}$"}},
        },
    },
    401: {"model": AppErrorResponse, "description": "Authentication required"},
    403: {"model": AppErrorResponse, "description": "Record access denied"},
    404: {"model": AppErrorResponse, "description": "Source or retained file unavailable"},
    409: {"model": AppErrorResponse, "description": "Source changed or is not eligible"},
    422: {
        "model": AppErrorResponse | ValidationErrorResponse,
        "description": "Invalid input or document limit exceeded",
    },
    503: {
        "model": AppErrorResponse,
        "description": "Rendering or storage unavailable",
        "headers": {"Retry-After": {"schema": {"type": "integer", "minimum": 1}}},
    },
}
type PdfDisposition = Literal["inline", "attachment"]
type PdfLoader = Callable[[AsyncSession, User], Awaitable[PdfDocumentSpec]]

_CHUNK_BYTES = 1024 * 1024
_QUEUE_SECONDS = 5
_RENDER_SECONDS = 30
_render_slots: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakKeyDictionary()
_logger = structlog.get_logger(__name__)


class _PdfStream(StreamingResponse):
    def __init__(
        self,
        body: AsyncIterator[bytes],
        rendered: RenderedPdf,
        headers: dict[str, str],
    ) -> None:
        super().__init__(body, media_type=PDF_CONTENT_TYPE, headers=headers)
        self.rendered = rendered

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.rendered.stream.close()


def _busy() -> AppException:
    return AppException(
        "Document generation is busy. Wait a few seconds and try again.",
        status_code=503,
        error_code="PDF_GENERATION_BUSY",
        headers={"Retry-After": "5"},
    )


def pdf_source_changed() -> AppException:
    return AppException(
        "The source record changed. Refresh before generating the document again.",
        status_code=409,
        error_code="PDF_SOURCE_CHANGED",
    )


async def render_pdf_with_limits(spec: PdfDocumentSpec) -> RenderedPdf:
    loop = asyncio.get_running_loop()
    slots = _render_slots.get(loop)
    if slots is None:
        slots = asyncio.Semaphore(2)
        _render_slots[loop] = slots
    try:
        await asyncio.wait_for(slots.acquire(), timeout=_QUEUE_SECONDS)
    except TimeoutError:
        raise _busy() from None

    slot = slots
    worker = asyncio.create_task(asyncio.to_thread(render_document, spec))

    def settle_abandoned(result: asyncio.Task[RenderedPdf]) -> None:
        try:
            if not result.cancelled() and result.exception() is None:
                result.result().stream.close()
        finally:
            slot.release()

    try:
        rendered = await asyncio.wait_for(asyncio.shield(worker), timeout=_RENDER_SECONDS)
    except (TimeoutError, asyncio.CancelledError) as error:
        worker.add_done_callback(settle_abandoned)
        if isinstance(error, TimeoutError):
            raise _busy() from None
        raise
    except AppException:
        slot.release()
        raise
    except Exception as error:
        slot.release()
        _logger.warning("pdf_render_failed", error_type=type(error).__name__)
        raise AppException(
            "The document could not be generated. Try again or contact support.",
            status_code=503,
            error_code="PDF_RENDER_FAILED",
        ) from None
    else:
        slot.release()
        return rendered


async def render_authorized_pdf(
    session: AsyncSession,
    actor: User,
    *,
    load: PdfLoader,
    entity_type: str,
    entity_id: UUID | None = None,
    disposition: PdfDisposition = "attachment",
    source_digest: str | None = None,
    cache_control: Literal["private, no-store", "no-store"] = "private, no-store",
) -> StreamingResponse:
    """Render one authorized snapshot and recheck access before serving each chunk."""
    actor_id, role, revision = actor.id, actor.role, actor.access_revision
    session_id = actor_auth_session(actor)
    snapshot = await load(session, actor)
    fingerprint = canonical_pdf_digest((TEMPLATE_VERSION, snapshot))
    await release_read_preflight(session)
    rendered = await render_pdf_with_limits(snapshot)

    async def confirm(*, record_delivery: bool = False) -> None:
        async with AsyncSessionLocal() as fresh:
            current = await reload_verified_actor(
                fresh,
                actor_id=actor_id,
                expected_role=role,
                expected_access_revision=revision,
                auth_session_id=session_id,
            )
            live = await load(fresh, current)
            if canonical_pdf_digest((TEMPLATE_VERSION, live)) != fingerprint:
                raise pdf_source_changed()
            if record_delivery:
                as_of = snapshot.metadata.as_of
                await AuditService(fresh).record(
                    action="pdf_documents.delivered",
                    user_id=actor_id,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    new_values={
                        "template_version": rendered.template_version,
                        "sha256": rendered.sha256,
                        "source_digest": source_digest or fingerprint,
                        "source_revision": snapshot.metadata.revision,
                        "disposition": disposition,
                        "as_of": as_of.isoformat() if as_of is not None else None,
                    },
                )
                await fresh.commit()

    try:
        await confirm()
    except BaseException:
        rendered.stream.close()
        raise

    async def body() -> AsyncIterator[bytes]:
        try:
            remaining = rendered.size
            while remaining > 0:
                length = min(remaining, _CHUNK_BYTES)
                chunk = await settle_storage_operation(
                    asyncio.to_thread(rendered.stream.read, length)
                )
                if len(chunk) != length:
                    raise RuntimeError("PDF output unavailable.")
                await confirm(record_delivery=remaining == rendered.size)
                yield chunk
                remaining -= length
        except Exception as error:
            _logger.warning("pdf_delivery_interrupted", error_type=type(error).__name__)
            raise RuntimeError("Document transfer interrupted.") from None
        finally:
            rendered.stream.close()

    headers = {
        "Cache-Control": cache_control,
        "X-Content-Type-Options": "nosniff",
        "X-Document-SHA256": rendered.sha256,
        "Content-Length": str(rendered.size),
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(rendered.filename)}",
    }
    if source_digest is not None:
        headers["X-Document-Digest"] = source_digest
    return _PdfStream(body(), rendered, headers)
