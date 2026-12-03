import asyncio
import re
import threading
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from io import BytesIO

import pytest
from PIL import Image

from app.services import pdf_delivery, pdf_rendering
from app.services.pdf_rendering import (
    PdfDocumentSpec,
    PdfImage,
    PdfMetadata,
    PdfTable,
    PdfTextBlock,
    RenderedPdf,
    canonical_pdf_digest,
    render_document,
)
from app.utils.exceptions import AppException
from tests.test_blocking_io_offload import pdf_text


def _spec(*blocks: PdfTextBlock | PdfTable | PdfImage) -> PdfDocumentSpec:
    return PdfDocumentSpec(PdfMetadata("Synthetic document", "../safe.pdf"), blocks)


def test_print_layout_is_repeatable_and_repeats_table_headings() -> None:
    spec = _spec(
        PdfTextBlock('Literal <b>text</b> & "quotes"\r\nNext line.'),
        PdfTable(
            ("Material", "Quantity", "Value"),
            tuple(("Synthetic item", Decimal("12.125"), None) for _ in range(123))
            + (("Verified zero", Decimal("0.000"), Decimal("0.00")),),
        ),
    )
    first = render_document(spec)
    second = render_document(spec)
    with first.stream, second.stream:
        content = first.stream.read()
        text = pdf_text(content)
        assert content == second.stream.read()
        assert first.sha256 == sha256(content).hexdigest()
        assert first.size == len(content)
        assert first.filename == "safe.pdf"
        assert first.page_count > 1
        assert text.count("(Material)") == first.page_count
        printed = "".join(re.findall(r"\(([^()]*)\) Tj", text))
        assert 'Literal <b>text</b> & "quotes"Next line.' in printed
        assert "(12.125)" in text and "(0.000)" in text and "(0.00)" in text
        assert "Not available" in text
        assert f"Page {first.page_count}" in text


@pytest.mark.parametrize("invalid", ["Null\x00byte", "hidden\u202emark", "Unsupported \u65e5"])
def test_pdf_rejects_control_characters_and_missing_glyphs(invalid: str) -> None:
    with pytest.raises(AppException) as error:
        render_document(_spec(PdfTextBlock(invalid)))
    assert error.value.error_code == "PDF_UNSUPPORTED_TEXT"


def test_pdf_bounds_reject_excess_rows_pages_and_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(AppException) as row_error:
        render_document(_spec(PdfTable(("Item",), (("Test",),) * 1001)))
    assert row_error.value.error_code == "PDF_LIMIT_EXCEEDED"

    monkeypatch.setattr(pdf_rendering, "MAX_PDF_PAGES", 1)
    with pytest.raises(AppException) as page_error:
        render_document(_spec(PdfTable(("Item",), (("Test",),) * 200)))
    assert page_error.value.error_code == "PDF_LIMIT_EXCEEDED"

    monkeypatch.setattr(pdf_rendering, "MAX_PDF_BYTES", 100)
    with pytest.raises(AppException) as byte_error:
        render_document(_spec(PdfTextBlock("Test")))
    assert byte_error.value.error_code == "PDF_LIMIT_EXCEEDED"


def test_pdf_limits_source_images_and_rejects_invalid_images() -> None:
    with pytest.raises(AppException) as invalid:
        render_document(_spec(PdfImage(b"not an image", "Synthetic photo")))
    assert invalid.value.error_code == "FILE_OBJECT_INVALID"

    output = BytesIO()
    with Image.new("RGB", (2049, 1), "black") as image:
        image.save(output, format="PNG")
    with pytest.raises(AppException) as oversized:
        render_document(_spec(PdfImage(output.getvalue(), "Synthetic photo")))
    assert oversized.value.error_code == "PDF_LIMIT_EXCEEDED"


def test_snapshot_fingerprint_preserves_decimal_precision_and_order() -> None:
    spec = _spec(PdfTable(("Qty",), ((Decimal("10.001"),), (Decimal("10.002"),))))
    reordered = replace(
        spec, blocks=(PdfTable(("Qty",), ((Decimal("10.002"),), (Decimal("10.001"),))),)
    )
    assert canonical_pdf_digest(spec) == canonical_pdf_digest(spec)
    assert canonical_pdf_digest(spec) != canonical_pdf_digest(reordered)
    assert canonical_pdf_digest({"a": Decimal("0.00")}) != canonical_pdf_digest({"a": None})


@pytest.mark.asyncio
@pytest.mark.parametrize("abandon", ["cancel", "timeout"])
async def test_abandoned_renders_hold_capacity_and_close_their_output(
    monkeypatch: pytest.MonkeyPatch,
    abandon: str,
) -> None:
    started = threading.Barrier(3)
    release = threading.Event()
    outputs: list[RenderedPdf] = []
    spec = _spec(PdfTextBlock("Synthetic"))

    def long_render(document: PdfDocumentSpec) -> RenderedPdf:
        started.wait(timeout=3)
        if not release.wait(timeout=3):
            raise RuntimeError("Test render did not settle")
        output = render_document(document)
        outputs.append(output)
        return output

    monkeypatch.setattr(pdf_delivery, "render_document", long_render)
    if abandon == "timeout":
        monkeypatch.setattr(pdf_delivery, "_RENDER_SECONDS", 0.25)
    tasks = [asyncio.create_task(pdf_delivery.render_pdf_with_limits(spec)) for _ in range(2)]
    try:
        await asyncio.to_thread(started.wait, 3)
        if abandon == "cancel":
            for task in tasks:
                task.cancel()
        for result in await asyncio.gather(*tasks, return_exceptions=True):
            if abandon == "cancel":
                assert isinstance(result, asyncio.CancelledError)
            else:
                assert isinstance(result, AppException)
                assert result.status_code == 503
                assert result.error_code == "PDF_GENERATION_BUSY"
                assert result.headers == {"Retry-After": "5"}
        monkeypatch.setattr(pdf_delivery, "_QUEUE_SECONDS", 0.01)
        waiting = await asyncio.gather(
            *(pdf_delivery.render_pdf_with_limits(spec) for _ in range(6)),
            return_exceptions=True,
        )
        for busy in waiting:
            assert isinstance(busy, AppException)
            assert busy.error_code == "PDF_GENERATION_BUSY"
            assert busy.headers == {"Retry-After": "5"}
    finally:
        release.set()
    async with asyncio.timeout(3):
        while len(outputs) != 2 or any(not result.stream.closed for result in outputs):
            await asyncio.sleep(0.01)
    monkeypatch.setattr(pdf_delivery, "render_document", render_document)
    monkeypatch.setattr(pdf_delivery, "_QUEUE_SECONDS", 3)
    monkeypatch.setattr(pdf_delivery, "_RENDER_SECONDS", 3)
    with (await pdf_delivery.render_pdf_with_limits(spec)).stream as recovered:
        assert recovered.read(5) == b"%PDF-"
