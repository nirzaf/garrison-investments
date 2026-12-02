"""Scoped reads and private downloads from the portal's business-document APIs."""

from __future__ import annotations

import argparse
import hashlib
import re
from datetime import date
from pathlib import Path
from typing import Any

from scripts.garrisonctl_access import query
from scripts.garrisonctl_common import (
    CONFLICT,
    CLIError,
    Context,
    Registry,
    require_private_destination,
    uuid_arg,
    write_private_bytes,
)

API = "/api/v1"
MAX_DOCUMENT_BYTES = 60 * 1024 * 1024
MAX_PDF_BYTES = 20 * 1024 * 1024
_SHA256 = re.compile(r"[0-9a-f]{64}")


def _select(record: Any, fields: str) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise CLIError("The portal did not return a record.", CONFLICT)
    return {key: record[key] for key in fields.split() if key in record}


def _record(ctx: Context, collection: str, record_id: str) -> dict[str, Any]:
    row = ctx.request("GET", f"{API}/{collection}/{record_id}")
    if not isinstance(row, dict) or row.get("id") != record_id:
        raise CLIError("The portal returned a different record.", CONFLICT)
    return row


def document_summary(record: Any) -> dict[str, Any]:
    result = _select(
        record,
        "id title document_type classification project_id status active_version updated_at "
        "allowed_actions",
    )
    result["versions"] = [
        _select(
            version,
            "id version status classification size_bytes storage_availability allowed_actions",
        )
        for version in record["versions"]
    ]
    return result


def document_status(ctx: Context, document_id: str) -> dict[str, Any]:
    return document_summary(_record(ctx, "documents", document_id))


def quotation_summary(record: Any) -> dict[str, Any]:
    return _select(
        record, "id quotation_number quotation_date status record_revision can_edit currency amount"
    )


def quotation_status(ctx: Context, quotation_id: str) -> dict[str, Any]:
    return quotation_summary(_record(ctx, "quotations", quotation_id))


def quotation_versions(ctx: Context, quotation_id: str, limit: int, offset: int) -> dict[str, Any]:
    page = ctx.request(
        "GET",
        f"{API}/quotations/{quotation_id}/attachments",
        params={"limit": limit, "offset": offset},
    )
    return {
        "total": page["total"],
        "items": [
            _select(
                row,
                "id version size_bytes source_kind generated_from_revision generated_at "
                "uploaded_at",
            )
            for row in page["items"]
        ],
    }


def _download(
    ctx: Context,
    path: str,
    output: Path,
    *,
    size: int | None = None,
    pdf: bool = False,
    rendered_pdf: bool = False,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    # Do not consume a delivery or write to an existing destination.
    require_private_destination(output)
    maximum = MAX_PDF_BYTES if rendered_pdf else MAX_DOCUMENT_BYTES
    if size is not None and (type(size) is not int or not 0 < size <= maximum):
        raise CLIError("The registered file size is invalid.", CONFLICT)
    payload = bytearray()
    with ctx.stream("GET", path, params=params, follow_redirects=False) as response:
        if response.status_code != 200 or (
            pdf and response.headers.get("content-type", "").split(";", 1)[0] != "application/pdf"
        ):
            raise CLIError("The portal did not deliver the requested file.", CONFLICT)
        length = response.headers.get("content-length")
        if length is not None:
            if not length.isdecimal() or not 0 < int(length) <= maximum:
                raise CLIError("The delivered file size is invalid.", CONFLICT)
            if size is not None and size != int(length):
                raise CLIError("The delivery does not match the registered file size.", CONFLICT)
            size = int(length)
        expected = response.headers.get("x-document-sha256")
        if size is None:
            raise CLIError("The delivered file size is missing.", CONFLICT)
        if rendered_pdf and (not expected or not _SHA256.fullmatch(expected)):
            raise CLIError("The PDF integrity headers are incomplete.", CONFLICT)
        for chunk in response.iter_bytes(chunk_size=1024 * 1024):
            if len(payload) + len(chunk) > size:
                raise CLIError("The downloaded file exceeds the permitted size.", CONFLICT)
            payload.extend(chunk)
    digest = hashlib.sha256(payload).hexdigest()
    if (
        not payload
        or (pdf and not payload.startswith(b"%PDF-"))
        or (size is not None and len(payload) != size)
        or (expected is not None and expected != digest)
    ):
        raise CLIError("The downloaded file did not pass integrity verification.", CONFLICT)
    write_private_bytes(output, bytes(payload))
    return {"size_bytes": len(payload), "sha256": digest, "written_to_private_file": True}


def _authenticated_locator(link: Any, path: str, *, field: str = "url") -> None:
    if not isinstance(link, dict) or (
        link.get(field) != path
        or link.get("requires_auth") is not True
        or type(link.get("expires_in_seconds")) is not int
        or link["expires_in_seconds"] != 0
    ):
        raise CLIError(
            "The portal did not return the exact authenticated file reference.", CONFLICT
        )


def _document_download(args: argparse.Namespace, ctx: Context) -> dict[str, Any]:
    require_private_destination(args.output)
    base = f"{API}/documents/{args.document_id}/download"
    path = f"{base}/content?version_id={args.version_id}"
    link = ctx.request("GET", base, params={"version_id": args.version_id})
    _authenticated_locator(link, path)
    record = document_status(ctx, args.document_id)
    version = next((row for row in record["versions"] if row.get("id") == args.version_id), None)
    if version is None:
        raise CLIError("The selected document version is unavailable.", CONFLICT)
    result = _download(ctx, path, args.output, size=version["size_bytes"])
    return {"document_id": args.document_id, "version_id": args.version_id, **result}


def _quotation_download(args: argparse.Namespace, ctx: Context) -> dict[str, Any]:
    path = f"{API}/quotations/{args.quotation_id}/attachments/{args.attachment_id}/content"
    return _download(ctx, path, args.output, pdf=True)


def _hr_download(args: argparse.Namespace, ctx: Context, *, offer: bool) -> dict[str, Any]:
    require_private_destination(args.output)
    base = (
        f"{API}/hr/offers/{args.offer_id}/document"
        if offer
        else f"{API}/hr/me/documents/{args.document_id}/download"
    )
    link = ctx.request("GET", base)
    path = f"{base}/content"
    _authenticated_locator(link, path, field="download_url")
    version = link.get("version_number")
    if offer and (type(version) is not int or version < 1):
        raise CLIError("The approved offer version is unavailable.", CONFLICT)
    if not offer and link.get("document_id") != args.document_id:
        raise CLIError("The portal returned a different HR document.", CONFLICT)
    receipt = _download(ctx, path, args.output, pdf=offer)
    if offer:
        # The offer pins its attachment. The self-service route reads the current release.
        receipt["version_number"] = version
    return receipt


def _list_records(
    args: argparse.Namespace, ctx: Context, *, collection: str, fields: tuple[str, ...]
) -> dict[str, Any]:
    query = {field: getattr(args, field) for field in fields if getattr(args, field) is not None}
    payload = ctx.request("GET", f"{API}/{collection}", params=query)
    project = document_summary if collection == "documents" else quotation_summary
    result = _select(payload, "total status_counts")
    return {**result, "items": [project(row) for row in payload["items"]]}


def _pdf(args: argparse.Namespace, ctx: Context, route: str, *filters: str) -> dict[str, Any]:
    return _download(
        ctx,
        API + route.format(**vars(args)),
        args.output,
        pdf=True,
        rendered_pdf=True,
        params=query(args, *filters) if filters else None,
    )


def _date_arg(raw: str) -> str:
    return date.fromisoformat(raw).isoformat()


def _register_filtered_pdfs(registry: Registry) -> None:
    def register_pdf(
        command: str, route: str, permission: str, *filters: str
    ) -> argparse.ArgumentParser:
        leaf = registry.add(
            command,
            lambda a, c: _pdf(a, c, route, *filters),
            permission=permission,
            help="Save the authorized PDF for the selected filters and verify its checksum",
        )
        leaf.add_argument("--output", type=Path, required=True)
        return leaf

    leaf = register_pdf(
        "projects progress-pdf",
        "/export/project-progress.pdf",
        "scoped analytics read",
        "project_id",
        "date_from",
        "date_to",
        "location",
        "department",
    )
    leaf.add_argument("--project-id", type=uuid_arg)
    leaf.add_argument("--date-from", type=_date_arg, metavar="YYYY-MM-DD")
    leaf.add_argument("--date-to", type=_date_arg, metavar="YYYY-MM-DD")
    leaf.add_argument("--location")
    leaf.add_argument("--department")

    leaf = register_pdf(
        "inventory stock-pdf",
        "/inventory/stock.pdf",
        "inventory:view",
        "location_id",
        "search",
        "limit",
        "offset",
    )
    leaf.add_argument("--location-id", type=uuid_arg, required=True)
    leaf.add_argument("--search")
    leaf.add_argument("--limit", type=int, default=50)
    leaf.add_argument("--offset", type=int, default=0)

    leaf = register_pdf(
        "hr site-attendance pdf",
        "/hr/site-attendance/report.pdf",
        "scoped site attendance read",
        "project_id",
        "work_date",
        "limit",
        "offset",
    )
    leaf.add_argument("--project-id", type=uuid_arg, required=True)
    leaf.add_argument("--work-date", type=_date_arg, metavar="YYYY-MM-DD", required=True)
    leaf.add_argument("--limit", type=int, default=30)
    leaf.add_argument("--offset", type=int, default=0)


def register(registry: Registry) -> None:
    _register_filtered_pdfs(registry)
    for collection, permission, identifier, status in (
        ("documents", "documents:view", "document_id", document_status),
        ("quotations", "quotations:view", "quotation_id", quotation_status),
    ):
        filters = (
            ("project_id", "document_type")
            if collection == "documents"
            else (
                "status",
                "date_from",
                "date_to",
            )
        )
        fields = ("limit", "offset", "search", *filters)
        listing = registry.add(
            f"{collection} list",
            lambda a, c, collection=collection, fields=fields: _list_records(
                a, c, collection=collection, fields=fields
            ),
            permission=permission,
            help=f"List authorized {collection} with server-side filters",
        )
        listing.add_argument("--limit", type=int, default=25)
        listing.add_argument("--offset", type=int, default=0)
        listing.add_argument("--search")
        if collection == "documents":
            listing.add_argument("--project-id", type=uuid_arg)
            listing.add_argument("--document-type")
        else:
            listing.add_argument("--status", choices=("pending", "accepted", "rejected"))
            listing.add_argument("--date-from", type=_date_arg, metavar="YYYY-MM-DD")
            listing.add_argument("--date-to", type=_date_arg, metavar="YYYY-MM-DD")
        show = registry.add(
            f"{collection} show",
            lambda a, c, identifier=identifier, status=status: status(c, getattr(a, identifier)),
            permission=permission,
            help=f"Inspect an authorized {collection.removesuffix('s')} record",
        )
        show.add_argument("--" + identifier.replace("_", "-"), type=uuid_arg, required=True)

    leaf = registry.add(
        "documents download",
        _document_download,
        permission="documents:view",
        help="Download an exact live document version to a new private file",
    )
    leaf.add_argument("--document-id", type=uuid_arg, required=True)
    leaf.add_argument("--version-id", type=uuid_arg, required=True)
    leaf.add_argument("--output", type=Path, required=True)

    leaf = registry.add(
        "quotations versions",
        lambda a, c: quotation_versions(c, a.quotation_id, a.limit, a.offset),
        permission="quotations:view",
        help="List authorized retained quotation PDF versions",
    )
    leaf.add_argument("--quotation-id", type=uuid_arg, required=True)
    leaf.add_argument("--limit", type=int, default=25)
    leaf.add_argument("--offset", type=int, default=0)

    for command, handler, ids, permission, help_text in (
        (
            "quotations download",
            _quotation_download,
            ("quotation_id", "attachment_id"),
            "quotations:view",
            "Download an exact retained quotation PDF",
        ),
        (
            "hr offers download-pdf",
            lambda a, c: _hr_download(a, c, offer=True),
            ("offer_id",),
            "hr:recruitment:manage",
            "Download the approved PDF pinned to the offer",
        ),
        (
            "hr me documents download",
            lambda a, c: _hr_download(a, c, offer=False),
            ("document_id",),
            "linked employee self-service",
            "Download your released HR document",
        ),
    ):
        leaf = registry.add(command, handler, permission=permission, help=help_text)
        for identifier in ids:
            leaf.add_argument("--" + identifier.replace("_", "-"), type=uuid_arg, required=True)
        leaf.add_argument("--output", type=Path, required=True)

    for command, route, ids, permission in (
        (
            "hr letters pdf",
            "/hr/employees/{employee_id}/letters/{letter_id}/pdf",
            ("employee_id", "letter_id"),
            "hr:requests:process",
        ),
        (
            "hr me letters pdf",
            "/hr/me/letters/{letter_id}/pdf",
            ("letter_id",),
            "linked employee self-service",
        ),
        (
            "hr me payslips pdf",
            "/hr/me/payslips/{run_id}/pdf",
            ("run_id",),
            "linked employee with a published payslip",
        ),
        ("projects boq-pdf", "/projects/{project_id}/boq.pdf", ("project_id",), "projects:read"),
        (
            "projects status-pdf",
            "/projects/{project_id}/status.pdf",
            ("project_id",),
            "projects:read",
        ),
        (
            "quotations summary-pdf",
            "/quotations/{quotation_id}/record-summary.pdf",
            ("quotation_id",),
            "quotations:view",
        ),
        (
            "finance invoices record-pdf",
            "/finance/invoices/{invoice_id}/record.pdf",
            ("invoice_id",),
            "financial:view",
        ),
        (
            "finance payments record-pdf",
            "/finance/invoices/{invoice_id}/payments/{payment_id}/record.pdf",
            ("invoice_id", "payment_id"),
            "financial:view",
        ),
        (
            "inventory movements pdf",
            "/inventory/movements/{movement_id}/pdf",
            ("movement_id",),
            "scoped inventory read",
        ),
        (
            "inventory registrations pdf",
            "/inventory/registrations/{registration_id}/pdf",
            ("registration_id",),
            "scoped registration read",
        ),
        (
            "inventory requests pdf",
            "/inventory/requests/{request_id}/pdf",
            ("request_id",),
            "scoped material-request read",
        ),
        (
            "reports evidence-pdf",
            "/reports/{report_id}/evidence.pdf",
            ("report_id",),
            "scoped daily-report read",
        ),
        (
            "reports supervisor-pdf",
            "/supervisor-updates/{update_id}/pdf",
            ("update_id",),
            "scoped supervisor-update read",
        ),
    ):
        pdf_filters: tuple[str, ...] = ()
        if command == "reports evidence-pdf":
            pdf_filters = ("photo_id",)
        elif command == "reports supervisor-pdf":
            pdf_filters = ("photo_id", "project_id")
        leaf = registry.add(
            command,
            lambda a, c, route=route, filters=pdf_filters: _pdf(a, c, route, *filters),
            permission=permission,
            help="Save the authorized PDF and verify the portal's checksum",
        )
        for identifier in ids:
            leaf.add_argument("--" + identifier.replace("_", "-"), type=uuid_arg, required=True)
        if "photo_id" in pdf_filters:
            leaf.add_argument(
                "--photo-id",
                action="append",
                type=uuid_arg,
                help="Select an authorized photo ID, up to 20 by repeating this option",
            )
        if "project_id" in pdf_filters:
            leaf.add_argument("--project-id", type=uuid_arg)
        leaf.add_argument("--output", type=Path, required=True)
