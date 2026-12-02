"""Synthetic archive corpus. No test communicates with a SharePoint tenant."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from alembic.script import ScriptDirectory
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import ValidationError
from sqlalchemy import select, text

from app.database import AsyncSessionLocal, engine
from app.models.activity_log import ActivityLog
from app.models.document import Document, DocumentVersion
from app.models.document_archive import DocumentArchive, DocumentArchiveEvent
from app.models.inventory import MaterialRequest
from app.models.project import Project
from app.services.document_archive import (
    REFERENCE_REGISTRY_SHA256,
    ArchiveApproval,
    ArchiveError,
    ArchiveHoldRegister,
    ArchiveOperator,
    ArchivePolicy,
    age_cutoff,
    archive_digest,
    authorize_archive_plan,
)
from app.services.sharepoint_graph import GraphArchiveError, GraphItem, SharePointDestination
from app.services.storage_service import CONTENT_CHUNK_SIZE
from scripts.document_archive import _open_spool, _private_output, main, read_archive_input
from tests.test_daily_reports import skip_if_database_unavailable

NOW = datetime(2028, 2, 29, 12, tzinfo=UTC)
ORIGINAL = datetime(2025, 2, 27, 12, tzinfo=UTC)
SCHEMA_HEAD = ScriptDirectory(
    str(Path(__file__).resolve().parents[1] / "alembic")
).get_current_head()
PDF = b"%PDF-1.4\n%%EOF\n"
DESTINATION = SharePointDestination(
    str(UUID(int=7)),
    "example.sharepoint.com,sites,records",
    "fixture-list",
    "fixture-drive",
    "fixture-folder",
    "archive",
)


class FakeResponse(BytesIO):
    def __init__(self, source: bytes, etag: str) -> None:
        super().__init__(source)
        self.headers = {"Content-Type": "application/pdf", "ETag": f'"{etag}"'}
        self.released = False

    def read(self, size: int | None = -1) -> bytes:
        assert size is not None and 0 < size <= CONTENT_CHUNK_SIZE
        return super().read(size)

    def release_conn(self) -> None:
        self.released = True


class FakeMinio:
    def __init__(self, payload: bytes = PDF) -> None:
        self.payload = payload
        self.source_read_count = 0
        self.etag = "retained-source"
        self.last_response: FakeResponse | None = None

    def stat_object(self, bucket: str, key: str):
        assert bucket == "garrison-restore-test-archive"
        assert key.startswith("documents/")
        return SimpleNamespace(
            size=len(self.payload), content_type="application/pdf", etag=self.etag, version_id=None
        )

    def get_object(self, bucket: str, key: str, **kwargs):
        assert kwargs == {"version_id": None, "request_headers": {"If-Match": f'"{self.etag}"'}}
        self.stat_object(bucket, key)
        self.source_read_count += 1
        self.last_response = FakeResponse(self.payload, self.etag)
        return self.last_response


class FakeGraph:
    destination = DESTINATION

    def __init__(self) -> None:
        self.item: GraphItem | None = None
        self.content: bytes | None = None
        self.uploads = 0
        self.readbacks = 0
        self.lose_response = False

    def lookup_by_name(self, name: str) -> GraphItem | None:
        if self.item is not None:
            assert name == self.item.name
        return self.item

    def upload_verified(self, name, source, *, size, sha256, mime_type):
        assert self.item is None
        self.uploads += 1
        self.item = GraphItem(
            f"item-{uuid4().hex}",
            name,
            DESTINATION.root_item_id,
            DESTINATION.drive_id,
            "fixture-etag",
            size,
            mime_type,
        )
        self.content = source.read(size + 1)
        if self.lose_response:
            raise GraphArchiveError("GRAPH_TEMPORARILY_UNAVAILABLE")
        return self.read_verified(self.item, None, size=size, sha256=sha256, mime_type=mime_type)

    def read_verified(self, item, output, *, size, sha256, mime_type):
        self.readbacks += 1
        assert self.item == item
        if not (
            self.content
            and len(self.content) == size
            and sha256 == hashlib.sha256(self.content).hexdigest()
            and mime_type == "application/pdf"
        ):
            raise GraphArchiveError("GRAPH_CONTENT_MISMATCH")
        if output is not None:
            output.write(self.content)
        return item


def fixture_policy(project_id: UUID | None = None, **kwargs):
    holds = ArchiveHoldRegister(
        project_id=project_id or uuid4(),
        held_document_ids=(),
        held_version_ids=(),
        project_on_hold=False,
        complete=True,
        expires_at_utc=NOW + timedelta(days=2),
    )
    fields = {
        "policy_id": "synthetic",
        "revision": "r1",
        "source_environment": "test",
        "source_bucket": "garrison-restore-test-archive",
        "source_namespace": "documents/",
        "source_release_sha": "f" * 40,
        "source_schema_head": SCHEMA_HEAD,
        "destination": DESTINATION,
        "project_id": holds.project_id,
        "allowed_document_types": ("wir",),
        "available_destination_bytes": 1024**3,
        "minimum_spool_free_bytes": 1,
        "operator": "fixture-operator",
        "operator_uid": 12345,
        "approver": "fixture-approver",
        "approval_ref": "approved-test",
        "hold_register_sha256": archive_digest(holds),
        "reference_registry_sha256": REFERENCE_REGISTRY_SHA256,
        "effective_from_utc": NOW - timedelta(days=3),
        "expires_at_utc": NOW + timedelta(days=2),
    }
    fields.update(kwargs)
    return ArchivePolicy.model_validate(fields), holds


@pytest.fixture
async def archive_fixture(tmp_path):
    await engine.dispose()
    await skip_if_database_unavailable()
    try:
        async with AsyncSessionLocal() as session, session.begin():
            version_num = await session.scalar(text("select version_num from alembic_version"))
            assert version_num == SCHEMA_HEAD
            project = Project(
                id=uuid4(),
                name="Archive fixture",
                code=f"ARC-{uuid4().hex[:10]}",
                status="active",
                target_end_date=date(2030, 1, 1),
                scope_of_work="synthetic",
            )
            session.add(project)
            await session.flush()
            document = Document(
                id=uuid4(),
                title="Synthetic WIR",
                document_type="wir",
                status="active",
                project_id=project.id,
                classification="operational",
                active_version=2,
                metadata_json={},
            )
            session.add(document)
            await session.flush()
            version = version_fixture(document.id, 1)
            active = version_fixture(document.id, 2)
            active.status = "active"
            session.add_all((version, active))
        policy, holds = fixture_policy(project.id)
        graph = FakeGraph()
        minio = FakeMinio()
        operator = ArchiveOperator(
            AsyncSessionLocal, minio, policy, holds, tmp_path, clock=lambda: NOW
        )
        yield SimpleNamespace(
            operator=operator,
            graph=graph,
            minio=minio,
            document_id=document.id,
            version_id=version.id,
            project_id=project.id,
            policy=policy,
            holds=holds,
            approval_key=Ed25519PrivateKey.generate(),
            receipt_key=Ed25519PrivateKey.generate(),
        )
    finally:
        await engine.dispose()


def version_fixture(document_id: UUID, number: int) -> DocumentVersion:
    return DocumentVersion(
        id=uuid4(),
        document_id=document_id,
        version=number,
        status="superseded",
        classification="operational",
        storage_path=f"documents/{document_id}/v{number}/{uuid4().hex}.pdf",
        original_name="sample.pdf",
        mime_type="application/pdf",
        size_bytes=len(PDF),
        created_at=ORIGINAL,
        approved_at=ORIGINAL,
        updated_at=ORIGINAL,
    )


def approval_for(fixture, plan, *, retrieve: bool = False):
    approval = ArchiveApproval(
        purpose="retrieve" if retrieve else "copy",
        plan_sha256=archive_digest(plan),
        policy_sha256=archive_digest(fixture.policy),
        operator=fixture.policy.operator,
        approver=fixture.policy.approver,
        approval_id="fixture-authorization",
        issued_at_utc=NOW,
        expires_at_utc=NOW + timedelta(minutes=45),
        version_id=plan.entries[0].version_id if retrieve else None,
        recipient="records-team" if retrieve else None,
        signature="0" * 128,
    )
    data = json.dumps(
        approval.model_dump(mode="json", exclude={"signature"}),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode()
    return approval.model_copy(update={"signature": fixture.approval_key.sign(data).hex()})


async def copy(fixture, plan, approval, *, reconcile=False):
    return await fixture.operator.copy_version(
        fixture.graph,
        plan,
        plan.entries[0],
        approval,
        fixture.approval_key.public_key(),
        fixture.receipt_key,
        reconcile=reconcile,
    )


def test_leap_cutoff_and_strict_policy_envelope() -> None:
    assert age_cutoff(NOW) == datetime(2027, 2, 28, 12, tzinfo=UTC)
    with pytest.raises(ArchiveError, match="ARCHIVE_POLICY_REQUIRED"):
        age_cutoff(NOW.replace(tzinfo=None))
    for override in (
        {"max_batch_files": 26},
        {"max_batch_files": "25"},
        {"max_batch_bytes": 1024**3 + 1},
        {"minimum_age_months": 11},
        {"approver": "FIXTURE-OPERATOR"},
        {"allowed_document_types": ("*",)},
        {"allowed_document_types": ("quotation",)},
        {"unexpected": True},
    ):
        with pytest.raises(ValidationError):
            fixture_policy(**override)


def test_private_config_atomic_output_and_commands_fail_closed(tmp_path, capsys) -> None:
    path = tmp_path.resolve()
    path.chmod(0o700)
    data, _ = fixture_policy()
    policy_file = path / "policy.json"
    policy_file.write_text(data.model_dump_json())
    policy_file.chmod(0o600)
    assert read_archive_input(policy_file, ArchivePolicy, owner_uid=os.getuid()) == data
    policy_file.chmod(0o644)
    with pytest.raises(ArchiveError, match="ARCHIVE_POLICY_REQUIRED"):
        read_archive_input(policy_file, ArchivePolicy, owner_uid=os.getuid())
    link = path / "link.json"
    link.symlink_to(policy_file)
    with pytest.raises(ArchiveError, match="ARCHIVE_POLICY_REQUIRED"):
        read_archive_input(link, ArchivePolicy, owner_uid=os.getuid())
    with _open_spool(path, os.getuid()) as directory:
        with _private_output(directory, "manifest.json") as handler:
            handler.write(b"initial")
        with pytest.raises(FileExistsError), _private_output(directory, "manifest.json") as handler:
            handler.write(b"try-overwrite")
    assert (path / "manifest.json").read_bytes() == b"initial"
    assert (path / "manifest.json").stat().st_mode & 0o777 == 0o600
    assert main(["inventory"]) == 1
    assert "ARCHIVE_POLICY_REQUIRED" in capsys.readouterr().err
    for name in ("reclaim-plan", "reclaim", "rehydrate"):
        assert main([name]) == 1
        assert "ARCHIVE_RECLAIM_NOT_AUTHORIZED" in capsys.readouterr().err


async def test_inventory_matches_reference_gate_and_bounded_cursor(archive_fixture) -> None:
    fixture = archive_fixture
    async with AsyncSessionLocal() as session, session.begin():
        versions = [version_fixture(fixture.document_id, number) for number in range(3, 108)]
        versions[0].updated_at = age_cutoff(NOW)
        versions[1].status = "rejected"
        versions[2].deleted_at = NOW
        session.add_all(versions)
    inventory = await fixture.operator.inventory(NOW)
    assert inventory.counts == {
        "eligible": 103,
        "active_or_not_superseded": 2,
        "minimum_age": 1,
        "deleted": 1,
    }
    assert len(inventory.candidates) == 25
    assert inventory.bytes_by_reason["eligible"] == 103 * len(PDF)
    assert fixture.minio.source_read_count == 0
    assert fixture.graph.uploads == 0

    async with AsyncSessionLocal() as session, session.begin():
        session.add(
            MaterialRequest(
                request_number=f"ARC-{uuid4().hex[:12]}",
                project_id=fixture.project_id,
                draft_payload={"supporting_document_ids": [str(fixture.document_id)]},
            )
        )
    inventory = await fixture.operator.inventory(NOW)
    assert inventory.counts["referenced_or_shared_key"] == 104
    assert not inventory.candidates


async def test_verified_copy_retry_and_exact_retrieval(archive_fixture) -> None:
    fixture = archive_fixture
    plan = await fixture.operator.plan(NOW)
    approval = approval_for(fixture, plan)
    assert await copy(fixture, plan, approval) == "verified_copy"
    assert await copy(fixture, plan, approval) == "already_verified"
    assert fixture.graph.uploads == 1
    assert fixture.graph.readbacks == 2
    assert fixture.minio.payload == PDF
    assert fixture.minio.last_response.closed and fixture.minio.last_response.released

    out = BytesIO()
    with pytest.raises(ArchiveError, match="ARCHIVE_POLICY_REQUIRED"):
        await fixture.operator.retrieve_version(
            fixture.graph,
            plan,
            plan.entries[0],
            approval,
            fixture.approval_key.public_key(),
            fixture.receipt_key,
            out,
        )
    retrieve_plan = await fixture.operator.plan_retrieval(NOW, fixture.version_id)
    retrieve_approval = approval_for(fixture, retrieve_plan, retrieve=True)
    with pytest.raises(ArchiveError, match="ARCHIVE_VERIFICATION_FAILED"):
        await fixture.operator.retrieve_version(
            fixture.graph,
            retrieve_plan,
            retrieve_plan.entries[0],
            retrieve_approval,
            fixture.approval_key.public_key(),
            Ed25519PrivateKey.generate(),
            out,
        )
    assert fixture.graph.readbacks == 2
    await fixture.operator.retrieve_version(
        fixture.graph,
        retrieve_plan,
        retrieve_plan.entries[0],
        retrieve_approval,
        fixture.approval_key.public_key(),
        fixture.receipt_key,
        out,
    )
    assert out.getvalue() == PDF
    async with AsyncSessionLocal() as session:
        row = await session.get(DocumentArchive, fixture.version_id)
        assert row is not None
        assert row.state == "verified_copy"
        assert row.source_sha256 == hashlib.sha256(PDF).hexdigest() == row.remote_sha256
        assert row.claim_id is None
        events = list(
            await session.scalars(
                select(DocumentArchiveEvent).where(
                    DocumentArchiveEvent.document_version_id == fixture.version_id
                )
            )
        )
        assert {event.event_type for event in events} == {
            "documents.archive.copied",
            "documents.archive.verified",
            "documents.archive.retrieved",
        }
        for event in events:
            assert event.receipt["evidence"]["verified_operator"] == fixture.policy.operator
            expected = json.dumps(
                event.receipt["evidence"], sort_keys=True, separators=(",", ":"), ensure_ascii=True
            ).encode()
            fixture.receipt_key.public_key().verify(
                bytes.fromhex(event.receipt["signature"]), expected
            )
        logs = list(
            await session.scalars(
                select(ActivityLog).where(ActivityLog.entity_id == fixture.version_id)
            )
        )
        assert len(logs) == 3
        assert all(row.source_key not in repr(log.context_payload) for log in logs)
        remote_item_id = row.remote_item_id
        assert remote_item_id is not None
        assert all(remote_item_id not in repr(log.context_payload) for log in logs)


async def test_source_change_and_known_hold_deny_before_graph(archive_fixture) -> None:
    fixture = archive_fixture
    plan = await fixture.operator.plan(NOW)
    approval = approval_for(fixture, plan)
    fixture.minio.etag = "changed-source"
    with pytest.raises(ArchiveError, match="ARCHIVE_SOURCE_CHANGED"):
        await copy(fixture, plan, approval)
    assert fixture.minio.source_read_count == fixture.graph.uploads == 0

    holds = fixture.holds.model_copy(update={"held_version_ids": (fixture.version_id,)})
    fixture.operator.holds = holds
    fixture.operator.policy = fixture.policy.model_copy(
        update={"hold_register_sha256": archive_digest(holds)}
    )
    inventory = await fixture.operator.inventory(NOW)
    assert inventory.counts == {"hold": 1, "active_or_not_superseded": 1}
    assert not inventory.candidates


async def test_signed_plan_rejects_tamper_and_expiry_before_source_read(archive_fixture) -> None:
    fixture = archive_fixture
    plan = await fixture.operator.plan(NOW)
    approval = approval_for(fixture, plan)
    for invalid in (
        approval.model_copy(update={"approval_id": "unsigned-replacement"}),
        approval.model_copy(update={"approver": approval.operator}),
    ):
        with pytest.raises(ArchiveError, match="ARCHIVE_POLICY_REQUIRED"):
            await copy(fixture, plan, invalid)
    with pytest.raises(ArchiveError, match="ARCHIVE_POLICY_REQUIRED"):
        authorize_archive_plan(
            fixture.policy,
            fixture.holds,
            plan,
            approval,
            fixture.approval_key.public_key(),
            now=approval.expires_at_utc,
        )
    assert fixture.graph.uploads == fixture.minio.source_read_count == 0


async def test_lost_copy_result_is_reconciled_without_overwrite(archive_fixture) -> None:
    fixture = archive_fixture
    plan = await fixture.operator.plan(NOW)
    approval = approval_for(fixture, plan)
    fixture.graph.lose_response = True
    with pytest.raises(ArchiveError, match="GRAPH_TEMPORARILY_UNAVAILABLE"):
        await copy(fixture, plan, approval)
    async with AsyncSessionLocal() as session:
        row = await session.get(DocumentArchive, fixture.version_id)
        assert row is not None
        assert row.state == "copy_failed" and row.claim_id is None

    fixture.graph.lose_response = False
    fixture.graph.content = PDF[:-1] + b"x"
    with pytest.raises(ArchiveError, match="GRAPH_CONTENT_MISMATCH"):
        await copy(fixture, plan, approval, reconcile=True)
    fixture.graph.content = PDF
    assert await copy(fixture, plan, approval, reconcile=True) == "reconciled"
    assert fixture.graph.uploads == 1
    assert fixture.minio.payload == PDF


async def test_concurrent_operators_serialize_claims_and_only_new_claim_finishes(
    archive_fixture,
) -> None:
    fixture = archive_fixture
    plan = await fixture.operator.plan(NOW)
    item = plan.entries[0]
    claims = await asyncio.gather(
        fixture.operator._claim(plan, item),
        fixture.operator._claim(plan, item),
        return_exceptions=True,
    )
    assert sum(isinstance(value, UUID) for value in claims) == 1
    claim = next(value for value in claims if isinstance(value, UUID))
    assert any(
        isinstance(value, ArchiveError) and value.code == "ARCHIVE_CLAIM_UNAVAILABLE"
        for value in claims
    )
    async with AsyncSessionLocal() as session, session.begin():
        row = await session.get(DocumentArchive, fixture.version_id)
        assert row is not None
        row.claim_expires_at = NOW - timedelta(seconds=1)
    replacement = await fixture.operator._claim(plan, item)
    assert isinstance(replacement, UUID) and replacement != claim
    await fixture.operator._record_failure(
        item, approval_for(fixture, plan), fixture.receipt_key, claim, "lost-claim"
    )
    async with AsyncSessionLocal() as session:
        row = await session.get(DocumentArchive, fixture.version_id)
        assert row is not None
        assert row.state == "copying" and row.claim_id == replacement


async def test_event_commit_failure_preserves_verified_remote_for_retry(
    archive_fixture,
    monkeypatch,
) -> None:
    fixture = archive_fixture
    plan = await fixture.operator.plan(NOW)
    approval = approval_for(fixture, plan)
    commit_verified = fixture.operator._commit_verified

    async def fail(*args, **kwargs):
        raise RuntimeError("private provider response")

    monkeypatch.setattr(fixture.operator, "_commit_verified", fail)
    with pytest.raises(ArchiveError, match="^ARCHIVE_VERIFICATION_FAILED$"):
        await copy(fixture, plan, approval)
    assert fixture.graph.content == fixture.minio.payload == PDF
    monkeypatch.setattr(fixture.operator, "_commit_verified", commit_verified)
    assert await copy(fixture, plan, approval, reconcile=True) == "reconciled"
    assert fixture.graph.uploads == 1


async def test_change_in_reference_closure_blocks_copy_finalization(
    archive_fixture,
    monkeypatch,
) -> None:
    fixture = archive_fixture
    plan = await fixture.operator.plan(NOW)
    approval = approval_for(fixture, plan)
    check_source = fixture.operator._check_source

    async def add_reference(item):
        await check_source(item)
        if fixture.graph.uploads:
            async with AsyncSessionLocal() as session, session.begin():
                session.add(
                    MaterialRequest(
                        request_number=f"ARC-{uuid4().hex[:12]}",
                        project_id=fixture.project_id,
                        draft_payload={"supporting_document_ids": [str(fixture.document_id)]},
                    )
                )

    monkeypatch.setattr(fixture.operator, "_check_source", add_reference)
    with pytest.raises(ArchiveError, match="ARCHIVE_SOURCE_CHANGED"):
        await copy(fixture, plan, approval)
    async with AsyncSessionLocal() as session:
        row = await session.get(DocumentArchive, fixture.version_id)
        assert row is not None
        assert row.state == "copy_failed"
        assert row.verified_at is None
    assert fixture.minio.payload == PDF
