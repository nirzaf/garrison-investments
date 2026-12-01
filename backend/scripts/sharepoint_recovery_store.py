"""Manual, create-only publication into the approved Recovery Backups library."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from pydantic import BaseModel, ConfigDict, Field

from app.services.sharepoint_graph import (
    GraphArchiveClient,
    GraphArchiveError,
    SharePointDestination,
)
from app.utils.secret_files import read_private_secret_file
from scripts.backup_set_contract import (
    HEX_SHA256,
    SET_ID,
    BackupSetError,
    SharePointRecoveryDestinationIdentity,
)


class RecoveryConnection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    destination_identity: SharePointRecoveryDestinationIdentity
    policy_sha256: str = Field(pattern=HEX_SHA256)
    client_id: str
    client_secret_file: str
    allowed_hosts: list[str] = Field(min_length=1, max_length=16)
    maximum_artifact_bytes: int = Field(gt=0, le=250_000_000_000)


class SharePointRecoveryStore:
    def __init__(
        self, destination: SharePointRecoveryDestinationIdentity, graph: GraphArchiveClient
    ) -> None:
        self.destination = destination
        self.graph = graph
        self.publication_expires_at: float | None = None

    def key(self, set_id: str, name: str) -> str:
        if not re.fullmatch(SET_ID, set_id) or not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9_.-]+", name
        ):
            raise BackupSetError("Unsafe SharePoint recovery artifact identity.")
        return f"{self.destination.prefix}/{set_id}/{name}"

    def _coordinates(self, key: str) -> tuple[str, str]:
        parts = key.split("/")
        if len(parts) != 3 or key != self.key(parts[1], parts[2]):
            raise BackupSetError("SharePoint artifact is outside its approved namespace.")
        return parts[1], parts[2]

    def read(self, key: str, limit: int) -> bytes | None:
        set_id, name = self._coordinates(key)
        item = self.graph.lookup_by_name(name, set_id=set_id)
        if item is None:
            return None
        target = BytesIO()
        self.graph.read_content(item, target, limit=limit)
        return target.getvalue()

    def verify(self, key: str, digest: str, size: int, *, output: BinaryIO | None = None) -> bool:
        set_id, name = self._coordinates(key)
        item = self.graph.lookup_by_name(name, set_id=set_id)
        if item is None:
            return False
        if output is None:
            # Hash without keeping another copy of an encrypted artifact in memory.
            actual = self.graph.read_content(item, None, limit=size)
            if item.size != size or not hmac.compare_digest(actual, digest):
                raise BackupSetError(
                    "SharePoint backup readback failed size or SHA-256 verification."
                )
        else:
            self.graph.read_verified(item, output, size=size, sha256=digest)
        return True

    def put_once(self, key: str, source: bytes | BinaryIO, size: int) -> bool:
        # The current callers only reserve a set identity or publish its signed receipt.
        # File bodies use put_verified_file, which already has the authenticated digest.
        if not isinstance(source, bytes) or len(source) != size:
            raise BackupSetError("SharePoint immutable metadata requires exact bounded bytes.")
        set_id, name = self._coordinates(key)
        if self.graph.lookup_by_name(name, set_id=set_id) is not None:
            return False
        try:
            self.graph.upload_verified(
                name,
                BytesIO(source),
                size=size,
                sha256=hashlib.sha256(source).hexdigest(),
                set_id=set_id,
                expires_at=self.publication_expires_at,
            )
        except GraphArchiveError as error:
            if error.code != "ARCHIVE_DESTINATION_CONFLICT" or not self.exists(key):
                raise
            # The signed receipt or reserved manifest identity is checked by the publisher.
            return False
        return True

    def put_verified_file(self, key: str, path: Path, digest: str, size: int) -> None:
        if self.verify(key, digest, size):
            return
        set_id, name = self._coordinates(key)
        with path.open("rb") as source:
            self.graph.upload_verified(
                name,
                source,
                size=size,
                sha256=digest,
                set_id=set_id,
                expires_at=self.publication_expires_at,
            )

    def exists(self, key: str) -> bool:
        set_id, name = self._coordinates(key)
        return self.graph.lookup_by_name(name, set_id=set_id) is not None

    def complete_keys(self) -> Iterator[str]:
        for set_id in self.graph.list_sets():
            key = self.key(set_id, "complete.json")
            if self.exists(key):
                yield key


def configured_recovery_client(
    destination: SharePointRecoveryDestinationIdentity, policy_sha256: str, *, timeout: float
) -> GraphArchiveClient:
    try:
        raw = read_private_secret_file(
            os.environ.get("SHAREPOINT_RECOVERY_CONFIG_FILE", ""),
            setting_name="SHAREPOINT_RECOVERY_CONFIG",
            expected_owner=os.geteuid(),
            exact_mode=0o600,
        )
        config = RecoveryConnection.model_validate_json(raw)
        if config.destination_identity != destination or not hmac.compare_digest(
            config.policy_sha256, policy_sha256
        ):
            raise ValueError("Policy does not match configuration.")
        return GraphArchiveClient(
            SharePointDestination(
                tenant_id=destination.tenant_id,
                site_id=destination.site_id,
                list_id=destination.list_id,
                drive_id=destination.drive_id,
                root_item_id=destination.root_item_id,
                purpose="recovery",
            ),
            client_id=config.client_id,
            client_secret_file=config.client_secret_file,
            allowed_hosts=config.allowed_hosts,
            max_bytes=config.maximum_artifact_bytes,
            deadline_seconds=timeout,
        )
    except (OSError, ValueError):
        raise BackupSetError(
            "Owner-only SharePoint recovery configuration must match the policy."
        ) from None
