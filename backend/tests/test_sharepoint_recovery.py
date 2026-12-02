from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import BinaryIO, Self
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.services.sharepoint_graph import RECOVERY_ATTEMPTS_FOLDER, GraphArchiveError, GraphItem
from scripts import (
    backup_set,
    backup_set_storage,
    health_monitor,
    recovery_operation,
    sharepoint_recovery_store,
)
from scripts.backup_set_archive import ColdVersion, checked_stage, write_stage_marker
from scripts.backup_set_contract import (
    BackupSetError,
    RecoveryPolicy,
    SharePointRecoveryDestinationIdentity,
    canonical_bytes,
)
from tests.test_authenticated_backup_set import KEY_ID, TEST_KEY
from tests.test_authenticated_backup_set import recovery as recovery
from tests.test_authenticated_backup_set import scheduled_attempt as scheduled_attempt


class FakeGraph:
    def __init__(self) -> None:
        self.items: dict[tuple[str, str], bytes] = {}
        self.uploads: list[str] = []
        self.interrupt_name: str | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        pass

    def check_destination(self) -> None:
        pass

    def lookup_by_name(self, name: str, *, set_id: str) -> GraphItem | None:
        value = self.items.get((set_id, name))
        if value is None:
            return None
        return GraphItem(name, name, set_id, "fixture", "etag", len(value), "", set_id)

    def upload_verified(
        self,
        name: str,
        source: BinaryIO,
        *,
        size: int,
        sha256: str,
        set_id: str,
        expires_at: float | None = None,
    ) -> None:
        if name == self.interrupt_name:
            raise GraphArchiveError("GRAPH_UNAVAILABLE")
        data = source.read()
        assert len(data) == size and hashlib.sha256(data).hexdigest() == sha256
        if (set_id, name) in self.items:
            assert self.items[set_id, name] == data
            return
        self.items[set_id, name] = data
        self.uploads.append(name)

    def read_content(self, item: GraphItem, target: BinaryIO | None, *, limit: int) -> str:
        assert item.set_id is not None
        value = self.items[item.set_id, item.name]
        if len(value) > limit:
            raise BackupSetError("Synthetic remote read exceeds its limit.")
        if target is not None:
            target.write(value)
        return hashlib.sha256(value).hexdigest()

    def read_verified(self, item: GraphItem, target: BinaryIO, *, size: int, sha256: str) -> None:
        if item.size != size or self.read_content(item, target, limit=size) != sha256:
            raise BackupSetError("Synthetic remote integrity check failed.")

    def list_sets(self) -> tuple[str, ...]:
        return tuple(sorted({set_id for set_id, _ in self.items}))

    def latest_recovery_attempt(self) -> GraphItem | None:
        names = [name for set_id, name in self.items if set_id == RECOVERY_ATTEMPTS_FOLDER]
        return self.lookup_by_name(max(names), set_id=RECOVERY_ATTEMPTS_FOLDER) if names else None


def sharepoint_destination() -> SharePointRecoveryDestinationIdentity:
    return SharePointRecoveryDestinationIdentity(
        transport="sharepoint",
        tenant_id="12345678-1234-4234-8234-1234567890ab",
        site_id="fixture.sharepoint.com,collection,web",
        list_id="fixture-recovery-list",
        drive_id="fixture-recovery-drive",
        root_item_id="fixture-recovery-root",
        prefix="fixture",
    )


def sharepoint_policy(
    base: RecoveryPolicy, *, single_operator: bool = False
) -> tuple[RecoveryPolicy, str]:
    data = base.model_dump(mode="json")
    data["destination_identity"] = sharepoint_destination().model_dump(mode="json")
    if single_operator:
        data.update(
            custody_mode="single_operator", key_custodians=[base.operator], substitute_operator=None
        )
    policy = RecoveryPolicy.model_validate(data)
    return policy, hashlib.sha256(canonical_bytes(policy)).hexdigest()


@pytest.mark.parametrize("single_operator", [False, True])
def test_sharepoint_publication_and_fetch_reject_partial_and_tampered_sets(
    recovery, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, single_operator: bool
) -> None:
    directory, manifest, (base, _), _, key_file = recovery
    policy, digest = sharepoint_policy(base, single_operator=single_operator)
    fields = json.loads(canonical_bytes(policy))
    if single_operator:
        assert fields["custody_mode"] == "single_operator"
        assert fields["key_custodians"] == [fields["operator"]]
        assert "substitute_operator" not in fields
    else:
        assert "custody_mode" not in fields
        assert fields["substitute_operator"] == base.substitute_operator
    manifest = manifest.model_copy(update={"policy_sha256": digest})
    backup_set.write_authenticated_manifest(directory, manifest, TEST_KEY, KEY_ID)
    cloud = FakeGraph()
    monkeypatch.setattr(
        sharepoint_recovery_store, "configured_recovery_client", lambda *args, **kwargs: cloud
    )
    publication = tmp_path / "receipt.json"
    set_id = manifest.backup_set_id
    cloud.interrupt_name = manifest.application_dump.file
    with pytest.raises(GraphArchiveError):
        backup_set.publish(directory, (policy, digest), publication)
    assert not publication.exists()
    assert (set_id, "complete.json") not in cloud.items
    with pytest.raises(BackupSetError, match="no complete receipt"):
        backup_set.fetch(set_id, (policy, digest), tmp_path / "partial")

    cloud.interrupt_name = None
    backup_set.publish(directory, (policy, digest), publication)
    assert cloud.uploads[-1] == "complete.json"
    assert len(cloud.uploads) == len(set(cloud.uploads))
    writes = list(cloud.uploads)
    backup_set.publish(directory, (policy, digest), tmp_path / "retry.json")
    assert cloud.uploads == writes

    policy_path = tmp_path / "sharepoint-policy.json"
    policy_path.write_bytes(canonical_bytes(policy))
    receipt = backup_set_storage.read_latest_publication(
        policy_path,
        key_file=key_file,
        key_id=KEY_ID,
        expected_policy_sha256=digest,
    )
    assert receipt.destination_identity == sharepoint_destination()
    assert receipt.backup_set_id == set_id
    if single_operator:
        output = tmp_path / "catalog.json"
        recovery_operation.refresh_catalog(policy_path, output)
        points = recovery_operation.RecoveryCatalog.model_validate_json(output.read_bytes()).points
        assert [(point.backup_set_id, point.manifest_sha256) for point in points] == [
            (set_id, receipt.manifest_sha256)
        ]
        with pytest.raises(BackupSetError, match="differs from the confirmation"):
            backup_set.fetch(
                set_id,
                (policy, digest),
                tmp_path / "unconfirmed",
                expected_manifest_sha256="f" * 64,
            )
        assert not (tmp_path / "unconfirmed").exists()
        saved = cloud.items[set_id, "complete.json"]
        cloud.items[set_id, "complete.json"] = b'{"signature": "invalid"}'
        recovery_operation.refresh_catalog(policy_path, output)
        catalog = recovery_operation.RecoveryCatalog.model_validate_json(output.read_bytes())
        assert catalog.points == []
        cloud.items[set_id, "complete.json"] = saved
    scheduled_attempt = Mock(side_effect=AssertionError("manual backup has no scheduler"))
    monkeypatch.setattr(backup_set_storage, "read_latest_scheduled_attempt", scheduled_attempt)
    profile = health_monitor.BackupCheck(
        check_id="recovery",
        policy_file=policy_path,
        key_file=key_file,
        key_id=KEY_ID,
        policy_revision=policy.revision,
        policy_sha256=digest,
        configuration_sha256=manifest.configuration_sha256,
        rpo_minutes=policy.rpo_minutes,
        alert_margin_minutes=1,
    )
    status = health_monitor.check_backup(
        profile, "test", datetime.now(UTC), 60, source_sha=manifest.source_sha
    )
    assert status.ok and status.attempt_completed_at is None
    scheduled_attempt.assert_not_called()
    retrieved = tmp_path / "retrieved"
    backup_set.fetch(set_id, (policy, digest), retrieved)
    assert backup_set.load_verified_manifest(retrieved, policy=(policy, digest)) == manifest
    assert {
        name: (retrieved / name).read_bytes() for name in retrieved.iterdir() if name.is_file()
    } == {name: (directory / name).read_bytes() for name in retrieved.iterdir()}

    cloud.items[set_id, manifest.application_dump.file] = b"tampered"
    bad = tmp_path / "tampered"
    with pytest.raises(BackupSetError, match="integrity"):
        backup_set.fetch(set_id, (policy, digest), bad)
    assert not bad.exists()


def test_sharepoint_policy_requires_authenticated_independent_recovery(recovery) -> None:
    _, _, (base, _), _, _ = recovery
    policy, digest = sharepoint_policy(base)
    with pytest.raises(ValueError, match="independent D-29"):
        RecoveryPolicy.model_validate(
            {
                **policy.model_dump(mode="json"),
                "decision_id": "SAME-HOST-LOCAL-BACKUP",
                "failure_domains": {"source": "same", "destination": "same"},
            }
        )
    with pytest.raises(BackupSetError, match="authenticated format-2"):
        backup_set.decode_manifest(
            b'{"format_version":1}', None, policy=(policy, digest), require_authenticated=False
        )
    assert "Unit=backup-set.service\n" in backup_set.render_timer(policy)


@pytest.mark.parametrize(
    "changes",
    [
        {"custody_mode": None},
        {"substitute_operator": "Different Operator"},
        {"key_custodians": ["Different Custodian"]},
        {"key_custodians": ["Fixture Operator", "Different Custodian"]},
        {
            "decision_id": "SAME-HOST-LOCAL-BACKUP",
            "failure_domains": {"source": "same", "destination": "same"},
        },
    ],
)
def test_single_operator_custody_requires_an_explicit_consistent_sharepoint_policy(
    recovery, changes: dict[str, object]
) -> None:
    _, _, (base, _), _, _ = recovery
    policy, _ = sharepoint_policy(base, single_operator=True)
    with pytest.raises(ValueError, match="Single-operator custody|distinct substitute"):
        RecoveryPolicy.model_validate({**policy.model_dump(mode="json"), **changes})


def test_s3_policy_requires_multiple_custodians_with_or_without_sharepoint_option(recovery) -> None:
    _, _, (base, _), _, _ = recovery
    data = base.model_dump(mode="json")
    assert "custody_mode" not in data
    data.update(key_custodians=[base.operator], substitute_operator=None)
    with pytest.raises(ValueError, match="distinct substitute"):
        RecoveryPolicy.model_validate(data)
    with pytest.raises(ValueError, match="independent SharePoint policy"):
        RecoveryPolicy.model_validate({**data, "custody_mode": "single_operator"})


def test_sharepoint_schedule_status_is_create_only_and_authenticated(
    recovery,
    scheduled_attempt: tuple[Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    directory, manifest, (base, _), _, key_file = recovery
    policy, digest = sharepoint_policy(base)
    policy_path = tmp_path / "sharepoint-policy.json"
    policy_path.write_bytes(canonical_bytes(policy))
    manifest = manifest.model_copy(update={"policy_sha256": digest})
    backup_set.write_authenticated_manifest(directory, manifest, TEST_KEY, KEY_ID)
    cloud = FakeGraph()
    monkeypatch.setattr(
        sharepoint_recovery_store, "configured_recovery_client", lambda *args, **kwargs: cloud
    )
    backup_set.publish(directory, (policy, digest), tmp_path / "publication.json")
    published_set = dict(cloud.items)
    attempt, inventory = scheduled_attempt
    backup_set.publish_attempt(attempt, (policy, digest), inventory)
    backup_set.publish_attempt(attempt, (policy, digest), inventory)
    assert len(cloud.items) == len(published_set) + 1
    profile = health_monitor.BackupCheck(
        check_id="recovery",
        policy_file=policy_path,
        key_file=key_file,
        key_id=KEY_ID,
        policy_revision=policy.revision,
        policy_sha256=digest,
        configuration_sha256=manifest.configuration_sha256,
        rpo_minutes=policy.rpo_minutes,
        alert_margin_minutes=1,
        require_scheduled_attempt=True,
    )
    status = health_monitor.check_backup(
        profile, "test", datetime.now(UTC), 60, source_sha=manifest.source_sha
    )
    assert not status.ok and status.category == "backup_resume_failed"

    data = json.loads(attempt.read_bytes())
    data.update(phase="complete", outcome="pass", completed_at_utc=datetime.now(UTC).isoformat())
    attempt.write_text(json.dumps(data))
    backup_set.publish_attempt(attempt, (policy, digest), inventory)
    assert len(cloud.items) == len(published_set) + 2
    assert all(cloud.items[key] == value for key, value in published_set.items())
    status = health_monitor.check_backup(
        profile, "test", datetime.now(UTC), 60, source_sha=manifest.source_sha
    )
    assert status.ok and status.attempt_completed_at is not None

    item = cloud.latest_recovery_attempt()
    assert item is not None and item.set_id == RECOVERY_ATTEMPTS_FOLDER
    receipt = cloud.items.pop((RECOVERY_ATTEMPTS_FOLDER, item.name))
    replacement = "0" if item.name[-6] != "0" else "1"
    cloud.items[RECOVERY_ATTEMPTS_FOLDER, item.name[:-6] + replacement + ".json"] = receipt
    with pytest.raises(BackupSetError, match="attempt identity differs"):
        backup_set_storage.read_latest_scheduled_attempt(
            policy_path, key_file=key_file, key_id=KEY_ID
        )


def test_expired_sharepoint_publication_does_not_reserve_a_set(
    recovery, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory, manifest, (base, _), _, _ = recovery
    policy, digest = sharepoint_policy(base)
    snapshot = datetime.now(UTC) - timedelta(minutes=policy.maximum_publication_delay_minutes + 1)
    stale = manifest.model_copy(
        update={
            "snapshot_at_utc": snapshot,
            "captured_from": snapshot,
            "captured_to": snapshot,
            "policy_sha256": digest,
        }
    )
    backup_set.write_authenticated_manifest(directory, stale, TEST_KEY, KEY_ID)
    cloud = FakeGraph()
    monkeypatch.setattr(
        sharepoint_recovery_store, "configured_recovery_client", lambda *args, **kwargs: cloud
    )
    with pytest.raises(BackupSetError, match="approved publication delay"):
        backup_set.publish(directory, (policy, digest), tmp_path / "publication.json")
    assert cloud.items == {}


def test_sharepoint_immutable_metadata_conflicts_are_read_by_the_publisher() -> None:
    cloud = Mock(spec=FakeGraph)
    store = sharepoint_recovery_store.SharePointRecoveryStore(sharepoint_destination(), cloud)
    key = store.key("a" * 32, "complete.json")
    cloud.lookup_by_name.side_effect = [None, object()]
    cloud.upload_verified.side_effect = GraphArchiveError("ARCHIVE_DESTINATION_CONFLICT")
    assert store.put_once(key, b"receipt", 7) is False
    with pytest.raises(BackupSetError, match="namespace"):
        store.read(key.replace("fixture", "other"), 10)
    with pytest.raises(BackupSetError, match="exact bounded"):
        store.put_once(key, BytesIO(b"receipt"), 7)


def test_cold_stage_is_exact_and_encrypted_under_the_original_key(tmp_path: Path) -> None:
    source = tmp_path / "stage"
    source.mkdir(mode=0o700)
    target = tmp_path / "encrypted"
    target.mkdir(mode=0o700)
    spool = tmp_path / "temporary"
    spool.mkdir(mode=0o700)
    data = b"%PDF-1.7\nsynthetic archived bytes\n"
    digest = hashlib.sha256(data).hexdigest()
    version = ColdVersion(
        document_version_id=uuid4(),
        source_bucket="fixture-source",
        source_key="documents/immutable.pdf",
        source_size=len(data),
        source_mime="application/pdf",
        source_sha256=digest,
        source_fingerprint="a" * 64,
        tenant_id="fixture-tenant",
        site_id="fixture-site",
        list_id="fixture-list",
        drive_id="fixture-drive",
        parent_folder_id="fixture-folder",
        remote_name="fixture.pdf",
        remote_item_id="fixture-item",
        remote_etag="fixture-etag",
        policy_digest="b" * 64,
        receipt_digest="c" * 64,
        verified_at=datetime.now(UTC),
        state="archived_only",
    )
    staged = source / f"{version.document_version_id.hex}.pdf"
    staged.write_bytes(data)
    staged.chmod(0o600)
    policy_digest = "c" * 64
    write_stage_marker(source, [version], policy_digest)
    marker = source / "staged-inventory.json"
    marker.chmod(0o600)
    assert checked_stage(source, [version], policy_digest) == {version.source_key: staged}
    changed = version.model_copy(update={"verified_at": version.verified_at + timedelta(seconds=1)})
    with pytest.raises(BackupSetError, match="matches the approved snapshot"):
        checked_stage(source, [changed], policy_digest)
    record = backup_set.capture_cold_object(version, staged, spool, target, "fixture-key")
    assert record.key == version.source_key and record.sha256 == digest
    object_name_hash = hashlib.sha256(version.source_key.encode()).hexdigest()
    assert record.encrypted.file == f"object-{object_name_hash}.enc"
    assert backup_set.decrypt(target, record.encrypted, spool, "fixture-key").read_bytes() == data
    assert {item.name for item in source.iterdir()} == {staged.name, marker.name}
    staged.write_bytes(b"x" * len(data))
    with pytest.raises(BackupSetError, match="SHA-256"):
        backup_set.capture_cold_object(version, staged, spool, target, "fixture-key")
