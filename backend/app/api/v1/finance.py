from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Header, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser, DbSession, require_permission
from app.business_policy import BusinessPolicyResponse
from app.config import get_settings
from app.models.user import User
from app.schemas.finance import (
    BudgetSummaryResponse,
    CurrencyReconciliationResponse,
    InvoiceAttachmentUrlResponse,
    InvoiceCreateRequest,
    InvoiceListResponse,
    InvoiceResponse,
    InvoiceSupplierOption,
    InvoiceSupplierOptionsResponse,
    InvoiceUpdateRequest,
    PaymentCreateRequest,
)
from app.services.finance_service import FinanceService
from app.services.idempotency import validate_key
from app.services.pdf_delivery import PDF_RESPONSES, PdfDisposition, render_authorized_pdf
from app.services.pdf_rendering import PdfDocumentSpec
from app.utils.permissions import PERMISSION_FINANCIAL_VIEW

router = APIRouter(prefix="/finance", tags=["Finance"])
CanViewFinance = Annotated[User, Depends(require_permission(PERMISSION_FINANCIAL_VIEW))]


@router.get("/policy", response_model=BusinessPolicyResponse)
async def effective_business_policy(current_user: CurrentUser) -> BusinessPolicyResponse:
    return get_settings().business_policy()


@router.get("/policy/reconciliation", response_model=CurrencyReconciliationResponse)
async def currency_reconciliation(
    current_user: CurrentUser, session: DbSession
) -> CurrencyReconciliationResponse:
    return await FinanceService(session).currency_reconciliation(current_user)


@router.get("/supplier-options", response_model=InvoiceSupplierOptionsResponse)
async def list_supplier_options(
    current_user: CanViewFinance,
    session: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoiceSupplierOptionsResponse:
    suppliers, total = await FinanceService(session).list_supplier_options(
        current_user, search=search, limit=limit, offset=offset
    )
    return InvoiceSupplierOptionsResponse(
        items=[InvoiceSupplierOption(id=supplier_id, name=name) for supplier_id, name in suppliers],
        total=total,
    )


@router.get("/invoices", response_model=InvoiceListResponse)
async def list_invoices(
    current_user: CanViewFinance,
    session: DbSession,
    project_id: Annotated[UUID | None, Query()] = None,
    status_filter: Annotated[str | None, Query(alias="status", max_length=30)] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
    supplier_id: Annotated[UUID | None, Query()] = None,
    invoice_date_from: Annotated[date | None, Query()] = None,
    invoice_date_to: Annotated[date | None, Query()] = None,
    payment_status: Annotated[Literal["unpaid", "partial", "paid"] | None, Query()] = None,
    sort: Annotated[
        Literal["invoice_date_desc", "invoice_date_asc"], Query()
    ] = "invoice_date_desc",
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoiceListResponse:
    service = FinanceService(session)
    invoices, total = await service.list_invoices(
        current_user,
        project_id=project_id,
        status=status_filter,
        search=search,
        supplier_id=supplier_id,
        invoice_date_from=invoice_date_from,
        invoice_date_to=invoice_date_to,
        payment_status=payment_status,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return InvoiceListResponse(
        items=await service.invoice_responses(invoices, current_user),
        total=total,
    )


@router.post("/invoices", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    payload: InvoiceCreateRequest,
    current_user: CanViewFinance,
    session: DbSession,
) -> InvoiceResponse:
    service = FinanceService(session)
    invoice = await service.create_invoice(payload, current_user)
    return (await service.invoice_responses([invoice], current_user))[0]


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: UUID,
    current_user: CanViewFinance,
    session: DbSession,
) -> InvoiceResponse:
    service = FinanceService(session)
    invoice = await service.get_invoice(invoice_id, current_user)
    return (await service.invoice_responses([invoice], current_user))[0]


@router.get("/invoices/{invoice_id}/record.pdf", response_model=None,
    response_class=Response, responses=PDF_RESPONSES,
)
async def invoice_record_pdf(
    invoice_id: UUID, current_user: CanViewFinance, session: DbSession,
    disposition: PdfDisposition = "attachment",
) -> Response:
    async def load(fresh: AsyncSession, actor: User) -> PdfDocumentSpec:
        return await FinanceService(fresh).record_pdf_document(invoice_id, actor)

    return await render_authorized_pdf(
        session, current_user, load=load, entity_type="invoices",
        entity_id=invoice_id, disposition=disposition,
    )


@router.get(
    "/invoices/{invoice_id}/payments/{payment_id}/record.pdf",
    response_model=None,
    response_class=Response, responses=PDF_RESPONSES,
)
async def payment_record_pdf(
    invoice_id: UUID, payment_id: UUID, current_user: CanViewFinance, session: DbSession,
    disposition: PdfDisposition = "attachment",
) -> Response:
    async def load(fresh: AsyncSession, actor: User) -> PdfDocumentSpec:
        return await FinanceService(fresh).record_pdf_document(
            invoice_id, actor, payment_id=payment_id,
        )

    return await render_authorized_pdf(
        session, current_user, load=load, entity_type="payments",
        entity_id=payment_id, disposition=disposition,
    )


@router.patch("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def update_invoice(
    invoice_id: UUID,
    payload: InvoiceUpdateRequest,
    current_user: CanViewFinance,
    session: DbSession,
) -> InvoiceResponse:
    service = FinanceService(session)
    invoice = await service.update_invoice(invoice_id, payload, current_user)
    return (await service.invoice_responses([invoice], current_user))[0]


@router.post("/invoices/{invoice_id}/attachment", response_model=InvoiceResponse)
async def upload_invoice_attachment(
    invoice_id: UUID,
    current_user: CanViewFinance,
    session: DbSession,
    file: Annotated[UploadFile, File()],
) -> InvoiceResponse:
    service = FinanceService(session)
    invoice = await service.upload_invoice_attachment(
        invoice_id,
        file,
        current_user,
    )
    return (await service.invoice_responses([invoice], current_user))[0]


@router.get("/invoices/{invoice_id}/attachment", response_model=InvoiceAttachmentUrlResponse)
async def get_invoice_attachment_url(
    invoice_id: UUID,
    current_user: CanViewFinance,
    session: DbSession,
    response: Response,
) -> InvoiceAttachmentUrlResponse:
    response.headers["Cache-Control"] = "no-store"
    await FinanceService(session).resolve_invoice_attachment(invoice_id, current_user)
    return InvoiceAttachmentUrlResponse(
        url=f"/api/v1/finance/invoices/{invoice_id}/attachment/content",
        expires_in_seconds=0, requires_auth=True,
    )


@router.get("/invoices/{invoice_id}/attachment/content", response_model=None)
async def get_invoice_attachment_content(
    invoice_id: UUID, current_user: CanViewFinance, session: DbSession,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    return await FinanceService(session).invoice_attachment_content(
        invoice_id, current_user, range_header
    )


@router.post("/invoices/{invoice_id}/payments", response_model=InvoiceResponse)
async def create_payment(
    invoice_id: UUID,
    payload: PaymentCreateRequest,
    current_user: CanViewFinance,
    session: DbSession,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> InvoiceResponse:
    service = FinanceService(session)
    invoice = await service.create_payment(
        invoice_id, payload, current_user, idempotency_key=validate_key(idempotency_key)
    )
    return (await service.invoice_responses([invoice], current_user))[0]


@router.get("/projects/{project_id}/budget-summary", response_model=BudgetSummaryResponse)
async def budget_summary(
    project_id: UUID,
    current_user: CanViewFinance,
    session: DbSession,
) -> BudgetSummaryResponse:
    summary = await FinanceService(session).budget_summary(project_id, current_user)
    return BudgetSummaryResponse.model_validate(summary)
