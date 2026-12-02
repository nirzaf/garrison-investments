"""Print layouts for plain, already authorized business-document snapshots."""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
from html import escape
from io import BytesIO
from tempfile import SpooledTemporaryFile
from typing import IO
from uuid import UUID

from PIL import Image as PillowImage
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    CondPageBreak,
    Image,
    LayoutError,
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    TableStyle,
)

from app.utils.exceptions import AppException

PDF_CONTENT_TYPE = "application/pdf"
TEMPLATE_VERSION = "garrisons-print-v1"
MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PDF_ROWS = 1000
MAX_PDF_PAGES = 100
MAX_TEXT_CHARACTERS = 100_000
MAX_IMAGE_BYTES = 1024 * 1024
MAX_IMAGES = 20
_SPOOL_THRESHOLD = 2 * 1024 * 1024
_TEAL = HexColor("#0F766E")
_INK = HexColor("#1F2937")
_MUTED = HexColor("#475569")
_RULE = HexColor("#CBD5E1")

type PdfCell = str | int | Decimal | date | datetime | None


@dataclass(frozen=True)
class PdfBrand:
    name: str = "Garrisons Investments"
    version: str = "garrisons-text-v1"


@dataclass(frozen=True)
class PdfMetadata:
    title: str
    filename: str
    reference: str | None = None
    status: str | None = None
    source_date: date | str | None = None
    as_of: datetime | date | None = None
    revision: int | None = None
    document_label: str | None = None


@dataclass(frozen=True)
class PdfTextBlock:
    text: str
    title: str | None = None


@dataclass(frozen=True)
class PdfTable:
    headers: tuple[str, ...]
    rows: tuple[tuple[PdfCell, ...], ...]
    title: str | None = None
    column_weights: tuple[int, ...] = ()


@dataclass(frozen=True)
class PdfImage:
    content: bytes
    caption: str


@dataclass(frozen=True)
class PdfDocumentSpec:
    metadata: PdfMetadata
    blocks: tuple[PdfTextBlock | PdfTable | PdfImage, ...]
    brand: PdfBrand = PdfBrand()
    wide: bool = False
    source_identity: tuple[str, ...] = ()


@dataclass(frozen=True)
class RenderedPdf:
    stream: IO[bytes]
    filename: str
    size: int
    sha256: str
    page_count: int
    template_version: str = TEMPLATE_VERSION


def pdf_limit() -> AppException:
    return AppException(
        "This document is too large. Narrow the filters or select fewer photos.",
        status_code=422,
        error_code="PDF_LIMIT_EXCEEDED",
    )


def _unsupported_text() -> AppException:
    return AppException(
        "Some text cannot be printed with the available document fonts.",
        status_code=422,
        error_code="PDF_UNSUPPORTED_TEXT",
    )


def _text(value: PdfCell) -> str:
    if value is None:
        return "Not available"
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def _safe_text(value: PdfCell) -> str:
    raw = unicodedata.normalize("NFC", _text(value)).replace("\r\n", "\n").replace("\r", "\n")
    raw = raw.replace("\t", "    ")
    if any(unicodedata.category(char) in {"Cc", "Cf"} for char in raw if char != "\n"):
        raise _unsupported_text()
    try:
        raw.encode("cp1252")
    except UnicodeEncodeError:
        raise _unsupported_text() from None
    return raw


def _paragraph_markup(value: PdfCell) -> str:
    return escape(_safe_text(value)).replace("\n", "<br/>")


def _paragraph(value: PdfCell, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_paragraph_markup(value), style)


def _filename(filename: str) -> str:
    leaf = filename.replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".pdf")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", leaf).strip(".-_")[:140]
    return f"{stem or 'document'}.pdf"


def canonical_pdf_digest(value: object) -> str:
    def encode(item: object) -> object:
        if isinstance(item, Decimal):
            return format(item, "f")
        if isinstance(item, (date, datetime)):
            return item.isoformat()
        if isinstance(item, UUID):
            return str(item)
        if isinstance(item, bytes):
            return {"sha256": sha256(item).hexdigest(), "size": len(item)}
        if is_dataclass(item) and not isinstance(item, type):
            return asdict(item)
        raise TypeError("Unsupported document snapshot value")

    payload = json.dumps(
        value,
        default=encode,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    return sha256(payload).hexdigest()


class _PdfLimitReached(Exception):
    pass


class _BoundedOutput:
    def __init__(self, stream: IO[bytes]) -> None:
        self.stream = stream

    def write(self, data: bytes) -> int:
        if self.stream.tell() + len(data) > MAX_PDF_BYTES:
            raise _PdfLimitReached()
        return self.stream.write(data)


def _fit_image(image: PdfImage, width: float) -> Image:
    if not 0 < len(image.content) <= MAX_IMAGE_BYTES:
        raise pdf_limit()
    try:
        with PillowImage.open(BytesIO(image.content), formats=("JPEG", "PNG")) as original:
            if max(original.size) > 2048 or original.width * original.height > 4_000_000:
                raise pdf_limit()
            original.thumbnail((1200, 1200))
            pixels = original.convert("RGB")
            with pixels:
                output = BytesIO()
                pixels.save(output, format="JPEG", quality=86)
                output.seek(0)
                scale = min(width / pixels.width, 340 / pixels.height)
                return Image(output, width=pixels.width * scale, height=pixels.height * scale)
    except PillowImage.DecompressionBombError:
        raise pdf_limit() from None
    except (OSError, ValueError, SyntaxError):
        raise AppException(
            "A selected photo could not be read.",
            status_code=503,
            error_code="FILE_OBJECT_INVALID",
        ) from None


def _table_layout(table: PdfTable, width: float) -> LongTable:
    header = ParagraphStyle(
        "table-header", fontName="Helvetica-Bold", fontSize=9, leading=12, textColor=white
    )
    cell = ParagraphStyle(
        "table-cell",
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=_INK,
        splitLongWords=True,
    )
    weights = table.column_weights or (1,) * len(table.headers)
    # Status, units and withheld values often repeat across a table. Keep
    # formatted strings local to this table and give each cell its own layout.
    markup = lru_cache(maxsize=128)(_paragraph_markup)
    layout = LongTable(
        [
            [Paragraph(markup(value), header) for value in table.headers],
            *[[Paragraph(markup(_text(value)), cell) for value in row] for row in table.rows],
        ],
        colWidths=[width * weight / sum(weights) for weight in weights],
        repeatRows=1,
        splitInRow=1,
        hAlign="LEFT",
    )
    layout.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _TEAL),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LINEBELOW", (0, 1), (-1, -1), 0.3, _RULE),
            ]
        )
    )
    return layout


def _validate_size(spec: PdfDocumentSpec) -> None:
    rows = 0
    image_count = 0
    total_image_bytes = 0
    metadata = spec.metadata
    total_text = sum(
        len(_text(field))
        for field in (
            spec.brand.name,
            metadata.title,
            metadata.filename,
            metadata.reference,
            metadata.status,
            metadata.source_date,
            metadata.as_of,
            metadata.document_label,
        )
    )
    for block in spec.blocks:
        match block:
            case PdfTextBlock(text, title):
                total_text += len(text) + len(title or "")
            case PdfTable(headers, body, title, weights):
                rows += len(body)
                if (
                    rows > MAX_PDF_ROWS
                    or not 1 <= len(headers) <= 12
                    or (weights and (len(weights) != len(headers) or min(weights) <= 0))
                    or any(len(row) != len(headers) for row in body)
                ):
                    raise pdf_limit()
                total_text += sum(map(len, headers)) + len(title or "")
                total_text += sum(len(_text(cell)) for row in body for cell in row)
            case PdfImage(content, caption):
                image_count += 1
                total_image_bytes += len(content)
                total_text += len(caption)
        if (
            total_text > MAX_TEXT_CHARACTERS
            or image_count > MAX_IMAGES
            or total_image_bytes > MAX_IMAGES * MAX_IMAGE_BYTES
        ):
            raise pdf_limit()


def render_document(spec: PdfDocumentSpec) -> RenderedPdf:
    _validate_size(spec)
    stream = SpooledTemporaryFile[bytes](max_size=_SPOOL_THRESHOLD, mode="w+b")
    try:
        metadata = spec.metadata
        page_width, page_height = landscape(A4) if spec.wide else A4
        document = SimpleDocTemplate(
            _BoundedOutput(stream),
            pagesize=(page_width, page_height),
            leftMargin=36,
            rightMargin=36,
            topMargin=54,
            bottomMargin=44,
            title=_safe_text(metadata.title),
            author=_safe_text(spec.brand.name),
            subject=_safe_text(metadata.reference or ""),
            invariant=1,
        )
        width = page_width - 84
        body = ParagraphStyle(
            "document-body",
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=_INK,
            splitLongWords=True,
        )
        section = ParagraphStyle(
            "document-section",
            parent=body,
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=16,
            textColor=_TEAL,
            keepWithNext=True,
        )
        title = ParagraphStyle("document-title", parent=section, fontSize=20, leading=24)
        table_heading = ParagraphStyle("table-section", parent=section, keepWithNext=False)
        story = [_paragraph(metadata.title, title), Spacer(1, 8)]
        for label, value in (
            ("Reference", metadata.reference),
            ("Status", metadata.status),
            ("Source date", metadata.source_date),
            ("As of", metadata.as_of),
            ("Revision", metadata.revision),
        ):
            if value is not None:
                story.append(_paragraph(f"{label} — {_text(value)}", body))
        if metadata.document_label:
            story.append(_paragraph(metadata.document_label, section))
        for block in spec.blocks:
            story.append(Spacer(1, 8))
            match block:
                case PdfTextBlock(text, heading):
                    if heading:
                        story.append(_paragraph(heading, section))
                    story.append(_paragraph(text, body))
                case PdfTable():
                    if block.title:
                        # Reserve room for the heading, column labels and the first row.
                        # The table itself remains free to split in the current frame.
                        story.extend([CondPageBreak(58), _paragraph(block.title, table_heading)])
                    story.append(_table_layout(block, width))
                case PdfImage():
                    story.extend([_fit_image(block, width), _paragraph(block.caption, body)])

        page_count = 0

        def page(canvas: Canvas, _document: SimpleDocTemplate) -> None:
            nonlocal page_count
            page_count += 1
            if page_count > MAX_PDF_PAGES:
                raise _PdfLimitReached()
            canvas.saveState()
            canvas.setFillColor(_TEAL)
            canvas.setFont("Helvetica-Bold", 11)
            canvas.drawString(36, page_height - 28, _safe_text(spec.brand.name))
            canvas.setStrokeColor(_RULE)
            canvas.line(36, page_height - 38, page_width - 36, page_height - 38)
            canvas.line(36, 37, page_width - 36, 37)
            canvas.setFillColor(_MUTED)
            canvas.setFont("Helvetica", 9)
            canvas.drawRightString(page_width - 36, 23, f"Page {page_count}")
            canvas.restoreState()

        document.build(story, onFirstPage=page, onLaterPages=page)
        size = stream.tell()
        stream.seek(0)
        if size <= 5 or not stream.read(5) == b"%PDF-" or page_count == 0:
            raise ValueError("Invalid rendered PDF")
        stream.seek(0)
        digest = sha256()
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
        stream.seek(0)
        return RenderedPdf(
            stream,
            _filename(metadata.filename),
            size,
            digest.hexdigest(),
            page_count,
        )
    except BaseException as error:
        stream.close()
        if isinstance(error, (LayoutError, _PdfLimitReached)):
            raise pdf_limit() from None
        raise


def render_pdf_bytes(spec: PdfDocumentSpec) -> bytes:
    rendered = render_document(spec)
    with rendered.stream:
        return rendered.stream.read()
