"""CFG-14 synthetic checks; no successful classification or retention writes."""

import json
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.document import Document, DocumentVersion
from app.models.photo import Photo
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.user import User
from app.services.audit_retention_policy import (
    AuditRetentionPolicy,
    AuditRetentionPolicyError,
    load_audit_retention_policy,
)
from app.services.audit_service import AuditService
from app.services.evidence_classification import (
    ensure_evidence_classification_access,
    ensure_evidence_classification_reviewer,
    readable_document_ids,
    readable_photo_ids,
)
from app.utils.exceptions import AppException, NotFoundException, PermissionDeniedException
from app.utils.security import utc_now
from tests.test_daily_reports import (
    create_test_client,
    create_user,
    login_for_token,
    skip_if_database_unavailable,
)

DIRECTORS = ("managing_director", "operations_director")
OTHER_ROLES = (
    "group_project_manager",
    "mep_project_manager",
    "quantity_surveyor",
    "senior_site_supervisor",
    "site_supervisor",
    "hr_manager",
    "administrative_executive",
    "hr_executive_reader",
    "super_admin",
    "admin",
    "unknown",
)


@pytest.mark.parametrize("role", DIRECTORS + OTHER_ROLES)
@pytest.mark.parametrize("classification", ["operational", "financial"])
def test_cfg14_only_independent_business_directors_are_eligible(role, classification):
    actor = User(id=uuid4(), role=role)
    uploader_id = uuid4()
    if role in DIRECTORS:
        ensure_evidence_classification_reviewer(actor, uploader_id, classification)
    else:
        with pytest.raises(AppException) as denied:
            ensure_evidence_classification_reviewer(actor, uploader_id, classification)
        assert denied.value.status_code == 403
        assert denied.value.error_code == (
            "INVALID_ROLE" if role in {"admin", "unknown"} else "PERMISSION_DENIED"
        )


@pytest.mark.parametrize("role", DIRECTORS)
@pytest.mark.parametrize("classification", ["operational", "financial"])
def test_cfg14_directors_cannot_review_their_own_upload(role, classification):
    actor = User(id=uuid4(), role=role)
    with pytest.raises(PermissionDeniedException, match="independent"):
        ensure_evidence_classification_reviewer(actor, actor.id, classification)


@pytest.mark.parametrize("classification", ["unclassified", "financial", "unknown"])
def test_cfg14_uploading_does_not_grant_restricted_read_access(classification):
    actor = User(id=uuid4(), role="mep_project_manager")
    with pytest.raises(NotFoundException) as denied:
        ensure_evidence_classification_access(classification, actor.id, actor)
    assert denied.value.status_code == 404
    ensure_evidence_classification_access("operational", actor.id, actor)
    with pytest.raises(NotFoundException):
        ensure_evidence_classification_access(
            "operational", actor.id, actor, financial_document=True
        )


@pytest.fixture
async def cfg14_evidence():
    await engine.dispose()
    await skip_if_database_unavailable()
    credentials = {}
    actors = {}
    for key, role in (
        ("uploader", "operations_director"),
        ("reviewer", "managing_director"),
        ("reader", "mep_project_manager"),
        ("financial_reader", "group_project_manager"),
    ):
        credentials[key] = await create_user(role)
        async with AsyncSessionLocal() as session:
            actors[key] = await session.scalar(
                select(User).where(User.email == credentials[key][0])
            )

    async with AsyncSessionLocal() as session:
        projects = [
            Project(
                id=uuid4(),
                name="CFG-14 synthetic project",
                code=uuid4().hex[:16],
                scope_of_work="Synthetic only",
                target_end_date=utc_now().date(),
            )
            for _ in range(2)
        ]
        session.add_all(projects)
        await session.flush()
        session.add_all(
            [
                ProjectMember(project_id=projects[0].id, user_id=actors[key].id)
                for key in ("reader", "financial_reader")
            ]
        )
        documents = {}
        photos = {}
        for label, parent_class, retained_class, project_id in (
            ("operational", "operational", None, projects[0].id),
            ("default", None, None, projects[0].id),
            ("financial", "financial", None, projects[0].id),
            ("retained_unclassified", "operational", "unclassified", projects[0].id),
            ("retained_financial", "operational", "financial", projects[0].id),
            ("foreign", "operational", None, projects[1].id),
            ("company", "operational", None, None),
        ):
            document = Document(
                id=uuid4(),
                title=f"CFG-14 synthetic {label}",
                document_type="wir",
                project_id=project_id,
                metadata_json={},
                uploaded_by=actors["uploader"].id,
                active_version=2 if retained_class else 1,
            )
            if parent_class is not None:
                document.classification = parent_class
            version = DocumentVersion(
                id=uuid4(),
                document_id=document.id,
                version=document.active_version,
                status="active",
                storage_path=f"synthetic-cfg14/{uuid4()}.pdf",
                original_name="synthetic-only.pdf",
                mime_type="application/pdf",
                size_bytes=10,
                uploaded_by=actors["uploader"].id,
            )
            if parent_class is not None:
                version.classification = parent_class
            document.versions = [version]
            if retained_class:
                document.versions.append(
                    DocumentVersion(
                        id=uuid4(),
                        document_id=document.id,
                        version=1,
                        status="superseded",
                        classification=retained_class,
                        deleted_at=utc_now(),
                        storage_path=f"synthetic-cfg14/{uuid4()}.pdf",
                        original_name="synthetic-retained.pdf",
                        mime_type="application/pdf",
                        size_bytes=10,
                        uploaded_by=actors["uploader"].id,
                    )
                )
            photo = Photo(
                id=uuid4(),
                filename="synthetic-only.jpg",
                original_name="synthetic-only.jpg",
                storage_path=f"synthetic-cfg14/{uuid4()}.jpg",
                thumbnail_path=f"synthetic-cfg14/{uuid4()}.jpg",
                mime_type="image/jpeg",
                size_bytes=10,
                entity_type="document",
                entity_id=document.id,
                uploaded_by=actors["uploader"].id,
            )
            if parent_class is not None:
                photo.classification = parent_class
            session.add_all([document, photo])
            documents[label], photos[label] = document, photo
        log = ActivityLog(
            id=uuid4(),
            action="synthetic.cfg14.retained",
            event_type="audit",
            storage_tier="archive",
            created_at=utc_now() - timedelta(days=800),
            archived_at=utc_now() - timedelta(days=400),
            retention_until=utc_now() - timedelta(days=1),
        )
        session.add(log)
        await session.commit()
        frozen = {
            row.id: (row.classification, row.updated_at)
            for row in [*documents.values(), *photos.values()]
        }
        frozen_versions = {
            v.id: (v.classification, v.storage_path, v.deleted_at)
            for d in documents.values()
            for v in d.versions
        }
        frozen_log = (log.retention_until, log.storage_tier, log.archived_at)

    try:
        yield credentials, actors, documents, photos, log.id
    finally:
        async with AsyncSessionLocal() as session:
            for model, rows in ((Document, documents), (Photo, photos)):
                for row in rows.values():
                    actual = await session.get(model, row.id)
                    assert actual is not None
                    assert (actual.classification, actual.updated_at) == frozen[row.id]
            for version_id, expected in frozen_versions.items():
                actual = await session.get(DocumentVersion, version_id)
                assert actual is not None
                assert (actual.classification, actual.storage_path, actual.deleted_at) == expected
            retained = await session.get(ActivityLog, log.id)
            assert retained is not None
            assert (
                retained.retention_until,
                retained.storage_tier,
                retained.archived_at,
            ) == frozen_log
            assert not await session.scalar(
                select(ActivityLog.id).where(
                    ActivityLog.entity_id.in_([*frozen]),
                    ActivityLog.action.in_(
                        [
                            "documents.classification_reviewed",
                            "photos.classification_reviewed",
                        ]
                    ),
                )
            )
        await engine.dispose()


async def test_cfg14_defaults_and_scoped_reads_fail_closed(cfg14_evidence):
    credentials, _, documents, photos, _ = cfg14_evidence
    assert documents["default"].classification == "unclassified"
    assert documents["default"].versions[0].classification == "unclassified"
    assert photos["default"].classification == "unclassified"
    async with create_test_client() as client:
        for actor in ("reader", "financial_reader"):
            token = await login_for_token(client, *credentials[actor])
            headers = {"Authorization": f"Bearer {token}"}
            allowed = await client.get(
                f"/api/v1/documents/{documents['operational'].id}", headers=headers
            )
            assert allowed.status_code == 200
            assert allowed.headers["Cache-Control"] == "no-store"
            for label in ("foreign", "company"):
                for path in (
                    f"/api/v1/documents/{documents[label].id}",
                    f"/api/v1/documents/{documents[label].id}/download",
                    f"/api/v1/photos/{photos[label].id}/download",
                ):
                    denied = await client.get(path, headers=headers)
                    assert denied.status_code == 404, denied.text
                    assert "synthetic-only" not in denied.text
                    assert "url" not in denied.json()
            listing = await client.get("/api/v1/documents", headers=headers)
            assert listing.status_code == 200
            expected = {
                d.id for label, d in documents.items() if label not in {"foreign", "company"}
            }
            if actor == "reader":
                expected = {documents["operational"].id}
            assert {item["id"] for item in listing.json()["items"]} == {str(i) for i in expected}


async def test_cfg14_retained_versions_block_metadata_urls_and_history(cfg14_evidence):
    credentials, actors, documents, photos, _ = cfg14_evidence
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials["reader"])
        headers = {"Authorization": f"Bearer {token}"}
        for label in ("default", "financial", "retained_unclassified", "retained_financial"):
            document = documents[label]
            paths = [
                f"/api/v1/documents/{document.id}",
                f"/api/v1/documents/{document.id}/download",
                *(
                    f"/api/v1/documents/{document.id}/download?version_id={v.id}"
                    for v in document.versions
                ),
                *(
                    f"/api/v1/photos/{photos[label].id}{suffix}"
                    for suffix in ("", "/download", "/thumbnail")
                ),
            ]
            for path in paths:
                denied = await client.get(path, headers=headers)
                assert denied.status_code == 404, denied.text
                assert "synthetic-only" not in denied.text
                assert "synthetic-cfg14" not in denied.text
                assert "url" not in denied.json()
        token = await login_for_token(client, *credentials["financial_reader"])
        for label in ("retained_unclassified", "retained_financial"):
            response = await client.get(
                f"/api/v1/documents/{documents[label].id}",
                headers={"Authorization": f"Bearer {token}"},
            )
            assert response.status_code == 200
            assert response.headers["Cache-Control"] == "no-store"
            assert len(response.json()["versions"]) == 2
    labels = ("operational", "default", "financial", "retained_unclassified", "retained_financial")
    async with AsyncSessionLocal() as session:
        assert await readable_document_ids(
            session, [documents[label].id for label in labels], actors["reader"]
        ) == [documents["operational"].id]
        assert await readable_photo_ids(
            session, [photos[label].id for label in labels], actors["reader"]
        ) == [photos["operational"].id]


async def test_cfg14_review_routes_recheck_independence_scope_and_revision(cfg14_evidence):
    credentials, _, documents, photos, _ = cfg14_evidence
    async with create_test_client() as client:
        for actor in ("uploader", "reader", "financial_reader", "reviewer"):
            token = await login_for_token(client, *credentials[actor])
            for kind, rows in (("documents", documents), ("photos", photos)):
                row = rows["default"]
                payload = {
                    "classification": "operational",
                    "expected_classification": "unclassified",
                    "expected_updated_at": row.updated_at.isoformat(),
                    "reason": "Synthetic rejection check; no approval or content review.",
                }
                if actor == "reviewer":
                    payload["expected_updated_at"] = (
                        row.updated_at - timedelta(seconds=1)
                    ).isoformat()
                denied = await client.patch(
                    f"/api/v1/{kind}/{row.id}/classification",
                    json=payload,
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert denied.status_code == (409 if actor == "reviewer" else 403), denied.text
                assert denied.json()["error_code"] == (
                    "EVIDENCE_CLASSIFICATION_CONFLICT"
                    if actor == "reviewer"
                    else "PERMISSION_DENIED"
                )
                if actor == "reader":
                    foreign = rows["foreign"]
                    denied = await client.patch(
                        f"/api/v1/{kind}/{foreign.id}/classification",
                        json={
                            **payload,
                            "expected_classification": "operational",
                            "expected_updated_at": foreign.updated_at.isoformat(),
                        },
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    assert denied.status_code == 404


async def test_cfg14_financial_parent_and_retained_versions_cannot_be_downgraded(cfg14_evidence):
    credentials, _, documents, photos, _ = cfg14_evidence
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials["reviewer"])
        for kind, rows in (("documents", documents), ("photos", photos)):
            for label in ("financial", "retained_financial"):
                row = rows[label]
                denied = await client.patch(
                    f"/api/v1/{kind}/{row.id}/classification",
                    json={
                        "classification": "operational",
                        "expected_classification": row.classification,
                        "expected_updated_at": row.updated_at.isoformat(),
                        "reason": "Synthetic prohibited downgrade attempt.",
                    },
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert denied.status_code == 422, denied.text
                assert denied.json()["error_code"] == "EVIDENCE_CLASSIFICATION_INVALID"


async def test_cfg14_retain_only_does_not_delete_expired_synthetic_audit(cfg14_evidence):
    *_, log_id = cfg14_evidence
    async with AsyncSessionLocal() as session:
        audit = AuditService(session)
        assert audit.settings.log_purge_enabled is False
        assert audit.settings.audit_retention_policy_path is None
        assert audit.settings.audit_retention_policy_sha256 is None
        assert await audit.purge_logs() == 0
        assert await session.get(ActivityLog, log_id) is not None


async def test_cfg14_disabled_purge_returns_before_policy_or_database_access():
    session = AsyncMock(spec=AsyncSession)
    audit = AuditService(session)
    audit.settings = Settings(_env_file=None, log_purge_enabled=False)
    audit.configured_retention_policy = Mock(
        side_effect=AssertionError("Policy must not be loaded")
    )
    assert await audit.purge_logs() == 0
    audit.configured_retention_policy.assert_not_called()
    session.execute.assert_not_awaited()


def test_cfg14_hold_policy_and_digest_fail_closed_without_activation(tmp_path: Path):
    assert Settings.model_fields["log_purge_enabled"].default is False
    assert load_audit_retention_policy(None, None) is None
    fields = {
        "schema_version": 1,
        "decision_id": "D-28-POLICY",
        "policy_id": "synthetic-cfg14",
        "revision": "synthetic-only",
        "approved_at": "2000-01-01T00:00:00Z",
        "approval_ref": "synthetic-fixture-no-business-approval",
        "mode": "retain_only",
        "default_unknown_disposition": "preserve_and_report",
        "holds_required": True,
        "classes": [
            {
                "class_id": "synthetic-only",
                "predicates": [
                    {
                        "event_type": "audit",
                        "action": "synthetic.cfg14.retained",
                    }
                ],
                "start_event": "created_at",
                "duration_unit": "days",
                "duration_value": 7,
                "hold_behavior": "retain_held",
            }
        ],
    }
    path = tmp_path / "synthetic-policy.json"
    path.write_text(json.dumps(fields))
    digest = sha256(path.read_bytes()).hexdigest()
    with pytest.raises(AuditRetentionPolicyError, match="digest_mismatch"):
        load_audit_retention_policy(str(path), "0" * 64)
    with pytest.raises(AuditRetentionPolicyError, match="hold_schema_unavailable"):
        load_audit_retention_policy(str(path), digest)
    policy = AuditRetentionPolicy.model_validate(fields)
    existing = utc_now() + timedelta(days=100)
    assert policy.deadline("synthetic.cfg14.retained", "audit", utc_now(), existing) == existing
    assert policy.deadline("synthetic.unknown", "audit", utc_now(), None) is None
    assert policy.deadline("synthetic.unknown", "audit", utc_now(), existing) == existing
