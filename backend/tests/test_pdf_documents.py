"""Document checks against persisted synthetic source records."""

import asyncio
import threading
from decimal import Decimal
from hashlib import sha256
from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from starlette.types import Message, Send

from app.config import get_settings
from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.boq_item import BoqItem
from app.models.finance import Invoice
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.report_export import ReportExport
from app.services import pdf_delivery
from app.services.report_export_service import ReportExportService
from app.services.storage_service import minio_client
from app.utils.time import utc_now
from tests.concurrency_helpers import require_database
from tests.test_blocking_io_offload import pdf_text
from tests.test_daily_reports import (
    create_test_client,
    report_payload_without_materials,
    setup_project_team,
)
from tests.test_finance import add_invoice, add_payment, create_project_and_supplier
from tests.test_finance import create_user as finance_user
from tests.test_finance import login_for_token as finance_login

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def database():
    await engine.dispose()
    await require_database()
    yield
    await engine.dispose()


async def test_finance_and_project_documents_use_current_scope_and_redaction(tmp_path):
    director, director_password = await finance_user("managing_director")
    gpm, gpm_password = await finance_user("group_project_manager")
    mep, mep_password = await finance_user("mep_project_manager")
    foreign, foreign_password = await finance_user("mep_project_manager")
    project, _ = await create_project_and_supplier(director)
    other_project, _ = await create_project_and_supplier(director)
    invoice = await add_invoice(project, Decimal("44419.82"), status="approved")
    payment = await add_payment(invoice, Decimal("125.53"))
    other = await add_payment(await add_invoice(other_project, Decimal("12.00")), Decimal("1.00"))
    async with AsyncSessionLocal.begin() as session:
        session.add_all(
            [
                ProjectMember(project_id=project.id, user_id=gpm.id),
                ProjectMember(project_id=project.id, user_id=mep.id),
                BoqItem(
                    project_id=project.id,
                    item_code=f"QT-{uuid4().hex[:8]}",
                    description="Synthetic filter valve",
                    unit="Nos",
                    planned_quantity=Decimal("3.125"),
                    unit_rate=Decimal("900.00"),
                    planned_amount=Decimal("2812.50"),
                ),
            ]
        )

    async with create_test_client() as client:
        headers = [
            {"Authorization": f"Bearer {await finance_login(client, user, password)}"}
            for user, password in (
                (director, director_password),
                (gpm, gpm_password),
                (mep, mep_password),
                (foreign, foreign_password),
            )
        ]
        for actor in headers[:2]:
            path = f"/api/v1/finance/invoices/{invoice.id}"
            summary = await client.get(f"{path}/record.pdf", headers=actor)
            assert summary.status_code == 200, summary.text
            assert summary.headers["X-Document-SHA256"] == sha256(summary.content).hexdigest()
            assert summary.headers["Cache-Control"] == "private, no-store"
            text = pdf_text(summary.content)
            assert "44419.82" in text and "125.53" in text and "INVOICE RECORD SUMMARY" in text
            assert "Currency was not recorded" in text
            receipt = await client.get(f"{path}/payments/{payment.id}/record.pdf", headers=actor)
            assert receipt.status_code == 200, receipt.text
            assert "125.53" in pdf_text(receipt.content)
            assert "BANK SETTLEMENT" in pdf_text(receipt.content)
            disguised = await client.get(f"{path}/payments/{other.id}/record.pdf", headers=actor)
            assert disguised.status_code == 404
            (tmp_path / "invoice.pdf").write_bytes(summary.content)
            (tmp_path / "payment.pdf").write_bytes(receipt.content)
        assert (await client.get(f"{path}/record.pdf", headers=headers[2])).status_code == 403
        protect_payment = await client.get(
            f"{path}/payments/{payment.id}/record.pdf",
            headers=headers[2],
        )
        assert protect_payment.status_code == 403
        for suffix in ("boq", "status"):
            url = f"/api/v1/projects/{project.id}/{suffix}.pdf"
            allowed = await client.get(url, headers=headers[2])
            assert allowed.status_code == 200, allowed.text
            assert "2812.50" not in pdf_text(allowed.content)
            assert "44419.82" not in pdf_text(allowed.content)
            denied = await client.get(url, headers=headers[3])
            assert denied.status_code in (403, 404)
            assert not denied.content.startswith(b"%PDF-")
            (tmp_path / f"project-{suffix}.pdf").write_bytes(allowed.content)

        path = "/api/v1/export/project-progress.pdf"
        allowed = await client.get(path, params={"project_id": str(project.id)}, headers=headers[2])
        assert allowed.status_code == 200, allowed.text
        assert project.name in pdf_text(allowed.content)
        assert "44419.82" not in pdf_text(allowed.content)
        (tmp_path / "project-progress.pdf").write_bytes(allowed.content)
        denied = await client.get(path, params={"project_id": str(project.id)}, headers=headers[3])
        assert denied.status_code == 403 and denied.json()["error_code"] == "PROJECT_FORBIDDEN"

    async with AsyncSessionLocal() as session:
        record = await session.get_one(Invoice, invoice.id)
        assert (
            record.revision == invoice.revision and record.payment_status == invoice.payment_status
        )


async def test_live_member_revocation_stops_rendered_project_document(monkeypatch):
    director, _ = await finance_user("managing_director")
    mep, password = await finance_user("mep_project_manager")
    project, _ = await create_project_and_supplier(director)
    async with AsyncSessionLocal.begin() as session:
        membership = ProjectMember(project_id=project.id, user_id=mep.id)
        session.add(membership)
        await session.flush()
        member_id = membership.id

    running = threading.Event()
    release = threading.Event()
    original_render = pdf_delivery.render_document

    def gated_render(spec):
        running.set()
        if not release.wait(timeout=5):
            raise RuntimeError("Timed out in synthetic source change test")
        return original_render(spec)

    monkeypatch.setattr(pdf_delivery, "render_document", gated_render)
    async with create_test_client() as client:
        token = await finance_login(client, mep, password)
        request = asyncio.create_task(
            client.get(
                f"/api/v1/projects/{project.id}/boq.pdf",
                headers={"Authorization": f"Bearer {token}"},
            )
        )
        try:
            assert await asyncio.to_thread(running.wait, 4)
            async with AsyncSessionLocal.begin() as session:
                member = await session.get_one(ProjectMember, member_id)
                member.deleted_at = utc_now()
        finally:
            release.set()
        denied = await request
        assert denied.status_code in (403, 404)
        assert not denied.content.startswith(b"%PDF-")
    async with AsyncSessionLocal() as session:
        assert (
            await session.scalar(
                select(ActivityLog.id).where(
                    ActivityLog.entity_id == project.id,
                    ActivityLog.action == "pdf_documents.delivered",
                )
            )
            is None
        )


@pytest.mark.parametrize("change", ["membership", "source"])
async def test_project_pdf_stops_between_chunks_when_access_or_snapshot_changes(
    monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    director, _ = await finance_user("managing_director")
    mep, password = await finance_user("mep_project_manager")
    project, _ = await create_project_and_supplier(director)
    async with AsyncSessionLocal.begin() as session:
        member = ProjectMember(project_id=project.id, user_id=mep.id)
        session.add(member)
        await session.flush()
        member_id = member.id

    chunk_size = 128
    monkeypatch.setattr(pdf_delivery, "_CHUNK_BYTES", chunk_size)
    chunks: list[bytes] = []
    headers: dict[bytes, bytes] = {}
    original_stream = pdf_delivery._PdfStream.stream_response

    async def observe(stream: pdf_delivery._PdfStream, send: Send) -> None:
        async def capture(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers.update(message["headers"])
            if message["type"] == "http.response.body" and message.get("body"):
                chunks.append(message["body"])
                await send(message)
                if len(chunks) == 1:
                    async with AsyncSessionLocal.begin() as session:
                        if change == "membership":
                            current_member = await session.get_one(ProjectMember, member_id)
                            current_member.deleted_at = utc_now()
                        else:
                            current_project = await session.get_one(Project, project.id)
                            current_project.name = "Updated synthetic project"
                return
            await send(message)

        await original_stream(stream, capture)

    # Observe the stream itself so middleware buffering cannot run ahead of the change.
    monkeypatch.setattr(pdf_delivery._PdfStream, "stream_response", observe)
    async with create_test_client() as client:
        token = await finance_login(client, mep, password)
        with pytest.raises(RuntimeError, match="Document transfer interrupted"):
            await client.get(
                f"/api/v1/projects/{project.id}/boq.pdf",
                headers={"Authorization": f"Bearer {token}"},
            )

    assert len(chunks) == 1
    assert len(chunks[0]) == chunk_size and chunks[0].startswith(b"%PDF-")
    assert int(headers[b"content-length"]) > chunk_size
    assert headers[b"cache-control"] == b"private, no-store"
    async with AsyncSessionLocal() as session:
        assert (
            await session.scalar(
                select(func.count(ActivityLog.id)).where(
                    ActivityLog.entity_id == project.id,
                    ActivityLog.action == "pdf_documents.delivered",
                )
            )
            == 1
        )


async def test_daily_report_original_is_canonical_when_file_is_unavailable(tmp_path, monkeypatch):
    async with create_test_client() as client:
        team = await setup_project_team(client)
        author = {"Authorization": f"Bearer {team['engineer_token']}"}
        approver = {"Authorization": f"Bearer {team['manager_token']}"}
        report = await client.post(
            "/api/v1/reports",
            headers=author,
            json=report_payload_without_materials(team["project_id"], team["supervisor_update_id"]),
        )
        assert report.status_code == 201, report.text
        report_id = report.json()["id"]
        path = f"/api/v1/reports/{report_id}"
        unapproved = await client.get(f"{path}/evidence.pdf", headers=author)
        assert unapproved.status_code == 409
        assert (await client.post(f"{path}/submit", headers=author)).status_code == 200
        approval = await client.post(
            f"{path}/approve",
            headers=approver,
            json={"comments": "OK", "target_covered": True},
        )
        assert approval.status_code == 200, approval.text
        first, concurrent = await asyncio.gather(
            client.get(f"{path}/pdf", headers=approver),
            client.get(f"{path}/pdf", headers=author),
        )
        assert first.status_code == 200 and concurrent.status_code == 200
        assert first.content == concurrent.content
        digest = sha256(first.content).hexdigest()
        assert first.headers["X-Document-SHA256"] == digest
        assert concurrent.headers["X-Document-SHA256"] == digest
        (tmp_path / "official-report.pdf").write_bytes(first.content)
        evidence = await client.get(f"{path}/evidence.pdf", headers=approver)
        assert evidence.status_code == 200, evidence.text
        assert "AUTHORIZED SITE EVIDENCE" in pdf_text(evidence.content)
        (tmp_path / "report-evidence.pdf").write_bytes(evidence.content)
        forbidden = await client.get(
            f"{path}/evidence.pdf",
            headers={"Authorization": f"Bearer {team['non_submitter_token']}"},
        )
        assert forbidden.status_code in (403, 404)
        async with AsyncSessionLocal() as session:
            exports = (
                await session.scalars(
                    select(ReportExport).where(
                        ReportExport.report_id == UUID(report_id),
                        ReportExport.status == "ready",
                    )
                )
            ).all()
            assert len(exports) == 1
            reference = exports[0].object_key
            assert exports[0].sha256 == digest
        assert sha256(evidence.content).hexdigest() != digest
        incorrect_file = Mock()
        incorrect_file.read.return_value = evidence.content
        storage = Mock()
        storage.get_object.return_value = incorrect_file
        with monkeypatch.context() as patched:
            patched.setattr(ReportExportService, "_client", lambda _: storage)
            incorrect = await client.get(f"{path}/pdf", headers=approver)
        assert incorrect.status_code == 503
        assert incorrect.json()["error_code"] == "FILE_OBJECT_INVALID"
        assert "X-Document-SHA256" not in incorrect.headers
        incorrect_file.close.assert_called_once()
        incorrect_file.release_conn.assert_called_once()
        settings = get_settings()
        await asyncio.to_thread(
            minio_client(settings).remove_object, settings.minio_bucket, reference
        )
        missing = await client.get(f"{path}/pdf", headers=approver)
        assert missing.status_code == 404 and missing.json()["error_code"] == "FILE_OBJECT_MISSING"
        async with AsyncSessionLocal() as session:
            retained = (
                await session.scalars(
                    select(ReportExport).where(
                        ReportExport.report_id == UUID(report_id),
                    )
                )
            ).all()
            assert len(retained) == 1
            assert retained[0].object_key == reference and retained[0].sha256 == digest
            assert await session.scalar(
                select(func.count(ActivityLog.id)).where(
                    ActivityLog.entity_id == UUID(report_id),
                    ActivityLog.action == "report_exports.downloaded",
                )
            ) == 2
