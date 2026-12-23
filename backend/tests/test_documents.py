import asyncio
from hashlib import sha256
from io import BytesIO
from threading import Event
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import UploadFile
from minio import Minio
from sqlalchemy import func, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal, engine
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.document import Document, DocumentVersion
from app.models.document_archive import (
    DocumentArchive,
    DocumentArchiveEvent,
    archive_source_fingerprint,
)
from app.models.idempotency_record import IdempotencyRecord
from app.models.notification import Notification
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.user import User
from app.repositories.document_repository import DocumentRepository
from app.services import storage_service
from app.services.document_service import DocumentService
from app.services.storage_service import minio_client
from app.utils.exceptions import AppException
from app.utils.security import utc_now
from tests.concurrency_helpers import race_sessions, status_counts
from tests.test_daily_reports import (
    create_test_client,
    create_user,
    login_for_token,
    setup_project_team,
    skip_if_database_unavailable,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


@pytest.fixture(autouse=True)
def frontend_base_url(monkeypatch):
    monkeypatch.setattr(
        "app.utils.links.get_settings",
        lambda: SimpleNamespace(normalized_frontend_base_url="https://portal.example.com"),
    )


def pdf_bytes(label: str = "doc") -> bytes:
    return f"%PDF-1.4\n1 0 obj<<>>endobj\n% {label}\n%%EOF".encode()


async def test_document_stream_rechecks_membership_before_emitting_next_chunk(monkeypatch):
    await skip_if_database_unavailable()
    chunk = storage_service.CONTENT_CHUNK_SIZE
    contents = pdf_bytes("stream first chunk") + b"a" * chunk + b"last protected fragment"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(), raise_app_exceptions=False),
        base_url="http://testserver",
    ) as client:
        team = await setup_project_team(client)
        director = {"Authorization": f"Bearer {team['op_token']}"}
        assigned = {"Authorization": f"Bearer {team['manager_token']}"}
        identity = await client.get("/api/v1/auth/me", headers=assigned)
        assert identity.status_code == 200
        manager_id = UUID(identity.json()["id"])
        reviewer = await create_user("managing_director")
        review_token = await login_for_token(client, *reviewer)
        uploaded = await client.post(
            "/api/v1/documents", headers=director,
            data={
                "title": "Synthetic streaming evidence", "document_type": "wir",
                "project_id": team["project_id"], "classification": "operational",
            },
            files={"file": ("stream.pdf", contents, "application/pdf")},
        )
        assert uploaded.status_code == 201
        document_id = uploaded.json()["id"]
        version_id = uploaded.json()["versions"][0]["id"]
        base = f"/api/v1/documents/{document_id}"
        approved = await client.post(
            f"{base}/versions/{version_id}/approve", json={"comments": "Synthetic review"},
            headers={"Authorization": f"Bearer {review_token}"},
        )
        assert approved.status_code == 200
        path = f"{base}/download/content?version_id={version_id}"
        authorized = await client.get(path, headers=assigned)
        assert authorized.status_code == 200 and authorized.content == contents
        partial = await client.get(path, headers={**assigned, "Range": "bytes=0-31"})
        assert partial.status_code == 206 and partial.content == contents[:32]
        assert partial.headers["content-range"] == f"bytes 0-31/{len(contents)}"
        assert partial.headers["cache-control"] == "private, no-store"

        entered, release = Event(), Event()
        read_object = Minio.get_object

        def gated_read(storage, bucket, object_name, *, offset=0, **kwargs):
            if offset == chunk:
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("Synthetic membership revocation did not finish")
            return read_object(storage, bucket, object_name, offset=offset, **kwargs)

        monkeypatch.setattr(Minio, "get_object", gated_read)
        transfer = asyncio.create_task(client.get(path, headers=assigned))
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            async with AsyncSessionLocal.begin() as session:
                member = await session.scalar(select(ProjectMember).where(
                    ProjectMember.project_id == UUID(team["project_id"]),
                    ProjectMember.user_id == manager_id,
                    ProjectMember.deleted_at.is_(None),
                ))
                assert member is not None
                member.deleted_at = utc_now()
        finally:
            release.set()
            response = await transfer

        assert response.status_code == 200  # Headers precede the streamed body.
        assert response.content == contents[:chunk]
        assert response.headers["content-length"] == str(len(contents))

        def reject_storage(*_args, **_kwargs):
            pytest.fail("Revoked access must be denied before storage I/O")

        monkeypatch.setattr(Minio, "stat_object", reject_storage)
        monkeypatch.setattr(Minio, "get_object", reject_storage)
        denied = await client.get(path, headers=assigned)
        assert denied.status_code == 404 and denied.json()["error_code"] == "DOCUMENT_NOT_FOUND"
        async with AsyncSessionLocal() as session:
            count = await session.scalar(select(func.count()).select_from(ActivityLog).where(
                ActivityLog.action == "documents.downloaded",
                ActivityLog.entity_id == UUID(document_id), ActivityLog.user_id == manager_id,
            ))
            assert count == 3  # Full, range, and the admitted prefix of the interrupted response.


async def test_document_upload_approval_versioning_and_superseded_download() -> None:
    await skip_if_database_unavailable()

    async with create_test_client() as client:
        setup = await setup_project_team(client)
        approver_email, approver_password = await create_user("managing_director")
        approver_token = await login_for_token(client, approver_email, approver_password)
        approver_headers = {"Authorization": f"Bearer {approver_token}"}
        uploader_headers = {"Authorization": f"Bearer {setup['op_token']}"}
        upload_response = await client.post(
            "/api/v1/documents",
            data={
                "title": "WIR Zone A",
                "document_type": "wir",
                "project_id": setup["project_id"],
            },
            files={"file": ("wir.pdf", pdf_bytes("v1"), "application/pdf")},
            headers=uploader_headers,
        )

        assert upload_response.status_code == 201
        document = upload_response.json()
        assert document["status"] == "pending_approval"
        first_version = document["versions"][0]

        documents = [document]
        for title in ("WIR Zone B", "WIR Zone C"):
            uploaded = await client.post(
                "/api/v1/documents",
                data={"title": title, "document_type": "wir", "project_id": setup["project_id"]},
                files={"file": ("wir.pdf", pdf_bytes(title), "application/pdf")},
                headers=uploader_headers,
            )
            assert uploaded.status_code == 201
            documents.append(uploaded.json())
        for item in documents:
            classified = await client.patch(
                f"/api/v1/documents/{item['id']}/classification",
                json={
                    "classification": "operational",
                    "expected_classification": item["classification"],
                    "expected_updated_at": item["updated_at"],
                    "reason": "Verified WIR evidence.",
                },
                headers=approver_headers,
            )
            assert classified.status_code == 200, classified.text
        for offset, expected_title in enumerate(("WIR Zone C", "WIR Zone B", "WIR Zone A")):
            page = await client.get(
                "/api/v1/documents",
                params={"project_id": setup["project_id"], "limit": 1, "offset": offset},
                headers={"Authorization": f"Bearer {setup['engineer_token']}"},
            )
            assert page.status_code == 200
            assert page.json()["total"] == 3
            assert [item["title"] for item in page.json()["items"]] == [expected_title]

        engineer_notifications = await client.get(
            "/api/v1/notifications",
            headers=uploader_headers,
        )
        assert any(
            item["title"] == "Document uploaded"
            and item["body"]
            == "WIR Zone A is pending approval.\n\n"
            "Open document: https://portal.example.com/documents?documentId="
            f"{document['id']}&versionId={first_version['id']}"
            for item in engineer_notifications.json()["items"]
        )

        approve_response = await client.post(
            f"/api/v1/documents/{document['id']}/versions/{first_version['id']}/approve",
            json={"comments": "Approved"},
            headers=approver_headers,
        )

        assert approve_response.status_code == 200
        active_document = approve_response.json()
        assert active_document["status"] == "active"
        assert active_document["active_version"] == 1

        version_response = await client.post(
            f"/api/v1/documents/{document['id']}/versions",
            data={"classification": "operational"},
            files={"file": ("wir-rev2.pdf", pdf_bytes("v2"), "application/pdf")},
            headers=uploader_headers,
        )
        second_version = max(version_response.json()["versions"], key=lambda item: item["version"])
        second_approve_response = await client.post(
            f"/api/v1/documents/{document['id']}/versions/{second_version['id']}/approve",
            json={"comments": "Revision approved"},
            headers=approver_headers,
        )

        assert second_approve_response.status_code == 200
        revised = second_approve_response.json()
        assert revised["active_version"] == 2
        assert revised["versions"][0]["status"] == "superseded"

        engineer_notifications_after_approval = await client.get(
            "/api/v1/notifications",
            headers=uploader_headers,
        )
        assert any(
            item["title"] == "Document version approved"
            and item["body"]
            == "WIR Zone A version 2 is now active.\n\n"
            "Open document: https://portal.example.com/documents?documentId="
            f"{document['id']}&versionId={second_version['id']}"
            for item in engineer_notifications_after_approval.json()["items"]
        )

        old_download = await client.get(
            f"/api/v1/documents/{document['id']}/download",
            params={"version_id": first_version["id"]},
            headers={"Authorization": f"Bearer {setup['manager_token']}"},
        )

        assert old_download.status_code == 200
        assert old_download.json()["superseded_warning"] is True

        supervisor_download = await client.get(
            f"/api/v1/documents/{document['id']}/download",
            headers={"Authorization": f"Bearer {setup['supervisor_token']}"},
        )
        assert supervisor_download.status_code == 200

        blocked_supervisor_upload = await client.post(
            "/api/v1/documents",
            data={
                "title": "Supervisor Read Only Upload",
                "document_type": "wir",
                "project_id": setup["project_id"],
            },
            files={"file": ("blocked.pdf", pdf_bytes("blocked"), "application/pdf")},
            headers={"Authorization": f"Bearer {setup['supervisor_token']}"},
        )
        assert blocked_supervisor_upload.status_code == 403


@pytest.mark.parametrize("viewer", ("op_token", "progress_reviewer_token"))
async def test_document_content_requires_an_existing_project_even_for_directors(
    viewer: str,
) -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        director = {"Authorization": f"Bearer {team['op_token']}"}
        reader = {"Authorization": f"Bearer {team[viewer]}"}
        response = await client.post(
            "/api/v1/documents",
            data={
                "title": "Deleted parent document", "document_type": "drawing",
                "project_id": team["project_id"], "classification": "operational",
            },
            files={"file": ("plan.pdf", pdf_bytes("deleted parent"), "application/pdf")},
            headers=director,
        )
        assert response.status_code == 201, response.text
        saved = response.json()
        endpoint = f"/api/v1/documents/{saved['id']}/download"
        params = {"version_id": saved["versions"][0]["id"]}
        locator = await client.get(endpoint, headers=reader, params=params)
        assert locator.status_code == 200, locator.text
        content = locator.json()["url"]
        read = await client.get(content, headers=reader)
        assert read.status_code == 200 and read.content == pdf_bytes("deleted parent")
        async with AsyncSessionLocal() as session:
            project = await session.get_one(Project, UUID(team["project_id"]))
            project.deleted_at = utc_now()
            await session.commit()
        assert (await client.get(endpoint, headers=reader, params=params)).status_code == 404
        assert (await client.get(content, headers=reader)).status_code == 404
        listing = await client.get(
            "/api/v1/documents", params={"search": "Deleted parent document"}, headers=reader
        )
        assert listing.status_code == 200 and listing.json()["total"] == 0


async def test_director_cannot_upload_document_after_parent_project_deletion() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        project_id = UUID(team["project_id"])
        headers = {"Authorization": f"Bearer {team['op_token']}"}
        identity = await client.get("/api/v1/auth/me", headers=headers)
        assert identity.status_code == 200
        actor_id = UUID(identity.json()["id"])
        async with AsyncSessionLocal.begin() as session:
            (await session.get_one(Project, project_id)).deleted_at = utc_now()

        settings = get_settings()
        store = minio_client(settings)

        async def object_names() -> set[str | None]:
            return await asyncio.to_thread(
                lambda: {
                    obj.object_name
                    for obj in store.list_objects(settings.minio_bucket, recursive=True)
                }
            )

        objects_before = await object_names()
        key = str(uuid4())
        title = f"Deleted parent {key}"
        response = await client.post(
            "/api/v1/documents",
            headers={**headers, "Idempotency-Key": key},
            data={
                "title": title,
                "document_type": "drawing",
                "classification": "operational",
                "project_id": str(project_id),
            },
            files={"file": ("plan.pdf", pdf_bytes("disposable"), "application/pdf")},
        )
        assert response.status_code == 404
        assert response.json()["error_code"] == "PROJECT_NOT_FOUND"
        assert await object_names() == objects_before
        async with AsyncSessionLocal() as session:
            assert await session.scalar(select(Document.id).where(Document.title == title)) is None
            assert (
                await session.scalar(
                    select(IdempotencyRecord.key).where(IdempotencyRecord.key == key)
                )
                is None
            )
            assert (
                await session.scalar(
                    select(ActivityLog.id).where(
                        ActivityLog.action == "documents.uploaded", ActivityLog.user_id == actor_id
                    )
                )
                is None
            )
            assert (
                await session.scalar(
                    select(Notification.id).where(
                        Notification.title == "Document uploaded", Notification.user_id == actor_id
                    )
                )
                is None
            )


async def test_document_search_finds_uploaded_metadata() -> None:
    await skip_if_database_unavailable()

    async with create_test_client() as client:
        setup = await setup_project_team(client)
        uploaded = await client.post(
            "/api/v1/documents",
            data={
                "title": "Delivery Note Concrete",
                "document_type": "delivery_note",
                "project_id": setup["project_id"],
            },
            files={"file": ("delivery.pdf", pdf_bytes("delivery"), "application/pdf")},
            headers={"Authorization": f"Bearer {setup['op_token']}"},
        )
        assert uploaded.status_code == 201, uploaded.text
        assert uploaded.headers["cache-control"] == "no-store"
        reviewer_email, reviewer_password = await create_user("managing_director")
        reviewer_token = await login_for_token(client, reviewer_email, reviewer_password)
        classified = await client.patch(
            f"/api/v1/documents/{uploaded.json()['id']}/classification",
            json={
                "classification": "operational",
                "expected_classification": uploaded.json()["classification"],
                "expected_updated_at": uploaded.json()["updated_at"],
                "reason": "Verified delivery note.",
            },
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )
        assert classified.status_code == 200, classified.text

        response = await client.get(
            "/api/v1/documents",
            params={"search": "concrete"},
            headers={"Authorization": f"Bearer {setup['engineer_token']}"},
        )

        assert response.status_code == 200
        assert response.json()["total"] >= 1


async def test_document_replacements_serialize_and_keep_active_version() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        approver_email, approver_password = await create_user("managing_director")
        approver_token = await login_for_token(client, approver_email, approver_password)
        uploader = {"Authorization": f"Bearer {team['op_token']}"}
        approver = {"Authorization": f"Bearer {approver_token}"}
        response = await client.post(
            "/api/v1/documents",
            data={
                "title": "Race plan",
                "document_type": "drawing",
                "project_id": team["project_id"],
            },
            files={"file": ("v1.pdf", pdf_bytes("v1"), "application/pdf")},
            headers=uploader,
        )
        assert response.status_code == 201
        document = response.json()
        path = f"/api/v1/documents/{document['id']}"
        first = document["versions"][0]
        response = await client.post(
            f"{path}/versions/{first['id']}/approve", json={}, headers=approver
        )
        assert response.status_code == 200

        document_id = UUID(document["id"])
        identity = (await client.get("/api/v1/auth/me", headers=uploader)).json()

        def replace(label: str):
            async def run(session: AsyncSession) -> int:
                actor = await session.get_one(User, UUID(identity["id"]))
                await DocumentService(session).upload_version(
                    document_id,
                    UploadFile(BytesIO(pdf_bytes(label)), filename=f"{label}.pdf"),
                    actor,
                    f"document-{label}",
                )
                return 200

            return run

        results = await race_sessions(replace("revision-a"), replace("revision-b"))
        assert status_counts(results) == {200: 2}

        listed = await client.get(path, headers=uploader)
        assert listed.status_code == 200
        assert listed.json()["active_version"] == 1
        assert [version["version"] for version in listed.json()["versions"]] == [1, 2, 3]
        assert [version["status"] for version in listed.json()["versions"]] == [
            "active",
            "pending_approval",
            "pending_approval",
        ]
        assert (await client.get(f"{path}/download", headers=uploader)).status_code == 200

        replay = await client.post(
            f"{path}/versions",
            files={"file": ("revision-a.pdf", pdf_bytes("revision-a"), "application/pdf")},
            headers={**uploader, "Idempotency-Key": "document-revision-a"},
        )
        assert replay.status_code == 200
        assert len(replay.json()["versions"]) == 3
        conflict = await client.post(
            f"{path}/versions",
            files={"file": ("revision-a.pdf", pdf_bytes("revision-x"), "application/pdf")},
            headers={**uploader, "Idempotency-Key": "document-revision-a"},
        )
        assert conflict.status_code == 409
        assert conflict.json()["error_code"] == "DOCUMENT_VERSION_KEY_CONFLICT"

        async with AsyncSessionLocal.begin() as session:
            legacy = (await session.execute(select(IdempotencyRecord).where(
                IdempotencyRecord.key == "document-revision-a",
                IdempotencyRecord.user_id == UUID(identity["id"]),
            ))).scalar_one()
            legacy.request_fingerprint = None
        for label, status in (("revision-a", 200), ("revision-x", 409)):
            replay = await client.post(
                f"{path}/versions",
                files={"file": ("revision-a.pdf", pdf_bytes(label), "application/pdf")},
                headers={**uploader, "Idempotency-Key": "document-revision-a"},
            )
            assert replay.status_code == status

        selected = listed.json()["versions"][2]
        forbidden = await client.post(
            f"{path}/versions/{selected['id']}/approve", json={}, headers=uploader
        )
        assert forbidden.status_code == 403
        assert forbidden.json()["error_code"] == "DOCUMENT_SELF_APPROVAL_FORBIDDEN"
        approved = await client.post(
            f"{path}/versions/{selected['id']}/approve", json={}, headers=approver
        )
        assert approved.status_code == 200
        assert approved.json()["active_version"] == 3
        assert approved.json()["versions"][0]["status"] == "superseded"


async def test_archived_version_projection_download_and_exact_upload_replay(monkeypatch) -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client, confirm_progress=False)
        approver_email, approver_password = await create_user("managing_director")
        approver_token = await login_for_token(client, approver_email, approver_password)
        foreign_email, foreign_password = await create_user("group_project_manager")
        foreign_token = await login_for_token(client, foreign_email, foreign_password)
        owner = {"Authorization": f"Bearer {team['op_token']}"}
        approver = {"Authorization": f"Bearer {approver_token}"}
        foreign = {"Authorization": f"Bearer {foreign_token}"}
        created = await client.post(
            "/api/v1/documents",
            data={
                "title": "Archive drawings",
                "document_type": "drawing",
                "classification": "operational",
                "project_id": team["project_id"],
            },
            files={"file": ("original.pdf", pdf_bytes("original"), "application/pdf")},
            headers=owner,
        )
        assert created.status_code == 201, created.text
        document_id = UUID(created.json()["id"])
        path = f"/api/v1/documents/{document_id}"
        old_bytes = pdf_bytes("historical file")
        historic_file = {"file": ("historical.pdf", old_bytes, "application/pdf")}
        upload_headers = {**owner, "Idempotency-Key": "archive-upload-replay"}
        historic = await client.post(
            f"{path}/versions",
            files=historic_file,
            headers=upload_headers,
            data={"classification": "operational"},
        )
        assert historic.status_code == 200, historic.text
        old_id = UUID(historic.json()["versions"][-1]["id"])
        assert (
            await client.post(f"{path}/versions/{old_id}/approve", json={}, headers=approver)
        ).status_code == 200
        active_bytes = pdf_bytes("current file")
        current = await client.post(
            f"{path}/versions",
            files={"file": ("current.pdf", active_bytes, "application/pdf")},
            headers=owner,
            data={"classification": "operational"},
        )
        assert current.status_code == 200, current.text
        current_id = current.json()["versions"][-1]["id"]
        assert (
            await client.post(f"{path}/versions/{current_id}/approve", json={}, headers=approver)
        ).status_code == 200

        locator = await client.get(
            f"{path}/download", params={"version_id": str(old_id)}, headers=owner
        )
        assert locator.status_code == 200, locator.text
        historic_content = locator.json()["url"]
        digest = sha256(old_bytes).hexdigest()
        async with AsyncSessionLocal.begin() as session:
            version = await session.get_one(DocumentVersion, old_id)
            assert version.status == "superseded"
            fingerprint = archive_source_fingerprint(version)
            assert fingerprint is not None
            session.add(
                DocumentArchive(
                    document_version_id=old_id,
                    document_id=document_id,
                    source_bucket=get_settings().minio_bucket,
                    source_key=version.storage_path,
                    source_size=version.size_bytes,
                    source_mime=version.mime_type,
                    source_sha256=digest,
                    source_timestamp=version.created_at,
                    source_fingerprint=fingerprint,
                    tenant_id="synthetic-tenant",
                    site_id="synthetic-site",
                    list_id="synthetic-list",
                    drive_id="synthetic-drive",
                    parent_folder_id="synthetic-folder",
                    remote_name=f"{old_id}.pdf",
                    remote_item_id=str(old_id),
                    remote_etag="synthetic-etag",
                    remote_size=version.size_bytes,
                    remote_sha256=digest,
                    policy_revision="test",
                    policy_digest="a" * 64,
                    verified_at=utc_now(),
                    last_verification_result="verified",
                    state="verified_copy",
                    batch_id="b" * 64,
                    receipt_digest="c" * 64,
                )
            )
            await session.flush()
            session.add(
                DocumentArchiveEvent(
                    document_version_id=old_id,
                    event_type="documents.archive.verified",
                    operator_id="test-operator",
                    approval_id="test-approval",
                    batch_id="b" * 64,
                    policy_digest="a" * 64,
                    receipt_digest="c" * 64,
                    receipt={"evidence": {
                        "outcome": "verified",
                        "source_fingerprint": fingerprint,
                        "source_bucket": get_settings().minio_bucket,
                        "source_key": version.storage_path,
                        "size": version.size_bytes,
                        "sha256": digest,
                    }},
                )
            )

        verified_live = await client.get(historic_content, headers=owner)
        assert verified_live.status_code == 200 and verified_live.content == old_bytes
        original_stat = storage_service.stat_verified_object

        async def stat_and_begin_reclaim(*args, **kwargs):
            metadata = await original_stat(*args, **kwargs)
            async with AsyncSessionLocal.begin() as session:
                (await session.get_one(DocumentArchive, old_id)).state = "reclaim_pending"
            return metadata

        with monkeypatch.context() as patch:
            patch.setattr(storage_service, "stat_verified_object", stat_and_begin_reclaim)
            blocked = await client.get(historic_content, headers=owner)
        assert blocked.status_code == 409
        assert blocked.json()["error_code"] == "DOCUMENT_VERSION_RECOVERY_PENDING"

        params = {"version_id": str(old_id)}
        for state, availability, code in (
            ("reclaim_pending", "recovery_pending", "DOCUMENT_VERSION_RECOVERY_PENDING"),
            ("archived_only", "archived", "DOCUMENT_VERSION_ARCHIVED"),
        ):
            async with AsyncSessionLocal.begin() as session:
                (await session.get_one(DocumentArchive, old_id)).state = state
            versions = (await client.get(f"{path}/versions", headers=owner)).json()
            assert [(entry["status"], entry["storage_availability"]) for entry in versions] == [
                ("pending_approval", "live"),
                ("superseded", availability),
                ("active", "live"),
            ]
            assert "synthetic-" not in str(versions)
            detail = await client.get(path, headers=owner)
            assert detail.json()["versions"] == versions
            listing = await client.get(
                "/api/v1/documents", params={"search": "Archive drawings"}, headers=owner
            )
            listed = next(
                item for item in listing.json()["items"] if item["id"] == str(document_id)
            )
            assert listed["versions"] == versions
            for url in (f"{path}/download", historic_content.split("?")[0]):
                blocked = await client.get(url, params=params, headers=owner)
                assert blocked.status_code == 409 and blocked.json()["error_code"] == code
                for denied_headers, expected in (({}, 401), (foreign, 404)):
                    denied = await client.get(url, params=params, headers=denied_headers)
                    assert denied.status_code == expected, denied.text
                    assert code not in denied.text

        live = await client.get(f"{path}/download/content", headers=owner)
        assert live.status_code == 200 and live.content == active_bytes
        replay = await client.post(
            f"{path}/versions",
            files=historic_file,
            headers=upload_headers,
            data={"classification": "operational"},
        )
        assert replay.status_code == 200 and len(replay.json()["versions"]) == 3

        async with AsyncSessionLocal.begin() as session:
            receipt = (
                await session.scalars(
                    select(IdempotencyRecord).where(
                        IdempotencyRecord.resource_id == old_id,
                        IdempotencyRecord.key == "archive-upload-replay",
                    )
                )
            ).one()
            receipt.request_fingerprint = None

        async def no_storage(*_args):
            pytest.fail("Archived legacy replay must not read object storage.")

        monkeypatch.setattr("app.services.document_service.original_digest", no_storage)
        for filename, content, expected in (
            ("historical.pdf", old_bytes, 200),
            ("historical.pdf", old_bytes.replace(b"historical", b"substitute"), 409),
            ("renamed.pdf", old_bytes, 409),
        ):
            response = await client.post(
                f"{path}/versions",
                files={"file": (filename, content, "application/pdf")},
                headers=upload_headers,
                data={"classification": "operational"},
            )
            assert response.status_code == expected, response.text
            if expected == 200:
                assert len(response.json()["versions"]) == 3
            else:
                assert response.json()["error_code"] == "DOCUMENT_VERSION_KEY_CONFLICT"

        with pytest.raises(DBAPIError, match="events are append-only"):
            async with AsyncSessionLocal.begin() as session:
                await session.execute(
                    update(DocumentArchiveEvent)
                    .where(DocumentArchiveEvent.document_version_id == old_id)
                    .values(approval_id="different")
                )
        with pytest.raises(DBAPIError, match="source identity is immutable"):
            async with AsyncSessionLocal.begin() as session:
                (await session.get_one(DocumentArchive, old_id)).source_key = "different"

        async with AsyncSessionLocal.begin() as session:
            (await session.get_one(DocumentArchive, old_id)).receipt_digest = "d" * 64
        mismatched_receipt = await client.post(
            f"{path}/versions", files=historic_file, headers=upload_headers,
            data={"classification": "operational"},
        )
        assert mismatched_receipt.status_code == 409
        assert mismatched_receipt.json()["error_code"] == "DOCUMENT_VERSION_KEY_CONFLICT"

        async with AsyncSessionLocal.begin() as session:
            (await session.get_one(DocumentVersion, old_id)).deleted_at = utc_now()
        deleted = await client.get(historic_content, headers=owner)
        assert deleted.status_code == 404 and "DOCUMENT_VERSION_ARCHIVED" not in deleted.text


async def test_replacement_failure_discards_only_the_new_object(monkeypatch) -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        approver_email, approver_password = await create_user("managing_director")
        approver_token = await login_for_token(client, approver_email, approver_password)
        actor = {"Authorization": f"Bearer {team['op_token']}"}
        approver = {"Authorization": f"Bearer {approver_token}"}
        response = await client.post(
            "/api/v1/documents",
            data={
                "title": "Failure plan",
                "document_type": "drawing",
                "project_id": team["project_id"],
            },
            files={"file": ("v1.pdf", pdf_bytes("v1"), "application/pdf")},
            headers=actor,
        )
        assert response.status_code == 201
        document = response.json()
        path = f"/api/v1/documents/{document['id']}"
        version = document["versions"][0]
        approved = await client.post(
            f"{path}/versions/{version['id']}/approve", json={}, headers=approver
        )
        assert approved.status_code == 200

        async def fail_record(*args, **kwargs):
            raise RuntimeError("synthetic persistence failure")

        monkeypatch.setattr(DocumentRepository, "add_version", fail_record)
        failed = await client.post(
            f"{path}/versions",
            files={"file": ("v2.pdf", pdf_bytes("v2"), "application/pdf")},
            headers=actor,
        )
        assert failed.status_code == 503
        assert failed.json()["error_code"] == "DOCUMENT_VERSION_SAVE_FAILED"
        current = await client.get(path, headers=actor)
        assert current.json()["active_version"] == 1
        assert len(current.json()["versions"]) == 1
        settings = get_settings()
        stored = list(
            minio_client(settings).list_objects(
                settings.minio_bucket, prefix=f"documents/{document['id']}/", recursive=True
            )
        )
        assert [item.object_name for item in stored] == [version["storage_path"]]


async def test_unclassified_documents_are_restricted_until_independent_review() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        uploader = {"Authorization": f"Bearer {team['op_token']}"}
        uploaded = await client.post(
            "/api/v1/documents",
            data={
                "title": "Restricted Site Evidence",
                "document_type": "wir",
                "project_id": team["project_id"],
            },
            files={"file": ("restricted.pdf", pdf_bytes(), "application/pdf")},
            headers=uploader,
        )
        assert uploaded.status_code == 201, uploaded.text
        assert uploaded.headers["cache-control"] == "no-store"
        document = uploaded.json()
        assert document["classification"] == "unclassified"

        manager = {"Authorization": f"Bearer {team['supervisor_token']}"}
        for path in (
            f"/api/v1/documents/{document['id']}",
            f"/api/v1/documents/{document['id']}/download",
            f"/api/v1/documents/{document['id']}/versions",
        ):
            denied = await client.get(path, headers=manager)
            assert denied.status_code == 404, (path, denied.text)
        hidden = await client.get("/api/v1/documents", headers=manager)
        assert hidden.headers["cache-control"] == "no-store"
        assert document["id"] not in {item["id"] for item in hidden.json()["items"]}

        denied_review = await client.patch(
            f"/api/v1/documents/{document['id']}/classification",
            json={
                "classification": "operational",
                "expected_classification": document["classification"],
                "expected_updated_at": document["updated_at"],
                "reason": "Reviewed",
            },
            headers=manager,
        )
        assert denied_review.status_code == 403

        reviewer_email, reviewer_password = await create_user("managing_director")
        reviewer_token = await login_for_token(client, reviewer_email, reviewer_password)
        reviewer = {"Authorization": f"Bearer {reviewer_token}"}
        reviewed = await client.patch(
            f"/api/v1/documents/{document['id']}/classification",
            json={
                "classification": "operational",
                "expected_classification": document["classification"],
                "expected_updated_at": document["updated_at"],
                "reason": "Verified site evidence.",
            },
            headers=reviewer,
        )
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["classification"] == "operational"
        manager_read = await client.get(
            f"/api/v1/documents/{document['id']}", headers=manager
        )
        assert manager_read.status_code == 200
        assert manager_read.headers["cache-control"] == "no-store"

        duplicate = await client.patch(
            f"/api/v1/documents/{document['id']}/classification",
            json={
                "classification": "operational",
                "expected_classification": reviewed.json()["classification"],
                "expected_updated_at": reviewed.json()["updated_at"],
                "reason": "Second review.",
            },
            headers=reviewer,
        )
        assert duplicate.status_code == 409
        assert duplicate.json()["error_code"] == "EVIDENCE_CLASSIFICATION_ALREADY_REVIEWED"

        invoice = await client.post(
            "/api/v1/documents",
            data={
                "title": "Restricted Invoice Evidence",
                "document_type": "invoice",
                "project_id": team["project_id"],
            },
            files={"file": ("invoice.pdf", pdf_bytes("invoice"), "application/pdf")},
            headers=uploader,
        )
        assert invoice.status_code == 201
        assert invoice.json()["classification"] == "financial"
        manager_invoice = await client.get(
            f"/api/v1/documents/{invoice.json()['id']}",
            headers={"Authorization": f"Bearer {team['supervisor_token']}"},
        )
        assert manager_invoice.status_code == 404


async def test_restricted_document_version_keeps_parent_fail_closed() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        uploader = {"Authorization": f"Bearer {team['op_token']}"}
        uploaded = await client.post(
            "/api/v1/documents",
            data={
                "title": "Mixed Classification Version",
                "document_type": "wir",
                "project_id": team["project_id"],
            },
            files={"file": ("mixed.pdf", pdf_bytes(), "application/pdf")},
            headers=uploader,
        )
        assert uploaded.status_code == 201, uploaded.text
        document = uploaded.json()
        version_id = UUID(document["versions"][0]["id"])
        async with AsyncSessionLocal.begin() as session:
            version = await session.get(DocumentVersion, version_id)
            assert version is not None
            version.classification = "financial"

        supervisor = {"Authorization": f"Bearer {team['supervisor_token']}"}
        for path in (
            f"/api/v1/documents/{document['id']}",
            f"/api/v1/documents/{document['id']}/versions",
            f"/api/v1/documents/{document['id']}/download",
        ):
            denied = await client.get(path, headers=supervisor)
            assert denied.status_code == 404, (path, denied.text)
        listed = await client.get("/api/v1/documents", headers=supervisor)
        assert document["id"] not in {item["id"] for item in listed.json()["items"]}

        reviewer_email, reviewer_password = await create_user("managing_director")
        reviewer_token = await login_for_token(client, reviewer_email, reviewer_password)
        stale_downgrade = await client.patch(
            f"/api/v1/documents/{document['id']}/classification",
            json={
                "classification": "operational",
                "expected_classification": "unclassified",
                "expected_updated_at": document["updated_at"],
                "reason": "Review version classifications.",
            },
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )
        assert stale_downgrade.status_code == 422, stale_downgrade.text
        assert stale_downgrade.json()["error_code"] == "EVIDENCE_CLASSIFICATION_INVALID"
        financial_read = await client.get(
            f"/api/v1/documents/{document['id']}",
            headers={"Authorization": f"Bearer {reviewer_token}"},
        )
        assert financial_read.status_code == 200, financial_read.text
        assert financial_read.json()["versions"][0]["classification"] == "financial"

        operational_upload = await client.post(
            "/api/v1/documents",
            data={
                "title": "Version Restriction Filter",
                "document_type": "wir",
                "project_id": team["project_id"],
                "classification": "operational",
            },
            files={"file": ("filter.pdf", pdf_bytes(), "application/pdf")},
            headers=uploader,
        )
        assert operational_upload.status_code == 201, operational_upload.text
        operational_document = operational_upload.json()
        operational_version_id = UUID(operational_document["versions"][0]["id"])
        async with AsyncSessionLocal.begin() as session:
            version = await session.get(DocumentVersion, operational_version_id)
            assert version is not None
            version.classification = "financial"
        direct_denial = await client.get(
            f"/api/v1/documents/{operational_document['id']}", headers=supervisor
        )
        assert direct_denial.status_code == 404, direct_denial.text
        listed = await client.get("/api/v1/documents", headers=supervisor)
        assert operational_document["id"] not in {
            item["id"] for item in listed.json()["items"]
        }


async def test_initial_document_partial_put_is_compensated(monkeypatch) -> None:
    await skip_if_database_unavailable()
    keys: list[str] = []
    upload = DocumentService._upload_object

    def put_then_fail(service, key, data, content_type):
        upload(service, key, data, content_type)
        keys.append(key)
        raise RuntimeError("Synthetic interrupted put")

    async with create_test_client() as client:
        email, password = await create_user("operations_director")
        token = await login_for_token(client, email, password)
        monkeypatch.setattr(DocumentService, "_upload_object", put_then_fail)
        response = await client.post(
            "/api/v1/documents",
            data={"title": "Synthetic interrupted upload", "document_type": "drawing"},
            files={"file": ("test.pdf", pdf_bytes(), "application/pdf")},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 503
        assert response.json()["error_code"] == "DOCUMENT_UPLOAD_SAVE_FAILED"
        assert len(keys) == 1
        settings = get_settings()
        assert not list(minio_client(settings).list_objects(
            settings.minio_bucket, prefix=keys[0], recursive=True
        ))


async def test_initial_upload_waits_for_cancelled_put_before_cleanup(monkeypatch) -> None:
    await skip_if_database_unavailable()
    email, _ = await create_user("operations_director")
    started = Event()
    release = Event()
    keys: list[str] = []
    upload = DocumentService._upload_object

    def delayed_put(service, key, data, content_type):
        keys.append(key)
        started.set()
        if not release.wait(timeout=10):
            raise RuntimeError("Synthetic put timed out")
        upload(service, key, data, content_type)

    monkeypatch.setattr(DocumentService, "_upload_object", delayed_put)
    async with AsyncSessionLocal() as session:
        actor = (await session.execute(select(User).where(User.email == email))).scalar_one()
        task = asyncio.create_task(DocumentService(session).upload_document(
            title="Synthetic cancelled upload", document_type="drawing", project_id=None,
            expiry_date=None, file=UploadFile(BytesIO(pdf_bytes()), filename="test.pdf"),
            actor=actor,
        ))
        try:
            assert await asyncio.to_thread(started.wait, 5)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                assert not task.done()
        finally:
            release.set()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert not await session.scalar(
            select(Document.id).where(Document.id == UUID(keys[0].split("/")[1]))
        )
        settings = get_settings()
        assert not list(minio_client(settings).list_objects(
            settings.minio_bucket, prefix=keys[0], recursive=True
        ))


async def test_lost_document_commit_acknowledgement_retains_object(monkeypatch) -> None:
    await skip_if_database_unavailable()
    email, _ = await create_user("operations_director")
    async with AsyncSessionLocal() as session:
        actor = (await session.execute(select(User).where(User.email == email))).scalar_one()
        user_id = actor.id
        commit = session.commit

        async def lose_acknowledgement():
            await commit()
            raise RuntimeError("Synthetic lost commit acknowledgement")

        monkeypatch.setattr(session, "commit", lose_acknowledgement)
        with pytest.raises(AppException) as failed:
            await DocumentService(session).upload_document(
                title="Synthetic lost acknowledgement", document_type="drawing", project_id=None,
                expiry_date=None, file=UploadFile(BytesIO(pdf_bytes()), filename="test.pdf"),
                actor=actor,
            )
        assert failed.value.error_code == "DOCUMENT_UPLOAD_SAVE_FAILED"
    async with AsyncSessionLocal() as session:
        version = (await session.execute(select(DocumentVersion).where(
            DocumentVersion.uploaded_by == user_id
        ))).scalar_one()
        settings = get_settings()
        metadata = minio_client(settings).stat_object(settings.minio_bucket, version.storage_path)
        assert metadata.size == len(pdf_bytes())


async def test_administrative_executive_reads_operational_documents_on_every_project() -> None:
    await skip_if_database_unavailable()
    async with create_test_client() as client:
        team = await setup_project_team(client)
        director = {"Authorization": f"Bearer {team['op_token']}"}
        account = await create_user("administrative_executive")
        executive = {"Authorization": f"Bearer {await login_for_token(client, *account)}"}
        outsider_account = await create_user("site_supervisor")
        outsider = {"Authorization": f"Bearer {await login_for_token(client, *outsider_account)}"}
        reviewer_account = await create_user("managing_director")
        reviewer = {
            "Authorization": f"Bearer {await login_for_token(client, *reviewer_account)}"
        }

        async def upload(title: str, **fields: str) -> dict:
            created = await client.post(
                "/api/v1/documents",
                headers=director,
                data={"title": title, "document_type": "wir", **fields},
                files={"file": ("evidence.pdf", pdf_bytes(title), "application/pdf")},
            )
            assert created.status_code == 201, created.text
            document = created.json()
            approved = await client.post(
                f"/api/v1/documents/{document['id']}"
                f"/versions/{document['versions'][0]['id']}/approve",
                json={"comments": "Synthetic review"},
                headers=reviewer,
            )
            assert approved.status_code == 200, approved.text
            return document

        project = {"project_id": team["project_id"]}
        operational = await upload("Operational", classification="operational", **project)
        unreviewed = await upload("Unreviewed", **project)
        invoice = await upload("Invoice", **{**project, "document_type": "invoice"})
        company = await upload("Company", classification="operational")

        readable = await client.get(f"/api/v1/documents/{operational['id']}", headers=executive)
        assert readable.status_code == 200, readable.text
        download = await client.get(
            f"/api/v1/documents/{operational['id']}/download", headers=executive
        )
        assert download.status_code == 200, download.text
        listed = await client.get(
            "/api/v1/documents", params={**project, "limit": 100}, headers=executive
        )
        assert [item["id"] for item in listed.json()["items"]] == [operational["id"]]
        for hidden in (unreviewed, invoice, company):
            denied = await client.get(f"/api/v1/documents/{hidden['id']}", headers=executive)
            assert denied.status_code == 404, hidden["title"]
        assert (
            await client.get(f"/api/v1/documents/{operational['id']}", headers=outsider)
        ).status_code == 404

        project_code = (
            await client.get(f"/api/v1/projects/{team['project_id']}", headers=director)
        ).json()["code"]
        for headers, visible in ((executive, True), (outsider, False)):
            options = await client.get(
                "/api/v1/documents/project-options",
                params={"search": project_code},
                headers=headers,
            )
            found = {item["id"] for item in options.json()["items"]}
            assert (team["project_id"] in found) is visible

        blocked_upload = await client.post(
            "/api/v1/documents",
            headers=executive,
            data={"title": "Blocked", "document_type": "wir", **project},
            files={"file": ("blocked.pdf", pdf_bytes(), "application/pdf")},
        )
        assert blocked_upload.status_code == 403
        assert (
            await client.get(f"/api/v1/projects/{team['project_id']}", headers=executive)
        ).status_code == 403

        async with AsyncSessionLocal.begin() as session:
            record = await session.get(Project, UUID(team["project_id"]))
            assert record is not None
            record.deleted_at = utc_now()
        assert (
            await client.get(f"/api/v1/documents/{operational['id']}", headers=executive)
        ).status_code == 404
