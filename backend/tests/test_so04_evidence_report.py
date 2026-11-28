"""SO-04 restricted diagnostics and rejected reviews using synthetic evidence only."""

import asyncio
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from app.database import AsyncSessionLocal, engine
from app.models.document import Document, DocumentVersion
from app.models.photo import Photo
from app.models.project import Project
from app.models.user import User
from app.services.evidence_classification import effective_document_classification
from app.utils.security import utc_now
from scripts import report_legacy_site_workflows as diagnostic
from tests.test_cfg14_evidence_boundaries import cfg14_evidence as cfg14_evidence
from tests.test_daily_reports import (
    create_test_client,
    login_for_token,
    skip_if_database_unavailable,
)


@pytest.fixture
async def evidence():
    await engine.dispose()
    await skip_if_database_unavailable()
    documents, photos = {}, {}
    async with AsyncSessionLocal.begin() as session:
        project = Project(
            id=uuid4(),
            name="SO-04 synthetic project",
            code=uuid4().hex[:16],
            scope_of_work="Synthetic diagnostic fixtures only",
            target_end_date=utc_now().date(),
        )
        session.add(project)
        await session.flush()
        for label, parent_class, retained_class, parent_deleted, version_deleted in (
            ("active", "unclassified", None, False, False),
            ("deleted", "unclassified", None, True, False),
            ("retained_unclassified", "operational", "unclassified", False, False),
            ("deleted_version", "operational", "unclassified", False, True),
            ("retained_financial", "operational", "financial", False, False),
            ("deleted_financial_version", "operational", "financial", False, True),
            ("mixed_parent", "unclassified", "financial", False, False),
            ("deleted_parent_version", "operational", "unclassified", True, False),
            ("operational", "operational", None, False, False),
        ):
            document = Document(
                id=uuid4(),
                title="PRIVATE-SO04-TITLE-invoice.jpg",
                document_type="delivery_note",
                classification=parent_class,
                project_id=project.id,
                status="active",
                active_version=2 if retained_class else 1,
                metadata_json={"private": "PRIVATE-SO04-METADATA"},
                deleted_at=utc_now() if parent_deleted else None,
                versions=[],
            )
            for number, classification in (
                [(1, retained_class), (2, parent_class)] if retained_class else [(1, parent_class)]
            ):
                document.versions.append(
                    DocumentVersion(
                        id=uuid4(),
                        version=number,
                        classification=classification,
                        status="superseded" if number != document.active_version else "active",
                        storage_path=f"PRIVATE-SO04-STORAGE/{uuid4()}.pdf",
                        original_name="PRIVATE-SO04-ORIGINAL-invoice.pdf",
                        mime_type="application/pdf",
                        size_bytes=10,
                        deleted_at=utc_now() if number == 1 and version_deleted else None,
                    )
                )
            photo = Photo(
                id=uuid4(),
                filename="PRIVATE-SO04-FILENAME.jpg",
                original_name="PRIVATE-SO04-ORIGINAL.jpg",
                storage_path=f"PRIVATE-SO04-STORAGE/{uuid4()}.jpg",
                thumbnail_path=f"PRIVATE-SO04-THUMBNAIL/{uuid4()}.jpg",
                mime_type="image/jpeg",
                size_bytes=10,
                entity_type="document",
                entity_id=document.id,
                classification="operational" if label == "operational" else "unclassified",
                caption="PRIVATE-SO04-CAPTION",
                deleted_at=utc_now() if label == "deleted" else None,
            )
            session.add_all([document, photo])
            documents[label], photos[label] = document, photo
    try:
        yield SimpleNamespace(project=project, documents=documents, photos=photos)
    finally:
        await engine.dispose()


async def _findings(capsys):
    await diagnostic.report(categories=["unclassified_evidence"])
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


@pytest.mark.parametrize(
    "kind,label",
    [
        ("document", "deleted"),
        ("document_version", "deleted_version"),
        ("document_version", "deleted_parent_version"),
        ("photo", "deleted"),
        ("photo", "deleted_parent_version"),
    ],
)
async def test_so04_deleted_evidence_is_historical_not_active_review(evidence, capsys, kind, label):
    row = (
        evidence.photos[label]
        if kind == "photo"
        else evidence.documents[label].versions[0]
        if kind == "document_version"
        else evidence.documents[label]
    )
    findings = await _findings(capsys)
    finding = next(item for item in findings if item["evidence_id"] == str(row.id))
    assert finding["evidence_type"] == kind
    assert finding["disposition"] == "historical_only"


@pytest.mark.parametrize("label", ["retained_financial", "mixed_parent"])
async def test_so04_version_only_financial_restriction_is_reported(evidence, capsys, label):
    document = evidence.documents[label]
    findings = await _findings(capsys)
    version = next(item for item in findings if item["evidence_id"] == str(document.versions[0].id))
    assert version["evidence_type"] == "document_version"
    assert version["entity_id"] == str(document.id)
    assert version["project_id"] == str(evidence.project.id)
    assert version["disposition"] == "financial_restriction_review"
    if label == "mixed_parent":
        parent = next(item for item in findings if item["evidence_id"] == str(document.id))
        assert parent["disposition"] == "financial_restriction_review"


async def test_so04_deleted_financial_version_is_retained_in_history(evidence, capsys):
    version = evidence.documents["deleted_financial_version"].versions[0]
    findings = await _findings(capsys)
    finding = next(item for item in findings if item["evidence_id"] == str(version.id))
    assert finding["disposition"] == "historical_only"


async def test_so04_document_media_uses_parent_project_and_financial_restriction(evidence, capsys):
    findings = await _findings(capsys)
    for label in ("active", "retained_financial", "deleted_financial_version"):
        photo = evidence.photos[label]
        finding = next(item for item in findings if item["evidence_id"] == str(photo.id))
        assert finding["project_id"] == str(evidence.project.id)
        assert finding["disposition"] == (
            "manual_classification_review" if label == "active" else "financial_restriction_review"
        )


async def _frozen(evidence):
    state = {}
    async with AsyncSessionLocal() as session:
        for model, condition in (
            (Document, Document.id.in_([d.id for d in evidence.documents.values()])),
            (
                DocumentVersion,
                DocumentVersion.document_id.in_([d.id for d in evidence.documents.values()]),
            ),
            (Photo, Photo.id.in_([p.id for p in evidence.photos.values()])),
        ):
            state[model.__tablename__] = sorted(
                json.dumps(dict(row._mapping), sort_keys=True, default=str)
                for row in (
                    await session.execute(select(*model.__table__.columns).where(condition))
                )
            )
    return state


async def test_so04_supported_cli_is_sanitized_read_only_and_category_scoped(evidence):
    before = await _frozen(evidence)
    backend = Path(__file__).resolve().parents[1]
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(backend / "scripts/report_legacy_site_workflows.py"),
        "--category",
        "unclassified_evidence",
        cwd=backend,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    assert process.returncode == 0, stderr.decode()
    assert b"PRIVATE-SO04-" not in stdout + stderr
    findings = [json.loads(line) for line in stdout.splitlines()]
    assert findings
    fields = {
        "finding",
        "evidence_type",
        "evidence_id",
        "project_id",
        "entity_type",
        "entity_id",
        "created_at",
        "disposition",
    }
    assert all(
        set(item) == fields and item["finding"] == "unclassified_evidence" for item in findings
    )
    ids = [item["evidence_id"] for item in findings]
    assert str(evidence.documents["active"].id) in ids
    assert str(evidence.documents["retained_unclassified"].versions[0].id) in ids
    assert str(evidence.documents["operational"].id) not in ids
    assert str(evidence.photos["operational"].id) not in ids
    assert findings == sorted(
        findings, key=lambda item: (item["evidence_type"], item["evidence_id"])
    )
    assert await _frozen(evidence) == before


async def test_so04_selected_query_runs_in_bounded_read_only_snapshot(
    evidence, monkeypatch, capsys
):
    observed = []

    @asynccontextmanager
    async def checked_session():
        async with AsyncSessionLocal() as session:
            stream = session.stream

            async def checked_stream(query):
                observed.append(
                    {
                        setting: await session.scalar(text(f"SHOW {setting}"))
                        for setting in (
                            "transaction_read_only",
                            "transaction_isolation",
                            "statement_timeout",
                        )
                    }
                )
                return await stream(query)

            monkeypatch.setattr(session, "stream", checked_stream)
            yield session

    monkeypatch.setattr(diagnostic, "AsyncSessionLocal", checked_session)
    await _findings(capsys)
    assert observed == [
        {
            "transaction_read_only": "on",
            "transaction_isolation": "repeatable read",
            "statement_timeout": "30s",
        }
    ]


@pytest.mark.parametrize("classification", ["unclassified", "financial"])
@pytest.mark.parametrize("deleted", [False, True])
def test_so04_all_retained_versions_restrict_effective_parent(classification, deleted):
    document = Document(
        classification="operational",
        versions=[
            DocumentVersion(
                classification=classification,
                status="superseded",
                deleted_at=utc_now() if deleted else None,
            ),
            DocumentVersion(classification="operational", status="active"),
        ],
    )
    assert effective_document_classification(document) == classification
    assert document.classification == "operational"


@pytest.mark.parametrize("kind", ["documents", "photos"])
@pytest.mark.parametrize(
    "invalid", ["reason", "classification", "expected_classification", "expected_updated_at"]
)
async def test_so04_existing_review_payload_fails_closed_without_content_review(
    cfg14_evidence, kind, invalid
):
    credentials, _, documents, photos, _ = cfg14_evidence
    row = (documents if kind == "documents" else photos)["default"]
    payload = {
        "classification": "operational",
        "expected_classification": "unclassified",
        "expected_updated_at": row.updated_at.isoformat(),
        "reason": "Synthetic malformed request; no content approval.",
    }
    payload[invalid] = "   " if invalid == "reason" else "invalid"
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials["reviewer"])
        response = await client.patch(
            f"/api/v1/{kind}/{row.id}/classification",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 422, response.text


@pytest.mark.parametrize("kind", ["documents", "photos"])
@pytest.mark.parametrize("state", ["disabled", "deleted", "technical", "demoted"])
async def test_so04_review_rechecks_current_actor_after_sign_in(cfg14_evidence, kind, state):
    credentials, actors, documents, photos, _ = cfg14_evidence
    row = (documents if kind == "documents" else photos)["default"]
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials["reviewer"])
        async with AsyncSessionLocal.begin() as session:
            actor = await session.get(User, actors["reviewer"].id)
            if state == "disabled":
                actor.is_active = False
            elif state == "deleted":
                actor.deleted_at = utc_now()
            else:
                actor.role = "super_admin" if state == "technical" else "mep_project_manager"
        response = await client.patch(
            f"/api/v1/{kind}/{row.id}/classification",
            json={
                "classification": "operational",
                "expected_classification": row.classification,
                "expected_updated_at": row.updated_at.isoformat(),
                "reason": "Synthetic rejection after actor eligibility changed.",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == (404 if state == "demoted" else 401), response.text
        assert response.json()["error_code"] == (
            "DOCUMENT_NOT_FOUND" if state == "demoted" else "INVALID_TOKEN"
        )


@pytest.mark.parametrize("kind", ["documents", "photos"])
async def test_so04_review_requires_current_classification(cfg14_evidence, kind):
    credentials, _, documents, photos, _ = cfg14_evidence
    row = (documents if kind == "documents" else photos)["default"]
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials["reviewer"])
        response = await client.patch(
            f"/api/v1/{kind}/{row.id}/classification",
            json={
                "classification": "operational",
                "expected_classification": "operational",
                "expected_updated_at": row.updated_at.isoformat(),
                "reason": "Synthetic stale classification; unchanged current timestamp.",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 409, response.text
        assert response.json()["error_code"] == "EVIDENCE_CLASSIFICATION_CONFLICT"


async def test_so04_version_history_requires_classification_and_project_access(cfg14_evidence):
    credentials, _, documents, _, _ = cfg14_evidence
    async with create_test_client() as client:
        for actor in ("reader", "financial_reader"):
            token = await login_for_token(client, *credentials[actor])
            headers = {"Authorization": f"Bearer {token}"}
            for label in ("retained_unclassified", "retained_financial", "foreign"):
                response = await client.get(
                    f"/api/v1/documents/{documents[label].id}/versions", headers=headers
                )
                allowed = actor == "financial_reader" and label != "foreign"
                assert response.status_code == (200 if allowed else 404), response.text
                if allowed:
                    assert response.headers["Cache-Control"] == "no-store"
                    assert {item["id"] for item in response.json()} == {
                        str(v.id) for v in documents[label].versions
                    }
                else:
                    assert all(str(v.id) not in response.text for v in documents[label].versions)
                    assert "synthetic-cfg14" not in response.text


async def test_so04_version_only_unclassified_is_not_cleared_by_repeating_parent_class(
    cfg14_evidence,
):
    credentials, _, documents, _, _ = cfg14_evidence
    document = documents["retained_unclassified"]
    async with create_test_client() as client:
        token = await login_for_token(client, *credentials["reviewer"])
        response = await client.patch(
            f"/api/v1/documents/{document.id}/classification",
            json={
                "classification": "operational",
                "expected_classification": "operational",
                "expected_updated_at": document.updated_at.isoformat(),
                "reason": "Synthetic unchanged-parent rejection; no content approval.",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 409, response.text
        assert response.json()["error_code"] == "EVIDENCE_CLASSIFICATION_ALREADY_REVIEWED"


def test_so04_production_acknowledgement_and_so03_categories_preserved(monkeypatch):
    assert {name for name, _ in diagnostic.REPORT_QUERIES} == {
        "legacy_material_request",
        "incomplete_material_valuation",
        "current_material_stock_activity",
        "legacy_site_attendance",
        "historical_attendance_eligibility",
        "locked_site_attendance",
        "unclassified_evidence",
    }
    monkeypatch.setattr(
        sys, "argv", ["report_legacy_site_workflows.py", "--category", "unclassified_evidence"]
    )
    monkeypatch.setattr(diagnostic, "get_settings", lambda: SimpleNamespace(app_env="production"))
    with pytest.raises(SystemExit) as denied:
        diagnostic.main()
    assert denied.value.code == 2
