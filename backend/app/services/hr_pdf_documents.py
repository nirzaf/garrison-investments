"""Print projections of already authorized HR sources."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.hr import HrPayslipPublication
from app.models.user import User
from app.services.hr_payroll_snapshot import read_employee_payslip, read_payroll_snapshot
from app.services.hr_service import HrService
from app.services.pdf_delivery import pdf_source_changed
from app.services.pdf_rendering import PdfDocumentSpec, PdfMetadata, PdfTable, PdfTextBlock
from app.utils.exceptions import AppException, NotFoundException
from app.utils.permissions import (
    PERMISSION_HR_DOCUMENTS_MANAGE,
    PERMISSION_HR_EMPLOYEES_SENSITIVE,
    PERMISSION_HR_RECRUITMENT_MANAGE,
    ensure_permission,
)
from app.utils.time import business_date_at


async def own_payslip_document(
    session: AsyncSession,
    actor: User,
    run_id: UUID,
) -> PdfDocumentSpec:
    employee = await HrService(session).require_self_employee(actor)
    detail = await read_employee_payslip(
        session,
        run_id,
        employee.id,
        actor,
        record_access=False,
    )
    publication = await session.get(HrPayslipPublication, run_id)
    if publication is None:
        raise NotFoundException("Payslip")
    return PdfDocumentSpec(
        PdfMetadata(
            "PUBLISHED PAYSLIP",
            "published-payslip.pdf",
            reference=str(run_id),
            source_date=detail.pay_date,
            as_of=detail.published_at,
            status="Published",
            document_label="Confidential employee copy",
        ),
        (
            PdfTextBlock(f"{detail.period_start} to {detail.period_end}", "Pay period"),
            PdfTable(
                ("Gross pay", "Deductions", "Net pay"),
                ((detail.gross, detail.deductions, detail.net),),
                f"Recorded amounts ({detail.currency})",
            ),
        ),
        source_identity=(str(employee.id), publication.snapshot_digest),
    )


async def issued_letter_document(
    session: AsyncSession,
    actor: User,
    letter_id: UUID,
    employee_id: UUID | None,
) -> PdfDocumentSpec:
    hr = HrService(session)
    if employee_id is None:
        employee = await hr.require_self_employee(actor)
        linked_id = employee.id
    else:
        linked_id = employee_id
    letter = await hr.get_letter(letter_id, employee_id, actor, record_access=False)
    if letter.status != "issued":
        raise NotFoundException("HR letter")
    return PdfDocumentSpec(
        PdfMetadata(
            "ISSUED HR LETTER",
            "issued-hr-letter.pdf",
            reference=str(letter.id),
            source_date=letter.decided_at,
            status="Issued",
        ),
        (PdfTextBlock(letter.subject, "Subject"), PdfTextBlock(letter.body)),
        source_identity=(str(linked_id),),
    )


async def draft_offer_document(
    session: AsyncSession,
    actor: User,
    offer_id: UUID,
    expected_version: int,
) -> PdfDocumentSpec:
    for permission in (
        PERMISSION_HR_RECRUITMENT_MANAGE,
        PERMISSION_HR_DOCUMENTS_MANAGE,
        PERMISSION_HR_EMPLOYEES_SENSITIVE,
    ):
        ensure_permission(actor, permission)
    hr = HrService(session)
    offer = await hr.get_offer(offer_id)
    if (
        offer.version_number != expected_version
        or offer.status == "superseded"
        or offer.superseded_by_id is not None
    ):
        raise AppException(
            "The offer version changed. Refresh and preview the current draft.",
            status_code=409,
            error_code="OFFER_VERSION_CONFLICT",
        )
    if offer.status != "draft":
        raise pdf_source_changed()
    application = await hr.get_application(offer.application_id)
    hr._require_open_recruitment_application(application)
    candidate = await hr.get_candidate(application.candidate_id)
    blocks = [
        PdfTextBlock(candidate.full_name, "Candidate"),
        PdfTextBlock(offer.proposed_title, "Proposed position"),
    ]
    if offer.proposed_join_date is not None:
        blocks.append(PdfTextBlock(offer.proposed_join_date.isoformat(), "Proposed start date"))
    if offer.valid_until is not None:
        blocks.append(PdfTextBlock(offer.valid_until.isoformat(), "Valid until"))
    return PdfDocumentSpec(
        PdfMetadata(
            "DRAFT OFFER DOCUMENT",
            "draft-offer.pdf",
            reference=offer.offer_code,
            status=offer.status,
            source_date=business_date_at(offer.created_at),
            revision=offer.version_number,
            document_label="REQUIRES REVIEW",
        ),
        tuple(blocks),
        source_identity=(str(offer.id), str(candidate.id), offer.updated_at.isoformat()),
    )


async def payroll_summary_document(
    session: AsyncSession,
    actor: User,
    run_id: UUID,
) -> PdfDocumentSpec:
    snapshot = await read_payroll_snapshot(session, run_id, actor, record_access=False)
    if snapshot.status != "approved":
        raise AppException(
            "Only an approved payroll snapshot can be exported.",
            status_code=409,
            error_code="PDF_SOURCE_NOT_FINAL",
        )
    return PdfDocumentSpec(
        PdfMetadata(
            "APPROVED PAYROLL SNAPSHOT SUMMARY",
            "payroll-summary.pdf",
            reference=str(run_id),
            source_date=snapshot.pay_date,
            status=snapshot.status,
            document_label="Confidential payroll record",
        ),
        (
            PdfTextBlock(f"{snapshot.period_start} to {snapshot.period_end}", "Pay period"),
            PdfTable(
                ("Payslips published", "Period closed"),
                (
                    (
                        snapshot.payslips_published_at or "Unpublished",
                        snapshot.closed_at or "Open",
                    ),
                ),
            ),
            PdfTable(
                ("Gross pay", "Deductions", "Net pay"),
                ((snapshot.gross, snapshot.deductions, snapshot.net),),
                f"Approved totals ({snapshot.currency})",
            ),
        ),
        source_identity=(snapshot.digest,),
    )
