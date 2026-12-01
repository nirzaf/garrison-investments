import asyncio
from collections.abc import AsyncIterator
from datetime import timedelta
from hashlib import sha256
from io import BytesIO
from tempfile import SpooledTemporaryFile
from threading import Event
from typing import BinaryIO, cast
from uuid import UUID, uuid4

import httpx
import pytest
from minio.error import S3Error
from sqlalchemy import func, select, update
from starlette.datastructures import Headers, UploadFile

from app.config import get_settings
from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.quotation import Quotation, QuotationAttachment
from app.models.user import User
from app.schemas.quotations import QuotationCreateRequest
from app.services.quotation_service import QuotationPdf, QuotationService, read_quotation_pdf
from app.services.storage_service import minio_client
from app.utils.exceptions import AppException
from app.utils.time import business_today, utc_now
from scripts.backup_set import BackupSetError, capture_object, references
from tests.concurrency_helpers import require_database
from tests.test_blocking_io_offload import pdf_text
from tests.test_daily_reports import create_test_client, create_user, login_for_token
from tests.test_documents import pdf_bytes

pytestmark = pytest.mark.asyncio
PATH = "/api/v1/quotations"


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    await engine.dispose()
    await require_database()
    async with create_test_client() as http:
        yield http
    await engine.dispose()


async def auth(http: httpx.AsyncClient, role: str) -> dict[str, str]:
    email, password = await create_user(role)
    token = await login_for_token(http, email, password)
    return {"Authorization": f"Bearer {token}"}


def payload(number: str | None = None) -> dict[str, str]:
    return {
        "quotation_number": number or f"Q/%_ {uuid4().hex}",
        "client_name": "Private Client",
        "description": "Private scope\nSecond line",
        "quotation_date": business_today().isoformat(),
        "amount": "123.4",
        "status": "pending",
    }


async def create(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    fields: dict[str, str],
    *,
    key: str | None = None,
    pdf: tuple[str, bytes, str] | None = None,
) -> httpx.Response:
    parts: list = [(name, (None, value)) for name, value in fields.items()]
    if pdf is not None:
        parts.append(("file", pdf))
    return await client.post(
        PATH, files=parts, headers={**headers, "Idempotency-Key": key or uuid4().hex}
    )


def pdf(name: str) -> tuple[str, bytes, str]:
    return name, pdf_bytes(name), "application/pdf"


async def test_generated_quote_preview_replay_and_historical_access(client: httpx.AsyncClient):
    owner = await auth(client, "group_project_manager")
    foreign = await auth(client, "mep_project_manager")
    director = await auth(client, "operations_director")
    historical = pdf("historical.pdf")
    created = await create(client, owner, payload(), pdf=historical)
    assert created.status_code == 201
    record = created.json()
    detail = f"{PATH}/{record['id']}"
    composition = {
        "client_reference": "Synthetic reference",
        "terms": "Recorded <terms>",
        "tax_amount": "4",
        "lines": [
            {"description": "Pump handling", "unit": "Each", "quantity": "2.125",
             "unit_rate": "60.00", "discount_amount": "8.10"},
        ],
    }
    preview_body = {"expected_revision": 1, "composition": composition}
    for who, status in ((director, 403), (foreign, 404)):
        assert (await client.post(
            f"{detail}/pdf/preview", headers=who, json=preview_body,
        )).status_code == status
        assert (await client.post(
            f"{detail}/pdf/generate", headers=who,
            json={**preview_body, "preview_digest": "a" * 64},
        )).status_code == status
    mismatch = await client.post(
        f"{detail}/pdf/preview", headers=owner,
        json={**preview_body, "composition": {**composition, "tax_amount": "0"}},
    )
    assert mismatch.status_code == 422
    assert mismatch.json()["error_code"] == "QUOTATION_PDF_TOTAL_MISMATCH"
    preview = await client.post(f"{detail}/pdf/preview", headers=owner, json=preview_body)
    assert preview.status_code == 200, preview.text
    assert preview.headers["Cache-Control"] == "private, no-store"
    assert "PREVIEW" in pdf_text(preview.content)
    assert "123.40" in pdf_text(preview.content)
    assert preview.headers["X-Document-SHA256"] == sha256(preview.content).hexdigest()
    assert (await client.get(detail, headers=owner)).json()["record_revision"] == 1
    body = {**preview_body, "preview_digest": preview.headers["X-Document-Digest"]}
    headers = {**owner, "Idempotency-Key": uuid4().hex}
    other_key = {**owner, "Idempotency-Key": uuid4().hex}
    api = f"{detail}/pdf/generate"
    changed = await client.post(
        api, headers=headers, json={**body, "preview_digest": "0" * 64},
    )
    assert changed.status_code == 409
    assert changed.json()["error_code"] == "QUOTATION_PDF_PREVIEW_CHANGED"
    results = await asyncio.gather(*(
        client.post(api, headers=candidate, json=body)
        for candidate in (headers, headers, other_key)
    ))
    # Whichever key publishes first produces one immutable new attachment.
    assert sorted(response.status_code for response in results) in (
        [200, 200, 409], [200, 409, 409],
    )
    successful = next(response.json() for response in results if response.status_code == 200)
    generated = successful["generated_attachment"]
    assert generated["version"] == 2 and generated["source_kind"] == "generated"
    assert generated["generated_from_revision"] == 1
    assert generated["generation_digest"] == body["preview_digest"]
    assert successful["record"]["record_revision"] == 2
    assert successful["record"]["status"] == "pending"
    winner_headers = headers if results[0].status_code == 200 else other_key
    replay = await client.post(api, headers=winner_headers, json=body)
    assert replay.status_code == 200 and replay.json() == successful
    conflicting = await client.post(
        api, headers=winner_headers,
        json={**body, "composition": {**composition, "terms": "New terms"}},
    )
    assert conflicting.json()["error_code"] == "QUOTATION_REPLAY_CONFLICT"
    listed = await client.get(f"{detail}/attachments", headers=director)
    assert [row["source_kind"] for row in listed.json()["items"]] == ["generated", "uploaded"]
    assert listed.json()["total"] == 2
    assert (await client.get(f"{detail}/attachments", headers=foreign)).status_code == 404
    original_path = f"{detail}/attachments/{record['attachment']['id']}/content"
    original = await client.get(original_path, headers=director)
    assert original.status_code == 200 and original.content == historical[1]
    generated_path = f"{detail}/attachments/{generated['id']}/content"
    final = await client.get(generated_path, headers=owner)
    assert final.status_code == 200 and "Grand total" in pdf_text(final.content)
    assert "PREVIEW" not in pdf_text(final.content)
    part = await client.get(generated_path, headers={**owner, "Range": "bytes=0-4"})
    assert part.status_code == 206 and part.content == b"%PDF-"
    assert (await client.get(generated_path, headers=foreign)).status_code == 404
    summary = await client.get(f"{detail}/record-summary.pdf", headers=director)
    assert summary.status_code == 200 and "NOT AN ISSUED QUOTATION" in pdf_text(summary.content)
    assert (await client.get(f"{detail}/record-summary.pdf", headers=foreign)).status_code == 404
    async with AsyncSessionLocal() as session:
        persisted = await session.get(QuotationAttachment, UUID(generated["id"]))
        assert persisted is not None and persisted.sha256 == sha256(final.content).hexdigest()
        assert persisted.generation_snapshot is not None
        assert "generation_snapshot" not in generated
        connection = await session.connection()
        quote_refs = [
            key for key in await references(connection, utc_now())
            if key.startswith(f"quotations/{record['id']}/")
        ]
        assert len(quote_refs) == 2


@pytest.mark.parametrize("role", ["group_project_manager", "mep_project_manager"])
async def test_owner_create_update_search_and_replay(client: httpx.AsyncClient, role: str) -> None:
    owner = await auth(client, role)
    other = await auth(client, "mep_project_manager")
    director = await auth(client, "operations_director")
    fields = payload()
    key = uuid4().hex
    response = await create(
        client, owner, {**fields, "quotation_number": (f" {fields['quotation_number']} ")}, key=key
    )
    assert response.status_code == 201, response.text
    assert response.headers["Cache-Control"] == "no-store"
    record = response.json()
    assert record["quotation_number"] == fields["quotation_number"]
    assert record["status"] == "pending" and record["amount"] == "123.40"
    assert record["currency"] == get_settings().business_currency
    assert record["attachment"] is None and record["can_edit"]
    detail = f"{PATH}/{record['id']}"
    assert (await client.get(f"{detail}/download", headers=owner)).json()[
        "error_code"
    ] == "QUOTATION_ATTACHMENT_NOT_FOUND"
    for path in (detail, f"{detail}/download"):
        foreign = await client.get(path, headers=other)
        assert foreign.status_code == 404
        assert foreign.json()["error_code"] == "QUOTATION_NOT_FOUND"
    foreign_upload = await client.post(f"{detail}/attachment", headers=other, content=b"invalid")
    assert foreign_upload.status_code == 404
    assert (await client.get(detail, headers=director)).json()["can_edit"] is False
    assert (await create(client, director, fields)).status_code == 403
    assert (await client.patch(detail, headers=director, json={})).status_code == 403
    assert (await client.post(f"{detail}/attachment", headers=director)).status_code == 403
    assert (await client.get(PATH)).status_code == 401
    for role_without_access in ("site_supervisor", "quantity_surveyor", "hr_manager"):
        denied = await client.get(PATH, headers=await auth(client, role_without_access))
        assert denied.status_code == 403

    duplicate = await create(
        client,
        other,
        {**fields, "quotation_number": (f" {fields['quotation_number'].lower()} ")},
        key=key,
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error_code"] == "QUOTATION_NUMBER_EXISTS"
    assert fields["quotation_number"].lower() not in duplicate.text.lower()

    no_change = await client.patch(detail, headers=owner, json={**fields, "expected_revision": 1})
    assert no_change.status_code == 200
    assert no_change.json()["record_revision"] == 1
    assert (
        await client.patch(
            detail,
            headers=other,
            json={
                **fields,
                "expected_revision": 1,
            },
        )
    ).status_code == 404
    for revision, status in enumerate(["accepted", "rejected", "pending"], start=1):
        changed = await client.patch(
            detail,
            headers=owner,
            json={
                **fields,
                "status": status,
                "expected_revision": revision,
            },
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["status"] == status
        assert changed.json()["record_revision"] == revision + 1
        stale = await client.patch(
            detail,
            headers=owner,
            json={
                **fields,
                "expected_revision": revision,
            },
        )
        assert stale.status_code == 409
        assert stale.json()["error_code"] == "QUOTATION_REVISION_CONFLICT"
    replay = await create(client, owner, fields, key=key)
    assert replay.status_code == 201 and replay.json()["record_revision"] == 4
    altered = await create(client, owner, {**fields, "amount": "0"}, key=key)
    assert altered.json()["error_code"] == "QUOTATION_REPLAY_CONFLICT"

    params: dict[str, str | int] = {
        "search": fields["quotation_number"].lower(),
        "status": "pending",
        "limit": 1,
    }
    for headers, expected in ((owner, 1), (director, 1), (other, 0)):
        result = await client.get(PATH, params=params, headers=headers)
        assert result.status_code == 200, result.text
        assert result.json()["total"] == expected
        assert len(result.json()["items"]) == expected
    today = business_today().isoformat()
    date_query = {"date_from": today, "date_to": today, "status": "accepted"}
    visible = await client.get(PATH, params=date_query, headers=owner)
    assert visible.json() == {
        "items": [],
        "total": 0,
        "status_counts": {"pending": 1, "accepted": 0, "rejected": 0, "total": 1},
    }
    for bad_range in (
        {"date_from": ""},
        {"date_from": "2026-02-30"},
        {"date_from": "2026-01-01T00:00:00"},
        {"date_from": "1900-01-02", "date_to": "1900-01-01"},
    ):
        bad = await client.get(PATH, params=bad_range, headers=owner)
        assert bad.status_code == 422 and bad.json()["error_code"] == "VALIDATION_ERROR"
    wildcard = await client.get(PATH, params={"search": "%_"}, headers=owner)
    assert wildcard.json()["total"] == 1
    escaped = await client.get(PATH, params={"search": "%_z"}, headers=owner)
    assert escaped.json()["total"] == 0
    offset = await client.get(PATH, params={**params, "offset": 1}, headers=owner)
    assert offset.json() == {
        "items": [],
        "total": 1,
        "status_counts": {"total": 1, "pending": 1, "accepted": 0, "rejected": 0},
    }

    async with AsyncSessionLocal() as session:
        await session.execute(
            update(User).where(User.id == UUID(record["created_by_id"])).values(is_active=False)
        )
        await session.commit()
    assert (await client.get(PATH, headers=owner)).status_code in {401, 403}


async def test_pdf_versions_protected_download_and_backup(
    client: httpx.AsyncClient,
    tmp_path,
) -> None:
    owner = await auth(client, "mep_project_manager")
    director = await auth(client, "managing_director")
    key = uuid4().hex
    fields = payload()
    response = await create(client, owner, fields, key=key, pdf=pdf("first.pdf"))
    assert response.status_code == 201, response.text
    record = response.json()
    assert record["attachment"]["version"] == 1 and record["record_revision"] == 1
    assert set(record["attachment"]) == {
        "id",
        "version",
        "original_name",
        "size_bytes",
        "mime_type",
        "uploaded_at",
        "source_kind",
        "generated_from_revision",
        "generation_digest",
        "template_version",
        "generated_at",
    }
    assert record["attachment"]["source_kind"] == "uploaded"
    assert all(
        record["attachment"][field] is None for field in (
            "generated_from_revision", "generation_digest", "template_version", "generated_at",
        )
    )
    attachment_url = f"{PATH}/{record['id']}/attachment"
    download_url = f"{PATH}/{record['id']}/download"
    attachment_key = uuid4().hex

    async def attach(revision: int, name: str, *, key: str = attachment_key) -> httpx.Response:
        return await client.post(
            attachment_url,
            data={"expected_revision": revision},
            files={"file": pdf(name)},
            headers={**owner, "Idempotency-Key": key},
        )

    replaced = await attach(1, "current.pdf")
    assert replaced.status_code == 201, replaced.text
    assert replaced.json()["record_revision"] == 2
    assert replaced.json()["attachment"]["version"] == 2
    assert (await attach(1, "current.pdf")).json() == replaced.json()
    assert (await attach(1, "different.pdf")).json()["error_code"] == "QUOTATION_REPLAY_CONFLICT"
    stale = await attach(1, "stale.pdf", key=uuid4().hex)
    assert stale.json()["error_code"] == "QUOTATION_REVISION_CONFLICT"
    assert (await create(client, owner, fields, pdf=pdf("first.pdf"), key=key)).json() == (
        replaced.json()
    )
    same_bytes = await client.post(
        attachment_url,
        data={"expected_revision": 2},
        files={"file": ("renamed.pdf", pdf_bytes("current.pdf"), "application/pdf")},
        headers={**owner, "Idempotency-Key": uuid4().hex},
    )
    assert same_bytes.status_code == 409
    assert same_bytes.json()["error_code"] == "QUOTATION_PDF_UNCHANGED"
    preview = await client.get(f"{PATH}/{record['id']}/preview", headers=director)
    assert preview.status_code == 200 and preview.headers["Cache-Control"] == "no-store"
    assert preview.json() == {
        "url": f"{PATH}/{record['id']}/preview/content",
        "expires_in_seconds": 0,
        "requires_auth": True,
    }
    locator = await client.get(download_url, headers=director)
    assert locator.status_code == 200 and locator.headers["Cache-Control"] == "no-store"
    assert locator.json() == {
        "url": f"{download_url}/content", "expires_in_seconds": 0, "requires_auth": True,
    }
    assert (await client.get(locator.json()["url"])).status_code == 401
    downloaded = await client.get(locator.json()["url"], headers=director)
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.content == pdf_bytes("current.pdf")
    assert downloaded.headers["Content-Disposition"].startswith("attachment;")
    opened = await client.get(preview.json()["url"], headers=director)
    assert opened.status_code == 200
    assert opened.headers["Content-Disposition"].startswith("inline;")
    assert opened.content == downloaded.content
    async with AsyncSessionLocal() as session:
        quotation_id = UUID(record["id"])
        versions = (
            await session.scalars(
                select(QuotationAttachment)
                .where(QuotationAttachment.quotation_id == quotation_id)
                .order_by(QuotationAttachment.version)
            )
        ).all()
        assert len(versions) == 2
        assert all(version.storage_path not in locator.json()["url"] for version in versions)
        settings = get_settings()
        storage_client = minio_client(settings)
        object_key = versions[1].storage_path
        await asyncio.to_thread(storage_client.remove_object, settings.minio_bucket, object_key)
        current_bytes = pdf_bytes("current.pdf")
        try:
            missing = await client.get(locator.json()["url"], headers=director)
            assert missing.status_code == 404
            assert missing.json()["error_code"] == "QUOTATION_ATTACHMENT_OBJECT_MISSING"
            assert "url" not in missing.json()
            incorrect_bytes = b"%PDF-"
            await asyncio.to_thread(
                storage_client.put_object,
                settings.minio_bucket,
                object_key,
                BytesIO(incorrect_bytes),
                len(incorrect_bytes),
                content_type="application/pdf",
            )
            invalid = await client.get(locator.json()["url"], headers=director)
            assert invalid.status_code == 503
            assert invalid.json()["error_code"] == "QUOTATION_ATTACHMENT_OBJECT_INVALID"
            assert "url" not in invalid.json()
        finally:
            await asyncio.to_thread(
                storage_client.put_object,
                settings.minio_bucket,
                object_key,
                BytesIO(current_bytes),
                len(current_bytes),
                content_type="application/pdf",
            )

        connection = await session.connection()
        inventory = await references(connection, versions[-1].uploaded_at)
        assert {version.storage_path for version in versions} <= inventory
        events = (
            await session.scalars(
                select(ActivityLog)
                .where(
                    ActivityLog.entity_type == "quotations",
                    ActivityLog.entity_id == quotation_id,
                )
                .order_by(ActivityLog.created_at)
            )
        ).all()
        assert [event.action for event in events] == [
            "quotations.created",
            "quotations.attachment_uploaded",
            "quotations.attachment_uploaded",
            "quotations.download_url_issued",
            "quotations.preview_url_issued",
        ]
        for event in events:
            stored = repr(event.context_payload)
            for secret in (
                fields["client_name"],
                fields["quotation_number"],
                fields["amount"],
                "first.pdf",
                "current.pdf",
                object_key,
            ):
                assert secret not in stored

    settings = get_settings()
    with pytest.raises(BackupSetError, match="referenced object is missing"):
        await asyncio.to_thread(
            capture_object,
            minio_client(settings),
            settings.minio_bucket,
            f"quotations/missing/{uuid4().hex}.pdf",
            tmp_path,
            tmp_path,
            "test-password",
        )


async def test_concurrent_number_and_revision_conflicts(client: httpx.AsyncClient) -> None:
    owner = await auth(client, "group_project_manager")
    fields = payload()
    key = uuid4().hex
    first, replay = await asyncio.gather(
        create(client, owner, fields, key=key),
        create(client, owner, fields, key=key),
    )
    assert first.status_code == replay.status_code == 201
    assert first.json()["id"] == replay.json()["id"]
    peer = await auth(client, "mep_project_manager")
    number = payload()
    results = await asyncio.gather(
        create(client, owner, number),
        create(client, peer, {**number, "quotation_number": number["quotation_number"].lower()}),
    )
    assert sorted(item.status_code for item in results) == [201, 409]
    detail = f"{PATH}/{first.json()['id']}"
    edits = await asyncio.gather(
        *(
            client.patch(
                detail, headers=owner, json={**fields, "expected_revision": 1, "status": status}
            )
            for status in ("accepted", "rejected")
        )
    )
    assert sorted(item.status_code for item in edits) == [200, 409]
    uploaded = await asyncio.gather(
        *(
            client.post(
                f"{detail}/attachment",
                headers={**owner, "Idempotency-Key": uuid4().hex},
                data={"expected_revision": 2},
                files={"file": pdf(name)},
            )
            for name in ("one.pdf", "two.pdf")
        )
    )
    assert sorted(item.status_code for item in uploaded) == [201, 409]
    assert (
        next(item for item in uploaded if item.status_code == 201).json()["attachment"]["version"]
        == 1
    )


async def test_api_validation_keeps_requested_attachment_atomic(client: httpx.AsyncClient) -> None:
    owner = await auth(client, "group_project_manager")
    fields = payload()
    result = await client.post(
        PATH, headers=owner, files={name: (None, value) for name, value in fields.items()}
    )
    assert result.status_code == 422
    assert result.json()["error_code"] == "QUOTATION_IDEMPOTENCY_KEY_REQUIRED"
    for invalid in (
        {"quotation_number": " "},
        {"client_name": "A\tClient"},
        {"description": "x" * 4001},
        {"quotation_date": "2026-02-30"},
        {"quotation_date": business_today().isoformat() + "T00:00"},
        {"quotation_date": (business_today() + timedelta(days=1)).isoformat()},
        {"amount": "0.001"},
        {"amount": "-1"},
        {"amount": "1e2"},
        {"amount": "1,234"},
        {"amount": "NaN"},
        {"amount": "Infinity"},
        {"amount": "1000000000000"},
        {"status": "approved"},
        {"currency": "USD"},
        {"created_by_id": str(uuid4())},
    ):
        failed = await create(client, owner, {**fields, **invalid})
        assert failed.status_code == 422, failed.text
        assert failed.json()["error_code"] == "VALIDATION_ERROR"
    repeated = await client.post(
        PATH,
        headers={**owner, "Idempotency-Key": uuid4().hex},
        files=[
            ("quotation_number", (None, fields["quotation_number"])),
            *[(name, (None, value)) for name, value in fields.items()],
        ],
    )
    assert repeated.status_code == 422
    for invalid_pdf in (
        ("empty.pdf", b"", "application/pdf"),
        ("image.png", pdf_bytes(), "application/pdf"),
        ("not.pdf", b"\x89PNG", "application/pdf"),
        ("not.pdf", pdf_bytes(), "image/jpeg"),
        ("not.pdf", b"MZ", "application/octet-stream"),
        (".pdf", pdf_bytes(), "application/pdf"),
    ):
        failed = await create(client, owner, fields, pdf=invalid_pdf)
        assert failed.status_code == 422
        assert failed.json()["error_code"] == "QUOTATION_PDF_INVALID"
    success = await create(client, owner, {**fields, "amount": "0"})
    assert success.status_code == 201 and success.json()["amount"] == "0.00"
    for invalid_amount in (0, 1.2, True):
        result = await client.patch(
            f"{PATH}/{success.json()['id']}",
            headers=owner,
            json={**fields, "amount": invalid_amount, "expected_revision": 1},
        )
        assert result.status_code == 422


async def test_pdf_limit_and_cleanup_after_audit_or_commit_failure(
    client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await auth(client, "group_project_manager")
    settings = get_settings()
    bucket = minio_client(settings)
    owner_email, _ = await create_user("group_project_manager")
    monkeypatch.setattr("app.services.quotation_service.MAX_DOCUMENT_SIZE", 32)
    for size in (32, 33):
        upload = UploadFile(
            BytesIO(b"%PDF-" + b"x" * (size - 5)),
            filename="boundary.pdf",
            headers=Headers({"content-type": "application/octet-stream"}),
        )
        if size == 32:
            assert (await read_quotation_pdf(upload)).size_bytes == size
        else:
            with pytest.raises(AppException) as failure:
                await read_quotation_pdf(upload)
            assert failure.value.status_code == 413
    document = await read_quotation_pdf(
        UploadFile(
            BytesIO(b"%PDF-1.4"),
            filename="safe.pdf",
            headers=Headers({"content-type": "application/pdf"}),
        )
    )
    fields = payload()
    request = QuotationCreateRequest.model_validate(fields)
    seen: list[str] = []
    put = QuotationService._put_pdf

    def record_put(self: QuotationService, key: str, data: QuotationPdf) -> None:
        seen.append(key)
        put(self, key, data)

    monkeypatch.setattr(QuotationService, "_put_pdf", record_put)
    audit = QuotationService._audit

    async def fail_audit(self, actor, quotation, event, **metadata):
        if event == "attachment_uploaded":
            raise RuntimeError("synthetic audit failure")
        await audit(self, actor, quotation, event, **metadata)

    async with AsyncSessionLocal() as session:
        actor = await session.scalar(select(User).where(User.email == owner_email))
        assert actor is not None
        with monkeypatch.context() as patch:
            patch.setattr(QuotationService, "_audit", fail_audit)
            with pytest.raises(RuntimeError, match="synthetic audit failure"):
                await QuotationService(session).create(actor, request, document, "audit-failure")
        with pytest.raises(S3Error):
            await asyncio.to_thread(bucket.stat_object, settings.minio_bucket, seen[-1])
        assert not await session.scalar(
            select(func.count())
            .select_from(Quotation)
            .where(Quotation.quotation_number == fields["quotation_number"])
        )

    async with AsyncSessionLocal() as session:
        actor = await session.scalar(select(User).where(User.email == owner_email))
        assert actor is not None
        commit = session.commit

        async def commit_then_disconnect() -> None:
            await commit()
            raise ConnectionError("synthetic connection loss after commit")

        with monkeypatch.context() as patch:
            patch.setattr(session, "commit", commit_then_disconnect)
            with pytest.raises(ConnectionError):
                await QuotationService(session).create(actor, request, document, "ambiguous")
        assert (
            await asyncio.to_thread(bucket.stat_object, settings.minio_bucket, seen[-1])
        ).size == document.size_bytes
        actor = await session.scalar(select(User).where(User.email == owner_email))
        assert actor is not None
        replay = await QuotationService(session).create(actor, request, document, "ambiguous")
        assert replay.attachment is not None and replay.attachment.version == 1

        def fail_storage(_service: QuotationService, _key: str, _data: QuotationPdf) -> None:
            raise OSError("synthetic object write failure")

        with monkeypatch.context() as patch:
            patch.setattr(QuotationService, "_put_pdf", fail_storage)
            with pytest.raises(AppException) as failed:
                await QuotationService(session).attach(
                    actor,
                    replay.id,
                    1,
                    QuotationPdf("new.pdf", BytesIO(), 1, "different"),
                    "failed",
                )
            assert failed.value.error_code == "QUOTATION_STORAGE_UNAVAILABLE"
        actor = await session.scalar(select(User).where(User.email == owner_email))
        assert actor is not None
        assert await QuotationService(session).get(actor, replay.id) == replay


async def test_pdf_inspection_is_bounded_at_real_limit() -> None:
    from app.services.document_service import MAX_DOCUMENT_SIZE

    class BoundedSpool(SpooledTemporaryFile):
        def read(self, size=-1):
            assert 0 < size <= 1024 * 1024
            return super().read(size)

    chunk = b"x" * (1024 * 1024)
    with BoundedSpool(max_size=1024, mode="w+b") as spool:
        expected = sha256(b"%PDF-")
        spool.write(b"%PDF-")
        for _ in range(59):
            spool.write(chunk)
            expected.update(chunk)
        tail = chunk[:-5]
        spool.write(tail)
        expected.update(tail)
        upload = UploadFile(
            cast(BinaryIO, spool),
            filename="boundary.pdf",
            headers=Headers({"content-type": "application/pdf"}),
        )
        result = await read_quotation_pdf(upload)
        assert result.stream is spool and result.stream.tell() == 0
        assert result.size_bytes == MAX_DOCUMENT_SIZE and result.digest == expected.hexdigest()
        spool.seek(0, 2)
        spool.write(b"x")
        with pytest.raises(AppException) as error:
            await read_quotation_pdf(upload)
        assert error.value.status_code == 413


async def test_canceled_inspection_waits_for_borrowed_spool() -> None:
    entered = Event()
    release = Event()

    class BlockingSpool(BytesIO):
        def read(self, size=-1):
            entered.set()
            if not release.wait(timeout=5):
                raise TimeoutError("Test did not release the file reader.")
            assert not self.closed
            return super().read(size)

    with BlockingSpool(pdf_bytes()) as stream:
        file = UploadFile(
            stream, filename="blocking.pdf", headers=Headers({"content-type": "application/pdf"})
        )
        task = asyncio.create_task(read_quotation_pdf(file))
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done()
            assert not stream.closed
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert stream.closed
