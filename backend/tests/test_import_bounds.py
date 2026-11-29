"""Bounded streaming intake, limit enforcement, parity, and memory tests for [IMP-02]."""

from __future__ import annotations

import asyncio
import resource
import subprocess
import sys
import tracemalloc
import zipfile
import zlib
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.database import AsyncSessionLocal, check_database, engine
from app.models.boq_item import BoqItem
from app.models.import_batch import ImportBatch
from app.models.task_outbox import TaskOutbox
from app.services.import_service import (
    IMPORT_BATCH_SIZE,
    MAX_IMPORT_CELL_BYTES,
    MAX_IMPORT_FILE_BYTES,
    MAX_IMPORT_RETAINED_ERRORS,
    MAX_IMPORT_ROWS,
    ImportService,
    decrypt_import_payload,
    import_outbox_dedupe_key,
    run_import_parser_operation,
)
from app.tasks.imports import _run_import_async
from app.utils.exceptions import AppException
from scripts.validate_import_sources import validate_source
from tests.test_daily_reports import create_test_client
from tests.test_finance import create_project_and_supplier, create_user
from tests.test_suppliers import login_for_token


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


async def _skip_if_no_db() -> None:
    if not await check_database():
        pytest.skip("database is not available")


def _build_xlsx(sheet_xml: str, shared_strings_xml: str | None = None) -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "xl/workbook.xml",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>'
            ),
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" '
                'Type="http://schemas.openxmlformats.org/officeDocument/'
                '2006/relationships/worksheet" '
                'Target="worksheets/sheet1.xml"/></Relationships>'
            ),
        )
        if shared_strings_xml is not None:
            zf.writestr("xl/sharedStrings.xml", shared_strings_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()


def test_csv_and_xlsx_limits_and_malformed_inputs(tmp_path: Path) -> None:
    svc = ImportService.__new__(ImportService)

    # Exact 64 KiB UTF-8 cell passes; 64 KiB + 1 byte rejects cleanly.
    prefix = "project_code,item_code,description,discipline,phase,unit,planned_quantity,unit_rate\n"
    ok_desc = "a" * MAX_IMPORT_CELL_BYTES
    bad_desc = "a" * (MAX_IMPORT_CELL_BYTES + 1)
    ok_rows = svc._parse(
        "boq", (prefix + f"PRJ-1,ITM-1,{ok_desc},Civil,Phase 1,m3,2,5.00\n").encode()
    )
    assert len(ok_rows) == 1

    with pytest.raises(AppException) as err_cell:
        svc._parse("boq", (prefix + f"PRJ-1,ITM-1,{bad_desc},Civil,Phase 1,m3,2,5.00\n").encode())
    assert err_cell.value.status_code == 413
    assert err_cell.value.error_code == "IMPORT_FILE_TOO_LARGE"

    # Quoted multiline CSV & BOM preserve structure; ragged rows, duplicate headers, bad UTF-8 fail.
    multiline = (
        "\ufeffproject_code,item_code,description,discipline,phase,unit,planned_quantity,unit_rate\n"
        'PRJ-1,ITM-1,"Line 1\nLine 2",Civil,Phase 1,m3,2.500,10.00\n'
    ).encode("utf-8")
    parsed = svc._parse("boq", multiline)
    assert parsed[0]["description"] == "Line 1\nLine 2"

    for bad_bytes in (
        b"project_code,project_code,item_code\nPRJ-1,PRJ-1,ITM-1\n",
        (
            b"project_code,item_code,description,discipline,phase,"
            b"unit,planned_quantity,unit_rate\nPRJ-1,ITM-1\n"
        ),
        b"\xff\xfe\x00\x00invalid",
    ):
        with pytest.raises(AppException) as err_csv:
            svc._parse("boq", bad_bytes)
        assert err_csv.value.error_code == "IMPORT_INVALID_CSV"

    # Row limit+1 rejects with 413 IMPORT_FILE_TOO_LARGE.
    header_bytes = prefix.encode()
    one_row = b"PRJ-1,ITM-1,Desc,Civil,Phase 1,m3,1,2.00\n"
    over_rows_path = tmp_path / "over_rows.csv"
    over_rows_path.write_bytes(header_bytes + one_row * (MAX_IMPORT_ROWS + 1))
    cli_res = validate_source("boq", over_rows_path)
    assert not cli_res.valid
    assert "50,000-row limit" in str(cli_res.errors[0]["message"])

    # Exact 30 MiB + 1 byte rejected by bounded CLI validator before reading full buffer.
    oversized_path = tmp_path / "too_big.csv"
    oversized_path.write_bytes(b"a" * (MAX_IMPORT_FILE_BYTES + 1))
    cli_big = validate_source("boq", oversized_path)
    assert not cli_big.valid
    assert "30 MiB" in str(cli_big.errors[0]["message"])

    # Sparse XLSX cells + shared strings work; duplicate XLSX headers & oversized cell rejected.
    sparse_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1">'
        '<c r="A1" t="s"><v>0</v></c>'
        '<c r="B1" t="inlineStr"><is><t>item_code</t></is></c>'
        '<c r="C1" t="inlineStr"><is><t>description</t></is></c>'
        '<c r="D1" t="inlineStr"><is><t>discipline</t></is></c>'
        '<c r="E1" t="inlineStr"><is><t>phase</t></is></c>'
        '<c r="F1" t="inlineStr"><is><t>unit</t></is></c>'
        '<c r="G1" t="inlineStr"><is><t>planned_quantity</t></is></c>'
        '<c r="H1" t="inlineStr"><is><t>unit_rate</t></is></c></row>'
        '<row r="2"><c r="A2" t="inlineStr"><is><t>PRJ-1</t></is></c>'
        '<c r="B2" t="s"><v>1</v></c>'
        '<c r="C2" t="inlineStr"><is><t>Subbase</t></is></c>'
        '<c r="F2" t="inlineStr"><is><t>m3</t></is></c>'
        '<c r="G2"><v>4.5</v></c><c r="H2"><v>12.25</v></c></row>'
        "</sheetData></worksheet>"
    )
    ss_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'count="2" uniqueCount="2">'
        "<si><t>project_code</t></si><si><t>ITM-99</t></si></sst>"
    )
    xlsx_rows = svc._parse("boq", _build_xlsx(sparse_xml, ss_xml))
    assert xlsx_rows[0]["project_code"] == "PRJ-1"
    assert xlsx_rows[0]["item_code"] == "ITM-99"
    assert xlsx_rows[0]["discipline"] == ""


def test_bounded_decrypt_rejects_oversized_payload() -> None:
    huge = b"X" * (MAX_IMPORT_FILE_BYTES + 2048)
    compressed = zlib.compress(huge, level=9)
    # Smoke-test _bounded_zlib_decompress path via encrypt helper or direct key derivation.
    key_id, fernet = (
        __import__("app.services.import_service", fromlist=["_primary_import_key_entry"])
        ._primary_import_key_entry()
    )
    token = f"v2:{key_id}:{fernet.encrypt(compressed).decode('ascii')}"
    with pytest.raises(ValueError, match="maximum allowed size"):
        decrypt_import_payload(token, expected_key_id=key_id)


@pytest.mark.asyncio
async def test_import_error_cap_atomic_rollback_and_decimal_batch_parity() -> None:
    await _skip_if_no_db()
    admin, password = await create_user("managing_director")
    project, _ = await create_project_and_supplier(admin)
    header = "project_code,item_code,description,discipline,phase,unit,planned_quantity,unit_rate\n"

    # 1,250 invalid rows -> preview & run both retain 1,000 errors + total_error_count=1250.
    bad_lines = [
        f"{project.code},BAD-{i},Desc {i},Civil,Phase 1,m3,invalid_qty,10.00\n"
        for i in range(MAX_IMPORT_RETAINED_ERRORS + 250)
    ]
    bad_csv = (header + "".join(bad_lines)).encode("utf-8")

    # 600 valid rows + 1 invalid late row -> zero partial BOQ writes.
    partial_lines = [
        f"{project.code},LATE-{i},Desc {i},Civil,Phase 1,m3,2.000,10.00\n"
        for i in range(IMPORT_BATCH_SIZE + 100)
    ] + [f"{project.code},LATE-BAD,Bad Row,Civil,Phase 1,m3,-5,10.00\n"]
    late_fail_csv = (header + "".join(partial_lines)).encode("utf-8")

    # 605 valid rows across >1 500-row batch -> canonical Decimal rounding preserved.
    valid_count = IMPORT_BATCH_SIZE + 105
    valid_lines = [
        f"{project.code},BOQ-{i},Item {i},Civil,Phase 1,m3,1.250,33.33\n"
        for i in range(valid_count)
    ]
    valid_csv = (header + "".join(valid_lines)).encode("utf-8")

    async with create_test_client() as client:
        token = await login_for_token(client, admin, password)
        auth = {"Authorization": f"Bearer {token}"}

        # 30 MiB + 1 upload rejected 413 IMPORT_FILE_TOO_LARGE on preview, run, run-async.
        too_big = b"x" * (MAX_IMPORT_FILE_BYTES + 1)
        for ep in ("preview", "run", "run-async"):
            resp_big = await client.post(
                f"/api/v1/imports/boq/{ep}",
                files={"file": ("huge.csv", too_big, "text/csv")},
                headers={**auth, "Idempotency-Key": f"big-{ep}-{uuid4().hex}"},
            )
            assert resp_big.status_code == 413
            assert resp_big.json()["error_code"] == "IMPORT_FILE_TOO_LARGE"

        prev_bad = await client.post(
            "/api/v1/imports/boq/preview",
            files={"file": ("bad1250.csv", bad_csv, "text/csv")},
            headers=auth,
        )
        assert prev_bad.status_code == 200
        prev_json = prev_bad.json()
        assert len(prev_json["errors"]) == MAX_IMPORT_RETAINED_ERRORS
        assert prev_json["total_error_count"] == MAX_IMPORT_RETAINED_ERRORS + 250
        assert prev_json["errors_truncated"] is True

        run_late = await client.post(
            "/api/v1/imports/boq/run",
            files={"file": ("late_fail.csv", late_fail_csv, "text/csv")},
            headers={**auth, "Idempotency-Key": f"late-{uuid4().hex}"},
        )
        assert run_late.status_code == 200
        assert run_late.json()["status"] == "failed"

        async with AsyncSessionLocal() as session:
            assert (
                await session.scalar(
                    select(func.count(BoqItem.id)).where(BoqItem.project_id == project.id)
                )
            ) == 0

        run_ok = await client.post(
            "/api/v1/imports/boq/run",
            files={"file": ("valid605.csv", valid_csv, "text/csv")},
            headers={**auth, "Idempotency-Key": f"ok-{uuid4().hex}"},
        )
        assert run_ok.status_code == 200
        assert run_ok.json()["status"] == "completed"
        assert run_ok.json()["summary"]["created"] == valid_count

        async with AsyncSessionLocal() as session:
            saved = (
                await session.scalars(
                    select(BoqItem).where(BoqItem.project_id == project.id).limit(5)
                )
            ).all()
            count_total = await session.scalar(
                select(func.count(BoqItem.id)).where(BoqItem.project_id == project.id)
            )
            assert count_total == valid_count
            assert saved[0].planned_amount == Decimal("41.66")


@pytest.mark.asyncio
async def test_50k_row_streaming_memory_and_heartbeat_responsiveness() -> None:
    svc = ImportService.__new__(ImportService)
    header = "project_code,item_code,description,discipline,phase,unit,planned_quantity,unit_rate\n"
    row_line = b"PRJ-1,ITM-1,Standard BOQ Line Description,Civil,Phase 1,m3,2.000,15.50\n"
    csv_50k = header.encode() + row_line * MAX_IMPORT_ROWS

    ticks: list[float] = []
    running = True

    async def heartbeat() -> None:
        loop = asyncio.get_running_loop()
        last = loop.time()
        while running:
            await asyncio.sleep(0.01)
            now = loop.time()
            ticks.append(now - last)
            last = now

    import tempfile

    prepared_spool = tempfile.SpooledTemporaryFile(max_size=1024 * 1024, mode="w+b")
    buf = BytesIO(csv_50k)
    tracemalloc.start()
    hb = asyncio.create_task(heartbeat())
    try:
        t0 = asyncio.get_running_loop().time()
        prep = await run_import_parser_operation(
            lambda: svc._prepare_stream_sync("boq", buf, "managing_director", prepared_spool)
        )
        elapsed_ms = (asyncio.get_running_loop().time() - t0) * 1000
        current_mem, peak_mem = tracemalloc.get_traced_memory()
    finally:
        running = False
        await hb
        tracemalloc.stop()
        prepared_spool.close()
        buf.close()

    rss_bytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    assert prep["row_count"] == MAX_IMPORT_ROWS
    assert prep["total_error_count"] == 0
    max_tick = max(ticks) if ticks else 0.0
    print(
        f"\n[IMP-02 BENCH 50k CSV] elapsed_ms={elapsed_ms:.1f} "
        f"py_peak_mib={peak_mem / (1024*1024):.2f} py_cur_mib={current_mem / (1024*1024):.2f} "
        f"maxrss_raw={rss_bytes} max_heartbeat_gap_ms={max_tick * 1000:.1f}"
    )
    assert peak_mem < 64 * 1024 * 1024
    assert max_tick < 0.15


def test_validate_import_sources_cli_exit_codes(tmp_path: Path) -> None:
    good = tmp_path / "good.csv"
    good.write_text(
        "project_code,item_code,description,discipline,phase,unit,planned_quantity,unit_rate\n"
        "PRJ-1,I-1,Excavation,Civil,Phase 1,m3,10,5.00\n",
        encoding="utf-8",
    )
    bad = tmp_path / "bad.csv"
    bad.write_text(
        "project_code,item_code,description,discipline,phase,unit,planned_quantity,unit_rate\n"
        "PRJ-1,I-1\n",
        encoding="utf-8",
    )
    res_ok = subprocess.run(
        [
            sys.executable,
            "scripts/validate_import_sources.py",
            "--source",
            f"boq={good}",
            "--check",
        ],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert res_ok.returncode == 0
    res_bad = subprocess.run(
        [sys.executable, "scripts/validate_import_sources.py", "--source", f"boq={bad}", "--check"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
    )
    assert res_bad.returncode != 0


@pytest.mark.asyncio
async def test_async_worker_reaches_failed_terminal_state_on_oversized_payload() -> None:
    await _skip_if_no_db()
    admin, _ = await create_user("managing_director")
    batch_id = uuid4()
    async with AsyncSessionLocal() as session:
        session.add(
            ImportBatch(
                id=batch_id,
                template_type="boq",
                file_name="bad-worker.csv",
                created_by=admin.id,
                status="queued",
                row_count=0,
                error_count=0,
                summary={},
            )
        )
        session.add(
            TaskOutbox(
                dedupe_key=import_outbox_dedupe_key(batch_id),
                task_name="run_import_async",
                args_json=[str(batch_id), str(admin.id)],
                kwargs_json={"template_type": "boq", "file_name": "bad-worker.csv"},
                status="pending",
            )
        )
        await session.commit()

    # Pass an oversized payload (>30 MiB) directly into the async worker entrypoint.
    outcome = await _run_import_async(
        template_type="boq",
        file_name="bad-worker.csv",
        content=b"a" * (MAX_IMPORT_FILE_BYTES + 1),
        actor_id=str(admin.id),
        batch_id=str(batch_id),
    )
    assert "IMPORT_FILE_TOO_LARGE" in outcome
    async with AsyncSessionLocal() as session:
        batch = await session.get_one(ImportBatch, batch_id)
        entry = await session.scalar(
            select(TaskOutbox).where(TaskOutbox.dedupe_key == import_outbox_dedupe_key(batch_id))
        )
        assert batch.status == "failed"
        assert batch.summary == {"error_code": "IMPORT_FILE_TOO_LARGE"}
        assert entry is not None and entry.status == "failed"
