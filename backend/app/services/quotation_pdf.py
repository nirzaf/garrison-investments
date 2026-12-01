"""Build quotation print snapshots from a saved register record and explicit line inputs."""

from dataclasses import dataclass, replace
from decimal import ROUND_HALF_UP, Decimal

from app.business_policy import MAX_MONEY
from app.models.quotation import Quotation
from app.schemas.quotations import QuotationPdfComposition
from app.services.pdf_rendering import (
    TEMPLATE_VERSION,
    PdfBrand,
    PdfCell,
    PdfDocumentSpec,
    PdfMetadata,
    PdfTable,
    PdfTextBlock,
    canonical_pdf_digest,
)
from app.utils.exceptions import AppException, ErrorDetail

_CENT = Decimal("0.01")
_BRAND = PdfBrand()


@dataclass(frozen=True)
class QuotationPrintSource:
    document: PdfDocumentSpec
    snapshot: dict[str, object]
    digest: str

    def preview(self) -> PdfDocumentSpec:
        return replace(
            self.document,
            metadata=replace(self.document.metadata, document_label="PREVIEW — NOT ISSUED"),
        )


def _field_error(
    field: str,
    message: str,
    *,
    code: str = "VALIDATION_ERROR",
) -> AppException:
    return AppException(
        message,
        status_code=422,
        error_code=code,
        errors=[ErrorDetail(field=field, message=message)],
    )


def quotation_print_source(
    quotation: Quotation,
    composition: QuotationPdfComposition,
) -> QuotationPrintSource:
    if composition.valid_until is not None and composition.valid_until < quotation.quotation_date:
        raise _field_error(
            "composition.valid_until",
            "Validity must be on or after the quotation date.",
        )
    rows: list[tuple[PdfCell, ...]] = []
    lines: list[dict[str, str]] = []
    subtotal = discounts = Decimal("0.00")
    for index, line in enumerate(composition.lines):
        quantity = Decimal(line.quantity)
        rate = Decimal(line.unit_rate)
        discount = Decimal(line.discount_amount)
        gross = (quantity * rate).quantize(_CENT, rounding=ROUND_HALF_UP)
        if gross > MAX_MONEY:
            raise _field_error(
                f"composition.lines.{index}.unit_rate",
                "The line amount exceeds the limit.",
            )
        if discount > gross:
            raise _field_error(
                f"composition.lines.{index}.discount_amount",
                "The discount cannot exceed the line amount.",
            )
        net = gross - discount
        subtotal += gross
        discounts += discount
        rows.append(
            (
                line.description,
                line.unit,
                quantity,
                rate.quantize(_CENT),
                gross,
                discount.quantize(_CENT),
                net,
            )
        )
        lines.append(
            {
                "description": line.description,
                "unit": line.unit,
                "quantity": format(quantity, "f"),
                "unit_rate": format(rate, ".2f"),
                "gross": format(gross, ".2f"),
                "discount_amount": format(discount, ".2f"),
                "net": format(net, ".2f"),
            }
        )
    tax = Decimal(composition.tax_amount)
    total = subtotal - discounts + tax
    if any(amount > MAX_MONEY for amount in (subtotal, discounts, total)):
        raise _field_error("composition.lines", "The quotation amount exceeds the limit.")
    if total != quotation.amount:
        raise _field_error(
            "composition.lines",
            "The lines, discounts and tax must match the saved quotation amount.",
            code="QUOTATION_PDF_TOTAL_MISMATCH",
        )

    saved = {
        "id": str(quotation.id),
        "quotation_number": quotation.quotation_number,
        "client_name": quotation.client_name,
        "description": quotation.description,
        "quotation_date": quotation.quotation_date.isoformat(),
        "status": quotation.status,
        "record_revision": quotation.record_revision,
        "currency": quotation.currency,
        "amount": format(quotation.amount, ".2f"),
    }
    snapshot: dict[str, object] = {
        "template_version": TEMPLATE_VERSION,
        "brand": {"name": _BRAND.name, "version": _BRAND.version},
        "record": saved,
        "composition": {
            **composition.model_dump(mode="json", exclude={"lines", "tax_amount"}),
            "lines": lines,
            "tax_amount": format(tax, ".2f"),
        },
        "totals": {
            "subtotal": format(subtotal, ".2f"),
            "discounts": format(discounts, ".2f"),
            "total": format(total, ".2f"),
        },
    }
    currency = quotation.currency
    details = [quotation.client_name]
    if composition.client_address:
        details.append(composition.client_address)
    if composition.client_reference:
        details.append(f"Client reference: {composition.client_reference}")
    if composition.valid_until is not None:
        details.append(f"Valid until: {composition.valid_until.isoformat()}")
    blocks: list[PdfTextBlock | PdfTable] = [
        PdfTextBlock("\n".join(details), "Client"),
        PdfTextBlock(quotation.description, "Description"),
        PdfTable(
            ("Item", "Unit", "Quantity", "Rate", "Gross", "Discount", "Net"),
            tuple(rows),
            f"Items ({currency})",
            (5, 2, 3, 3, 3, 3, 3),
        ),
        PdfTable(
            ("Subtotal", "Discounts", "Tax", "Grand total"),
            ((subtotal, discounts, tax.quantize(_CENT), total),),
            f"Totals ({currency})",
        ),
    ]
    if composition.terms:
        blocks.append(PdfTextBlock(composition.terms, "Terms"))
    if composition.notes:
        blocks.append(PdfTextBlock(composition.notes, "Notes"))
    return QuotationPrintSource(
        document=PdfDocumentSpec(
            PdfMetadata(
                "QUOTATION",
                f"quotation-{quotation.quotation_number}.pdf",
                reference=quotation.quotation_number,
                status=f"{quotation.status} (internal)",
                source_date=quotation.quotation_date,
                revision=quotation.record_revision,
                document_label="Prepared from the saved quotation record",
            ),
            tuple(blocks),
            _BRAND,
        ),
        snapshot=snapshot,
        digest=canonical_pdf_digest(snapshot),
    )


def quotation_record_document(quotation: Quotation) -> PdfDocumentSpec:
    return PdfDocumentSpec(
        PdfMetadata(
            "QUOTATION RECORD SUMMARY",
            f"quotation-{quotation.quotation_number}-record.pdf",
            reference=quotation.quotation_number,
            status=quotation.status,
            source_date=quotation.quotation_date,
            revision=quotation.record_revision,
            document_label="NOT AN ISSUED QUOTATION",
        ),
        (
            PdfTextBlock(quotation.client_name, "Client"),
            PdfTextBlock(quotation.description, "Description"),
            PdfTextBlock(f"{quotation.currency} {quotation.amount:.2f}", "Recorded amount"),
        ),
    )
