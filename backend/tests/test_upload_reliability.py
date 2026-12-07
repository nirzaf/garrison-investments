"""Deterministic reliability, cancellation, replay, and checkout tests for upload/download paths."""

from __future__ import annotations

import asyncio
import threading
import time
from decimal import Decimal
from functools import partial
from io import BytesIO
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
import structlog
from minio.error import S3Error
from sqlalchemy import event, func, select

from app.config import get_settings
from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.auth import AuthSession
from app.models.document import Document, DocumentVersion
from app.models.finance import Invoice
from app.models.notification import Notification
from app.models.photo import Photo
from app.models.user import User
from app.services import storage_service
from app.services.photo_service import PhotoService
from app.services.storage_service import (
    STORAGE_CONCURRENCY_LIMIT,
    minio_client,
    run_storage_operation,
)
from app.services.supplier_service import SupplierService
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from tests.concurrency_helpers import status_counts
from tests.test_blocking_io_offload import jpeg_bytes, pdf_bytes, upload_file
from tests.test_daily_reports import create_test_client, report_payload, setup_project_team
from tests.test_finance import add_invoice, create_project_and_supplier, create_user
from tests.test_suppliers import login_for_token

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


def _s3_client():
    settings = get_settings()
    client = minio_client(settings)
    if not client.bucket_exists(settings.minio_bucket):
        client.make_bucket(settings.minio_bucket)
    return settings, client


def _object_exists(key: str) -> bool:
    settings, client = _s3_client()
    try:
        client.stat_object(settings.minio_bucket, key)
        return True
    except S3Error as error:
        if error.code in {"NoSuchKey", "NoSuchObject"}:
            return False
        raise


async def test_storage_semaphore_caps_concurrency_and_holds_canceled_permit() -> None:
    active = 0
    peak = 0
    guard = threading.Lock()
    entered_four = threading.Event()
    release_all = threading.Event()

    def slow_work(tag: int) -> int:
        nonlocal active, peak
        with guard:
            active += 1
            peak = max(peak, active)
            if active == STORAGE_CONCURRENCY_LIMIT:
                entered_four.set()
        release_all.wait(timeout=5)
        with guard:
            active -= 1
        return tag

    tasks = [asyncio.create_task(run_storage_operation(partial(slow_work, i))) for i in range(6)]
    while not entered_four.is_set():
        await asyncio.sleep(0.01)

    await asyncio.sleep(0.05)
    assert peak == STORAGE_CONCURRENCY_LIMIT

    # Cancel a running permit holder and verify a 5th waiter does not enter until thread finishes.
    tasks[0].cancel()
    await asyncio.sleep(0.05)
    with guard:
        assert active == STORAGE_CONCURRENCY_LIMIT

    release_all.set()
    with pytest.raises(asyncio.CancelledError):
        await tasks[0]
    results = await asyncio.gather(*tasks[1:])
    assert results == [1, 2, 3, 4, 5]


async def test_photo_cancellation_and_batch_isolation_on_disposable_s3(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with create_test_client() as client:
        team = await setup_project_team(client)
        engineer_headers = {"Authorization": f"Bearer {team['engineer_token']}"}
        report = (
            await client.post(
                "/api/v1/reports",
                json=report_payload(team["project_id"], team["supervisor_update_id"]),
                headers=engineer_headers,
            )
        ).json()
        report_id = UUID(report["id"])

        # Upload file 1 cleanly to confirm file 2 failure leaves file 1 intact.
        first = await client.post(
            "/api/v1/photos/upload",
            data={
                "entity_type": "daily_report",
                "entity_id": str(report_id),
                "kind": "photo",
                "classification": "operational",
            },
            files={"files": ("file1.jpg", jpeg_bytes(), "image/jpeg")},
            headers=engineer_headers,
        )
        assert first.status_code == 201
        first_photo = first.json()[0]

        async with AsyncSessionLocal() as session:
            async_photo = (
                await session.scalars(select(Photo).where(Photo.id == UUID(first_photo["id"])))
            ).one()
            first_keys = [
                key
                for key in (
                    async_photo.storage_path,
                    async_photo.compressed_path,
                    async_photo.thumbnail_path,
                )
                if key is not None
            ]
        for key in first_keys:
            assert _object_exists(key)

        # Cancel an in-flight upload on variant PUT #2; wait for thread before cleanup.
        events: list[str] = []
        second_started = threading.Event()
        second_release = threading.Event()
        uploaded_keys: list[str] = []
        real_upload = PhotoService._upload_object

        def gated_upload(
            self: PhotoService, object_key: str, data: bytes, content_type: str
        ) -> None:
            uploaded_keys.append(object_key)
            if len(uploaded_keys) == 2:
                second_started.set()
                second_release.wait(timeout=5)
                time.sleep(0.03)
                events.append("put_finished")
            real_upload(self, object_key, data, content_type)

        async def tracked_discard(client_arg, bucket: str, keys: list[str]) -> list[str]:
            events.append("cleanup_started")
            return await real_discard(client_arg, bucket, keys)

        real_discard = storage_service.discard_new_uploads
        monkeypatch.setattr(PhotoService, "_upload_object", gated_upload)
        monkeypatch.setattr("app.services.photo_service.discard_new_uploads", tracked_discard)

        async with AsyncSessionLocal() as session:
            engineer = (
                await session.scalars(
                    select(Photo.uploaded_by).where(Photo.id == UUID(first_photo["id"]))
                )
            ).one()
            actor = await session.get_one(User, engineer)
            task = asyncio.create_task(
                PhotoService(session).upload(
                    file=upload_file("canceled.jpg", jpeg_bytes(), "image/jpeg"),
                    entity_type="daily_report",
                    entity_id=report_id,
                    kind="photo",
                    caption=None,
                    actor=actor,
                    classification="operational",
                )
            )
            while not second_started.is_set():
                await asyncio.sleep(0.01)
            task.cancel()
            await asyncio.sleep(0.02)
            assert "cleanup_started" not in events
            second_release.set()
            with pytest.raises(asyncio.CancelledError):
                await task

        assert events.index("put_finished") < events.index("cleanup_started")
        for key in uploaded_keys:
            assert not _object_exists(key)
        for key in first_keys:
            assert _object_exists(key)

        # Ambiguous commit outcome retains uploaded keys and emits sanitized reconciliation warning.
        uploaded_keys.clear()
        monkeypatch.undo()
        warnings: list[tuple[str, dict[str, object]]] = []
        def record_photo_upload(
            self: PhotoService, object_key: str, data: bytes, content_type: str
        ) -> None:
            uploaded_keys.append(object_key)
            real_upload(self, object_key, data, content_type)

        monkeypatch.setattr(PhotoService, "_upload_object", record_photo_upload)
        orig_warning = structlog.get_logger("app.services.photo_service").warning

        def capture_warn(msg: str, **kw: object) -> None:
            warnings.append((msg, kw))

        monkeypatch.setattr("app.services.photo_service.logger.warning", capture_warn)
        async with AsyncSessionLocal() as session:
            actor = await session.get_one(User, engineer)

            async def lost_commit() -> None:
                raise TimeoutError("lost commit acknowledgement")

            monkeypatch.setattr(session, "commit", lost_commit)
            with pytest.raises(AppException) as exc:
                await PhotoService(session).upload(
                    file=upload_file("ambiguous.jpg", jpeg_bytes(), "image/jpeg"),
                    entity_type="daily_report",
                    entity_id=report_id,
                    kind="photo",
                    caption=None,
                    actor=actor,
                    classification="operational",
                )
            assert exc.value.error_code == "PHOTO_SAVE_FAILED"
        for key in uploaded_keys:
            assert _object_exists(key)
        assert any(
            msg == "photo_cleanup_unverified" and kw.get("reason") == "commit_outcome"
            for msg, kw in warnings
        )
        del orig_warning


async def test_document_replay_conc_conflict_and_legacy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, password = await create_user("managing_director")
    project, _ = await create_project_and_supplier(admin)
    key = f"doc-create-{uuid4().hex}"
    content = pdf_bytes()

    async with create_test_client() as client:
        token = await login_for_token(client, admin, password)
        headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": key}
        form = {
            "title": "Method Statement Replay",
            "document_type": "method_statement",
            "project_id": str(project.id),
            "classification": "operational",
        }

        r1, r2 = await asyncio.gather(
            client.post(
                "/api/v1/documents",
                data=form,
                files={"file": ("ms.pdf", content, "application/pdf")},
                headers=headers,
            ),
            client.post(
                "/api/v1/documents",
                data=form,
                files={"file": ("ms.pdf", content, "application/pdf")},
                headers=headers,
            ),
        )
        assert r1.status_code == 201
        assert r2.status_code == 201
        assert r1.json()["id"] == r2.json()["id"]
        doc_id = UUID(r1.json()["id"])

        conflict = await client.post(
            "/api/v1/documents",
            data={**form, "title": "Altered Title"},
            files={"file": ("ms.pdf", content, "application/pdf")},
            headers=headers,
        )
        assert conflict.status_code == 409
        assert conflict.json()["error_code"] == "DOCUMENT_CREATE_KEY_CONFLICT"

        other_key = await client.post(
            "/api/v1/documents",
            data=form,
            files={"file": ("ms.pdf", content, "application/pdf")},
            headers={"Authorization": f"Bearer {token}", "Idempotency-Key": f"doc-2-{uuid4().hex}"},
        )
        assert other_key.status_code == 201
        assert other_key.json()["id"] != str(doc_id)

        unkeyed = await client.post(
            "/api/v1/documents",
            data=form,
            files={"file": ("ms.pdf", content, "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert unkeyed.status_code == 201
        assert unkeyed.json()["id"] not in {str(doc_id), other_key.json()["id"]}

    async with AsyncSessionLocal() as session:
        version_count = await session.scalar(
            select(func.count(DocumentVersion.id)).where(DocumentVersion.document_id == doc_id)
        )
        audit_count = await session.scalar(
            select(func.count(ActivityLog.id)).where(
                ActivityLog.entity_id == doc_id,
                ActivityLog.action == "documents.uploaded",
            )
        )
        notif_count = await session.scalar(
            select(func.count(Notification.id)).where(
                Notification.reference_type == "document",
                Notification.reference_id == doc_id,
            )
        )
        assert (version_count, audit_count, notif_count) == (1, 1, 1)


async def test_supplier_tds_concurrency_replay_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, password = await create_user("managing_director")
    _project, supplier = await create_project_and_supplier(admin)
    pdf_v1 = b"%PDF-1.4\n1 0 obj<<>>endobj\n%v1\n%%EOF\n"
    pdf_v2 = b"%PDF-1.4\n1 0 obj<<>>endobj\n%v2\n%%EOF\n"

    async with create_test_client() as client:
        token = await login_for_token(client, admin, password)
        auth = {"Authorization": f"Bearer {token}"}

        # Legacy unkeyed upload succeeds and creates first historical object.
        legacy = await client.post(
            f"/api/v1/suppliers/{supplier.id}/tds-document",
            files={"file": ("legacy.pdf", pdf_v1, "application/pdf")},
            headers=auth,
        )
        assert legacy.status_code == 200
        old_key = legacy.json()["tds_document_key"]
        rev = legacy.json()["revision"]
        assert _object_exists(old_key)

        # Keyed without expected_revision returns 422 SUPPLIER_UPLOAD_REVISION_REQUIRED.
        missing_rev = await client.post(
            f"/api/v1/suppliers/{supplier.id}/tds-document",
            files={"file": ("tds.pdf", pdf_v1, "application/pdf")},
            headers={**auth, "Idempotency-Key": f"sup-norev-{uuid4().hex}"},
        )
        assert missing_rev.status_code == 422
        assert missing_rev.json()["error_code"] == "SUPPLIER_UPLOAD_REVISION_REQUIRED"

        # Two concurrent callers with same expected_revision and different keys: one 200, one 409.
        k_a = f"sup-race-a-{uuid4().hex}"
        k_b = f"sup-race-b-{uuid4().hex}"
        ra, rb = await asyncio.gather(
            client.post(
                f"/api/v1/suppliers/{supplier.id}/tds-document",
                data={"expected_revision": str(rev)},
                files={"file": ("tds-v1.pdf", pdf_v1, "application/pdf")},
                headers={**auth, "Idempotency-Key": k_a},
            ),
            client.post(
                f"/api/v1/suppliers/{supplier.id}/tds-document",
                data={"expected_revision": str(rev)},
                files={"file": ("tds-v2.pdf", pdf_v2, "application/pdf")},
                headers={**auth, "Idempotency-Key": k_b},
            ),
        )
        assert status_counts([ra, rb]) == {200: 1, 409: 1}
        winner_resp = ra if ra.status_code == 200 else rb
        loser_resp = rb if ra.status_code == 200 else ra
        assert loser_resp.json()["error_code"] == "SUPPLIER_REVISION_CONFLICT"
        winner_key = k_a if ra.status_code == 200 else k_b
        winner_bytes = pdf_v1 if ra.status_code == 200 else pdf_v2
        winner_name = "tds-v1.pdf" if ra.status_code == 200 else "tds-v2.pdf"
        assert winner_resp.json()["revision"] == rev + 1
        # Historical TDS key was preserved.
        assert _object_exists(old_key)
        assert _object_exists(winner_resp.json()["tds_document_key"])

        # Replaying winner AFTER revision bumped still returns 200 with no new write.
        replay = await client.post(
            f"/api/v1/suppliers/{supplier.id}/tds-document",
            data={"expected_revision": str(rev)},
            files={"file": (winner_name, winner_bytes, "application/pdf")},
            headers={**auth, "Idempotency-Key": winner_key},
        )
        assert replay.status_code == 200
        assert replay.json()["revision"] == rev + 1
        assert replay.json()["tds_document_key"] == winner_resp.json()["tds_document_key"]

        # Same key with changed intent returns 409 SUPPLIER_UPLOAD_KEY_CONFLICT.
        conflict = await client.post(
            f"/api/v1/suppliers/{supplier.id}/tds-document",
            data={"expected_revision": str(rev)},
            files={"file": (winner_name, b"%PDF-1.4\nchanged\n%%EOF\n", "application/pdf")},
            headers={**auth, "Idempotency-Key": winner_key},
        )
        assert conflict.status_code == 409
        assert conflict.json()["error_code"] == "SUPPLIER_UPLOAD_KEY_CONFLICT"

        # Pre-commit failure after PUT removes unreferenced new object and retains old key.
        uploaded_failed_key: list[str] = []
        real_upload = SupplierService._upload_object

        async with AsyncSessionLocal() as session:
            actor = await session.get_one(User, admin.id)

            def record_sup_upload(
                self: SupplierService, key_arg: str, data_arg: bytes, ct_arg: str
            ) -> None:
                uploaded_failed_key.append(key_arg)
                real_upload(self, key_arg, data_arg, ct_arg)

            monkeypatch.setattr(SupplierService, "_upload_object", record_sup_upload)
            async def boom_audit(*args, **kwargs):
                raise RuntimeError("audit down")

            service = SupplierService(session)
            monkeypatch.setattr(service.audit, "record", boom_audit)
            with pytest.raises(AppException) as err:
                await service.upload_tds_document(
                    supplier.id,
                    upload_file("fail.pdf", pdf_v1, "application/pdf"),
                    actor,
                    expected_revision=rev + 1,
                    idempotency_key=f"sup-fail-{uuid4().hex}",
                )
            assert err.value.error_code == "SUPPLIER_TDS_SAVE_FAILED"
        assert len(uploaded_failed_key) == 1
        assert not _object_exists(uploaded_failed_key[0])
        assert _object_exists(winner_resp.json()["tds_document_key"])


async def test_download_preflight_checks_object_existence_metadata_and_audit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, password = await create_user("managing_director")
    outsider, outsider_pw = await create_user("group_project_manager")
    project, supplier = await create_project_and_supplier(admin)
    invoice = await add_invoice(project, Decimal("250.00"), supplier_id=supplier.id)
    settings, client_s3 = _s3_client()

    async with create_test_client() as client:
        admin_token = await login_for_token(client, admin, password)
        outsider_token = await login_for_token(client, outsider, outsider_pw)

        # Create real document, then remove its backing object to verify FILE_OBJECT_MISSING.
        created = await client.post(
            "/api/v1/documents",
            data={
                "title": "Download Check",
                "document_type": "method_statement",
                "project_id": str(project.id),
                "classification": "operational",
            },
            files={"file": ("check.pdf", pdf_bytes(), "application/pdf")},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        doc_id = UUID(created.json()["id"])
        version_id = created.json()["versions"][0]["id"]
        storage_path = created.json()["versions"][0]["storage_path"]

        # Unauthorized caller must be denied WITHOUT calling stat_object.
        stat_calls = 0
        real_stat = storage_service.stat_verified_object

        async def spy_stat(*args, **kwargs):
            nonlocal stat_calls
            stat_calls += 1
            return await real_stat(*args, **kwargs)

        monkeypatch.setattr("app.services.storage_service.stat_verified_object", spy_stat)
        denied = await client.get(
            f"/api/v1/documents/{doc_id}/download/content",
            params={"version_id": version_id},
            headers={"Authorization": f"Bearer {outsider_token}"},
        )
        assert denied.status_code in {403, 404}
        assert stat_calls == 0

        # Storage failure leaves zero committed audit rows.
        async def unavailable(*_args, **_kwargs):
            raise AppException("down", status_code=503, error_code="FILE_STORAGE_UNAVAILABLE")

        monkeypatch.setattr("app.services.storage_service.stat_verified_object", unavailable)
        storage_failure = await client.get(
            f"/api/v1/documents/{doc_id}/download/content",
            params={"version_id": version_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert storage_failure.status_code == 503
        assert storage_failure.json()["error_code"] == "FILE_STORAGE_UNAVAILABLE"
        async with AsyncSessionLocal() as session:
            assert (
                await session.scalar(
                    select(func.count(ActivityLog.id)).where(
                        ActivityLog.entity_id == doc_id,
                        ActivityLog.action == "documents.downloaded",
                    )
                )
            ) == 0

        monkeypatch.undo()
        ok = await client.get(
            f"/api/v1/documents/{doc_id}/download/content",
            params={"version_id": version_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert ok.status_code == 200
        async with AsyncSessionLocal() as session:
            audit_row = await session.scalar(
                select(ActivityLog)
                .where(
                    ActivityLog.entity_id == doc_id,
                    ActivityLog.action == "documents.downloaded",
                )
                .order_by(ActivityLog.created_at.desc())
                .limit(1)
            )
            assert audit_row is not None
            assert (audit_row.new_values or {}).get("delivery_phase") == "content"

        # Mismatched size in storage returns 503 FILE_OBJECT_INVALID.
        client_s3.put_object(
            settings.minio_bucket,
            storage_path,
            BytesIO(b"%PDF-1.4\nX"),
            length=10,
            content_type="application/pdf",
        )
        invalid = await client.get(
            f"/api/v1/documents/{doc_id}/download/content",
            params={"version_id": version_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert invalid.status_code == 503
        assert invalid.json()["error_code"] == "FILE_OBJECT_INVALID"

        # Missing object returns 404 FILE_OBJECT_MISSING.
        client_s3.remove_object(settings.minio_bucket, storage_path)
        missing = await client.get(
            f"/api/v1/documents/{doc_id}/download/content",
            params={"version_id": version_id},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert missing.status_code == 404
        assert missing.json()["error_code"] == "FILE_OBJECT_MISSING"

        # Missing bucket / transport outage returns 503 FILE_STORAGE_UNAVAILABLE.
        async with AsyncSessionLocal() as session:
            inv = await session.get_one(Invoice, invoice.id)
            inv.attachment_key = f"finance/invoices/{invoice.id}/missing.pdf"
            await session.commit()
        inv_missing = await client.get(
            f"/api/v1/finance/invoices/{invoice.id}/attachment/content",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert inv_missing.status_code == 404
        assert inv_missing.json()["error_code"] == "FILE_OBJECT_MISSING"

        class BrokenClient:
            def stat_object(self, bucket: str, key: str) -> SimpleNamespace:
                raise TimeoutError("storage timeout")

        monkeypatch.setattr(
            "app.services.finance_service.minio_upload_client",
            lambda _settings: BrokenClient(),
        )
        inv_outage = await client.get(
            f"/api/v1/finance/invoices/{invoice.id}/attachment/content",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert inv_outage.status_code == 503
        assert inv_outage.json()["error_code"] == "FILE_STORAGE_UNAVAILABLE"


async def test_preflight_release_frees_db_connection_and_revalidates_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin, password = await create_user("managing_director")
    _, supplier = await create_project_and_supplier(admin)

    checked_out = 0

    def on_checkout(*_args: object) -> None:
        nonlocal checked_out
        checked_out += 1

    def on_checkin(*_args: object) -> None:
        nonlocal checked_out
        checked_out = max(0, checked_out - 1)

    event.listen(engine.sync_engine, "checkout", on_checkout)
    event.listen(engine.sync_engine, "checkin", on_checkin)
    observed_during_hash: list[int] = []

    orig_fingerprint = storage_service.__name__  # keep reference intact
    del orig_fingerprint
    from app.services import idempotency as idempotency_mod

    real_fp = idempotency_mod.upload_fingerprint

    def spy_fp(*args, **kwargs):
        observed_during_hash.append(checked_out)
        return real_fp(*args, **kwargs)

    monkeypatch.setattr("app.services.document_service.upload_fingerprint", spy_fp)
    monkeypatch.setattr("app.services.supplier_service.upload_fingerprint", spy_fp)

    try:
        async with create_test_client() as client:
            token = await login_for_token(client, admin, password)
            auth = {"Authorization": f"Bearer {token}", "Idempotency-Key": f"ck-{uuid4().hex}"}

            r_doc = await client.post(
                "/api/v1/documents",
                data={
                    "title": "Checkout Check",
                    "document_type": "method_statement",
                    "classification": "operational",
                },
                files={"file": ("doc.pdf", pdf_bytes(), "application/pdf")},
                headers=auth,
            )
            assert r_doc.status_code == 201

            r_sup = await client.post(
                f"/api/v1/suppliers/{supplier.id}/tds-document",
                data={"expected_revision": str(supplier.revision)},
                files={"file": ("tds.pdf", pdf_bytes(), "application/pdf")},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Idempotency-Key": f"sup-ck-{uuid4().hex}",
                },
            )
            assert r_sup.status_code == 200
            assert observed_during_hash == [0, 0]

            # Revoking the auth session during pre-write read must fail 401 before mutation locks.
            from starlette.datastructures import UploadFile as StarletteUploadFile

            real_read = StarletteUploadFile.read

            async def revoke_during_read(self: StarletteUploadFile, size: int = -1) -> bytes:
                observed_during_hash.append(checked_out)
                async with AsyncSessionLocal() as revoker:
                    sess = await revoker.scalar(
                        select(AuthSession).where(
                            AuthSession.user_id == admin.id, AuthSession.revoked_at.is_(None)
                        )
                    )
                    assert sess is not None
                    sess.revoked_at = utc_now()
                    await revoker.commit()
                return await real_read(self, size)

            monkeypatch.setattr(StarletteUploadFile, "read", revoke_during_read)
            revoked_title = f"Revoked Mid Flight {uuid4().hex}"
            revoked_resp = await client.post(
                "/api/v1/documents",
                data={
                    "title": revoked_title,
                    "document_type": "method_statement",
                    "classification": "operational",
                },
                files={"file": ("revoked.pdf", pdf_bytes(), "application/pdf")},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Idempotency-Key": f"revoked-{uuid4().hex}",
                },
            )
            assert revoked_resp.status_code == 401
            assert revoked_resp.json()["error_code"] == "INVALID_TOKEN"
            async with AsyncSessionLocal() as verifier:
                assert (
                    await verifier.scalar(
                        select(func.count(Document.id)).where(
                            Document.title == revoked_title
                        )
                    )
                ) == 0
    finally:
        event.remove(engine.sync_engine, "checkout", on_checkout)
        event.remove(engine.sync_engine, "checkin", on_checkin)
