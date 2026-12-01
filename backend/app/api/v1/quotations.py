import re
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, ValidationError
from python_multipart.exceptions import MultipartParseError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import FormData, UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.api.dependencies import CurrentUser, DbSession, require_permission
from app.models.user import User
from app.schemas.quotations import (
    ExpectedRevision,
    QuotationAttachmentListResponse,
    QuotationCreateRequest,
    QuotationDownloadResponse,
    QuotationListResponse,
    QuotationPdfGenerateRequest,
    QuotationPdfGenerateResponse,
    QuotationPdfPreviewRequest,
    QuotationResponse,
    QuotationStatus,
    QuotationUpdateRequest,
)
from app.services.document_service import MAX_DOCUMENT_SIZE
from app.services.pdf_delivery import (
    PDF_RESPONSES,
    PdfDisposition,
    pdf_source_changed,
    render_authorized_pdf,
)
from app.services.pdf_rendering import PdfDocumentSpec
from app.services.quotation_pdf import quotation_record_document
from app.services.quotation_service import QuotationService, read_quotation_pdf
from app.utils.exceptions import AppException
from app.utils.permissions import PERMISSION_QUOTATIONS_MANAGE, PERMISSION_QUOTATIONS_VIEW

router = APIRouter(prefix="/quotations", tags=["Quotations"])
view = [Depends(require_permission(PERMISSION_QUOTATIONS_VIEW))]
manage = [Depends(require_permission(PERMISSION_QUOTATIONS_MANAGE))]


@router.get(
    "/{quotation_id}/record-summary.pdf",
    dependencies=view,
    response_class=Response, responses=PDF_RESPONSES,
)
async def quotation_record_summary_pdf(
    quotation_id: UUID,
    actor: CurrentUser,
    session: DbSession,
    disposition: PdfDisposition = "attachment",
) -> Response:
    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        return quotation_record_document(await QuotationService(fresh)._get(current, quotation_id))

    return await render_authorized_pdf(
        session,
        actor,
        load=load,
        entity_type="quotations",
        entity_id=quotation_id,
        disposition=disposition,
    )


@router.post(
    "/{quotation_id}/pdf/preview",
    dependencies=manage,
    response_class=Response, responses=PDF_RESPONSES,
)
async def preview_composed_quotation_pdf(
    quotation_id: UUID,
    payload: QuotationPdfPreviewRequest,
    actor: CurrentUser,
    session: DbSession,
    disposition: PdfDisposition = "inline",
) -> Response:
    source = await QuotationService(session).preview_source(actor, quotation_id, payload)

    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        latest = await QuotationService(fresh).preview_source(current, quotation_id, payload)
        if latest.digest != source.digest:
            raise pdf_source_changed()
        return latest.preview()

    return await render_authorized_pdf(
        session,
        actor,
        load=load,
        entity_type="quotations",
        entity_id=quotation_id,
        disposition=disposition,
        source_digest=source.digest,
    )


@router.post(
    "/{quotation_id}/pdf/generate",
    dependencies=manage,
    response_model=QuotationPdfGenerateResponse,
)
async def generate_quotation_pdf(
    quotation_id: UUID,
    payload: QuotationPdfGenerateRequest,
    actor: CurrentUser,
    session: DbSession,
    idempotency_key: Annotated[str | None, Header()] = None,
) -> QuotationPdfGenerateResponse:
    return await QuotationService(session).generate_pdf(
        actor, quotation_id, payload, idempotency_key
    )


@router.get(
    "/{quotation_id}/attachments",
    dependencies=view,
    response_model=QuotationAttachmentListResponse,
)
async def list_quotation_attachments(
    quotation_id: UUID,
    actor: CurrentUser,
    session: DbSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=10000)] = 0,
) -> QuotationAttachmentListResponse:
    return await QuotationService(session).list_attachments(actor, quotation_id, limit, offset)


@router.get(
    "/{quotation_id}/attachments/{attachment_id}/content",
    dependencies=view,
    response_class=Response, responses=PDF_RESPONSES,
)
async def quotation_attachment_version_content(
    quotation_id: UUID,
    attachment_id: UUID,
    actor: CurrentUser,
    session: DbSession,
    disposition: PdfDisposition = "attachment",
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return await QuotationService(session).attachment_content(
        actor,
        quotation_id,
        "preview" if disposition == "inline" else "download",
        range_header,
        attachment_id=attachment_id,
    )


class AttachmentForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: ExpectedRevision


def _multipart_contract(model: type[BaseModel], *, file_required: bool = False) -> dict:
    schema = model.model_json_schema()
    schema["properties"]["file"] = {"type": "string", "format": "binary"}
    if file_required:
        schema["required"].append("file")
    return {
        "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": schema}}},
        "parameters": [
            {
                "name": "Idempotency-Key",
                "in": "header",
                "required": True,
                "description": "Reuse this key when retrying the same submission.",
                "schema": {"type": "string"},
            }
        ],
    }


def _invalid_form(message: str, *, field: str | None = None) -> RequestValidationError:
    return RequestValidationError(
        [
            {
                "loc": ("body", field) if field else ("body",),
                "msg": message,
                "type": "value_error",
            }
        ]
    )


@asynccontextmanager
async def _multipart(request: Request) -> AsyncIterator[FormData]:
    if request.headers.get("content-type", "").split(";", 1)[0].lower() != "multipart/form-data":
        raise _invalid_form("Use multipart/form-data.")
    too_large = False

    async def bounded_body() -> AsyncGenerator[bytes]:
        nonlocal too_large
        size = 0
        async for chunk in request.stream():
            size += len(chunk)
            # Leave room for form fields and MIME framing around a maximum-size PDF.
            if size > MAX_DOCUMENT_SIZE + 512 * 1024:
                too_large = True
                raise MultiPartException("Quotation upload exceeds the request limit.")
            yield chunk

    try:
        form = await MultiPartParser(
            request.headers, bounded_body(), max_files=1, max_fields=6, max_part_size=65536
        ).parse()
    except (MultiPartException, MultipartParseError):
        if too_large:
            raise AppException(
                "PDF exceeds the 60 MiB limit.",
                status_code=413,
                error_code="QUOTATION_PDF_TOO_LARGE",
            ) from None
        raise _invalid_form("Invalid multipart form or too many form parts.") from None
    try:
        yield form
    finally:
        await form.close()


def _validate_form[T: BaseModel](
    form: FormData, model: type[T], *, file_required: bool = False
) -> tuple[T, UploadFile | None]:
    fields: dict[str, str] = {}
    file = None
    for name, value in form.multi_items():
        if name == "file":
            if file is not None or not isinstance(value, UploadFile):
                raise _invalid_form("Supply at most one PDF file.", field="file")
            file = value
        elif name not in model.model_fields or name in fields or not isinstance(value, str):
            raise _invalid_form("Unexpected or repeated multipart field.")
        else:
            fields[name] = value
    if file_required and file is None:
        raise _invalid_form("A PDF file is required.", field="file")
    try:
        return model.model_validate(fields), file
    except ValidationError as error:
        issues = [
            {"loc": ("body", *issue["loc"]), "msg": issue["msg"], "type": issue["type"]}
            for issue in error.errors(include_input=False)
        ]
        raise RequestValidationError(issues) from None


def _issued_date(value: str | None, field: str) -> date | None:
    if value is None:
        return None
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise _date_error(field, "Use a valid ISO calendar date (YYYY-MM-DD).")


def _date_error(field: str, message: str) -> RequestValidationError:
    return RequestValidationError(
        [{"loc": ("query", field), "msg": message, "type": "value_error"}]
    )


@router.get("", dependencies=view)
async def list_quotations(
    session: DbSession,
    actor: CurrentUser,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
    search: Annotated[str | None, Query(max_length=120)] = None,
    status: QuotationStatus | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> QuotationListResponse:
    response.headers["Cache-Control"] = "no-store"
    start = _issued_date(date_from, "date_from")
    end = _issued_date(date_to, "date_to")
    if start and end and start > end:
        raise _date_error("date_to", "Issued to must be on or after issued from.")
    return await QuotationService(session).list_quotations(
        actor,
        limit=limit,
        offset=offset,
        search=(search or "").strip(),
        status=status,
        date_from=start,
        date_to=end,
    )


@router.get("/{quotation_id}", dependencies=view)
async def get_quotation(
    quotation_id: UUID, session: DbSession, actor: CurrentUser, response: Response
) -> QuotationResponse:
    response.headers["Cache-Control"] = "no-store"
    return await QuotationService(session).get(actor, quotation_id)


@router.post(
    "",
    status_code=201,
    dependencies=manage,
    openapi_extra=_multipart_contract(QuotationCreateRequest),
)
async def create_quotation(
    request: Request,
    response: Response,
    session: DbSession,
    actor: CurrentUser,
) -> QuotationResponse:
    async with _multipart(request) as form:
        payload, file = _validate_form(form, QuotationCreateRequest)
        pdf = await read_quotation_pdf(file) if file is not None else None
        response.headers["Cache-Control"] = "no-store"
        return await QuotationService(session).create(
            actor, payload, pdf, request.headers.get("Idempotency-Key")
        )


@router.patch("/{quotation_id}", dependencies=manage)
async def update_quotation(
    quotation_id: UUID,
    payload: QuotationUpdateRequest,
    session: DbSession,
    actor: CurrentUser,
    response: Response,
) -> QuotationResponse:
    response.headers["Cache-Control"] = "no-store"
    return await QuotationService(session).update(actor, quotation_id, payload)


@router.post(
    "/{quotation_id}/attachment",
    status_code=201,
    dependencies=manage,
    openapi_extra=_multipart_contract(AttachmentForm, file_required=True),
)
async def attach_quotation_pdf(
    quotation_id: UUID,
    request: Request,
    response: Response,
    session: DbSession,
    actor: CurrentUser,
) -> QuotationResponse:
    service = QuotationService(session)
    await service.check_attachment_scope(actor, quotation_id)
    async with _multipart(request) as form:
        payload, file = _validate_form(form, AttachmentForm, file_required=True)
        assert file is not None  # Required by _validate_form.
        pdf = await read_quotation_pdf(file)
        response.headers["Cache-Control"] = "no-store"
        return await service.attach(
            actor,
            quotation_id,
            payload.expected_revision,
            pdf,
            request.headers.get("Idempotency-Key"),
        )


@router.get("/{quotation_id}/download", dependencies=view)
async def download_quotation(
    quotation_id: UUID, session: DbSession, actor: CurrentUser, response: Response
) -> QuotationDownloadResponse:
    response.headers["Cache-Control"] = "no-store"
    return await QuotationService(session).attachment_locator(actor, quotation_id, "download")


@router.get("/{quotation_id}/preview", dependencies=view)
async def preview_quotation(
    quotation_id: UUID, session: DbSession, actor: CurrentUser, response: Response
) -> QuotationDownloadResponse:
    response.headers["Cache-Control"] = "no-store"
    return await QuotationService(session).attachment_locator(actor, quotation_id, "preview")


@router.get("/{quotation_id}/download/content", dependencies=view, response_model=None)
async def download_quotation_content(
    quotation_id: UUID,
    session: DbSession,
    actor: CurrentUser,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return await QuotationService(session).attachment_content(
        actor, quotation_id, "download", range_header
    )


@router.get("/{quotation_id}/preview/content", dependencies=view, response_model=None)
async def preview_quotation_content(
    quotation_id: UUID,
    session: DbSession,
    actor: CurrentUser,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return await QuotationService(session).attachment_content(
        actor, quotation_id, "preview", range_header
    )
