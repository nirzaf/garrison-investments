"""Exercise the host recovery controller with a closed fake command boundary.

No host Docker socket, production service, credentials or live data are used.
The fixture models the exact existing service/topology/receipt contract and
captures each start, stop and read. Actual systemd reboot tests are separate.
"""

from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest

PATH = Path(__file__).resolve().parents[2] / "deploy/portal_boot_recovery.py"
spec = importlib.util.spec_from_file_location("portal_boot_recovery_fixture", PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

COMMIT = "b" * 40
SCHEMA = "202612290001"
ASSET = "/assets/index-test.js"
CONTENT = {
    "/login": b'<html><script src="/assets/index-test.js"></script></html>',
    ASSET: b"test js",
    "/sw.js": b"test worker",
    "/health/readiness": b'{"status":"ready","database":"connected"}',
}
BOOT_TIME = dt.datetime(2027, 1, 2, 8, 0, 0, tzinfo=dt.UTC)
STOPPED = "2027-01-02T07:59:20.000Z"
NOT_YET = "2027-01-02T08:00:10.000Z"
STARTED = "2026-12-29T17:00:00Z"
BOOT = mod.Boot(BOOT_TIME, 60, "a" * 36)


def encoded(value: Any) -> bytes:
    return json.dumps(value).encode()


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


class Host:
    def __init__(self, tmp_path: Path):
        self.base = tmp_path.resolve() / "portal"
        self.state = self.base / "deploy"
        self.state.mkdir(parents=True)
        self.release = self.base / "releases" / (COMMIT + ".fixture")
        self.release.mkdir(parents=True)
        self.run_dir = tmp_path.resolve() / "run"
        self.run_dir.mkdir()
        self.state.joinpath("current").symlink_to(self.release)
        self.state.joinpath("boot-recovery.enabled").write_bytes(mod.ENABLE_BYTES)
        self.state.joinpath("deploy.lock").touch(mode=0o600)
        self.state.joinpath("compose.vps.yml").write_text("fixture")
        self.state.joinpath("production.env").write_text("fixture")
        self.state.joinpath("production.env").chmod(0o600)
        for file in (".env", ".images.env", "docker-compose.prod.yml"):
            path = self.release / file
            path.write_text("fixture")
            path.chmod(0o600)
        self.volume_root = tmp_path.resolve() / "volumes"
        self.volume_root.mkdir()
        self.volumes: dict[str, dict[str, Any]] = {}
        for volume, _, _ in mod.VOLUMES.values():
            mount = self.volume_root / volume / "_data"
            mount.mkdir(parents=True)
            self.volumes[volume] = {"Name": volume, "Driver": "local", "Mountpoint": str(mount)}
        front = self.volume_root / "garrison-portal_frontend_dist" / "_data"
        front.joinpath("assets").mkdir()
        front.joinpath("index.html").write_bytes(CONTENT["/login"])
        front.joinpath(ASSET.lstrip("/")).write_bytes(CONTENT[ASSET])
        front.joinpath("sw.js").write_bytes(CONTENT["/sw.js"])
        self.backend_id = "sha256:" + "1" * 64
        self.frontend_id = "sha256:" + "2" * 64
        self.receipt = self.release / "DEPLOYED"
        self.release.joinpath("READINESS.json").write_bytes(CONTENT["/health/readiness"])
        self.receipt.write_text(
            "\n".join(
                (
                    "Status: Deployed — Formal Acceptance Pending",
                    "Commit: " + COMMIT,
                    "CI run: 100",
                    "CI attempt: 1",
                    "Deploy run: 101",
                    "Deploy attempt: 1",
                    "UTC: 2026-12-29T17:00:00Z",
                    "Frontend asset: " + ASSET,
                    "Asset SHA-256: " + sha(CONTENT[ASSET]),
                    "Service worker SHA-256: " + sha(CONTENT["/sw.js"]),
                    "Backend image: " + self.backend_id,
                    "Frontend image: " + self.frontend_id,
                    "Schema heads: " + SCHEMA + " ",
                )
            )
            + "\n"
        )
        self.compose: dict[str, Any] = {
            "services": {},
            "volumes": {},
            "networks": {
                "default": {"name": mod.PROJECT + "_default"},
                "backend_proxy": {"name": mod.PROJECT + "_backend_proxy", "internal": True},
            },
        }
        self.objects: dict[str, dict[str, Any]] = {}
        self.refs: dict[str, str] = {}
        self.service_for: dict[str, str] = {}
        self.calls: list[tuple[str, ...]] = []
        self.started: list[str] = []
        self.signalled: list[str] = []
        self.schema_result = ("190000\n" + SCHEMA + "\n").encode()
        self.data_unhealthy = False
        self.network_error = False
        self.bad_asset_response = False
        self.worker_ping = True
        self.beat_log = True
        self.start_failure: str | None = None
        self.containment_failure: str | None = None
        self.mutate_release_on_backend = False
        for count, service in enumerate(sorted(mod.SERVICES), 1):
            container_id = f"{count:064x}"
            ref = f"fixture/{service}:v1"
            image_id = "sha256:" + f"{count + 32:064x}"
            if service in mod.WRITERS:
                ref = "garrison-portal-release-backend:" + COMMIT
                image_id = self.backend_id
            if service == "frontend_dist":
                ref = "garrison-portal-release-frontend:" + COMMIT
                image_id = self.frontend_id
            self.refs[ref] = image_id
            self.service_for[container_id] = service
            networks: dict[str, dict[str, Any]] = {"default": {}}
            if service in {"nginx", "backend"}:
                networks["backend_proxy"] = {}
            actual_networks: dict[str, dict[str, Any]] = {
                self.compose["networks"][key]["name"]: {} for key in networks
            }
            restart = "unless-stopped" if service in mod.OBSERVABILITY else "no"
            volumes = []
            mounts = []
            if service in mod.VOLUMES:
                volume, target, write = mod.VOLUMES[service]
                label = volume.removeprefix(mod.PROJECT + "_")
                self.compose["volumes"][label] = {"name": volume}
                volumes.append(
                    {"type": "volume", "source": label, "target": target, "read_only": not write}
                )
                mounts.append(
                    {"Type": "volume", "Name": volume, "Destination": target, "RW": write}
                )
            labels = {
                "com.docker.compose.project": mod.PROJECT,
                "com.docker.compose.service": service,
                "com.docker.compose.oneoff": "False",
                "com.docker.compose.project.config_files": (
                    str(self.release / "docker-compose.prod.yml")
                    + ","
                    + str(self.state / "compose.vps.yml")
                ),
            }
            self.compose["services"][service] = {
                "image": ref,
                "restart": restart,
                "networks": networks,
                "volumes": volumes,
            }
            self.objects[service] = {
                "Id": container_id,
                "Name": f"/{mod.PROJECT}-{service}-1",
                "Image": image_id,
                "Config": {"Image": ref, "Labels": labels},
                "HostConfig": {
                    "RestartPolicy": {"Name": restart},
                    "Privileged": False,
                    "NetworkMode": next(iter(actual_networks)),
                    "PortBindings": (
                        {"443/tcp": [{"HostIp": "", "HostPort": "443"}]}
                        if service == "nginx"
                        else {}
                    ),
                },
                "NetworkSettings": {"Networks": actual_networks},
                "Mounts": mounts,
                "State": {
                    "Status": "running" if service in mod.OBSERVABILITY else "exited",
                    "ExitCode": 0,
                    "OOMKilled": False,
                    "StartedAt": STARTED,
                    "FinishedAt": STOPPED,
                    "Health": {"Status": "healthy"},
                },
            }
        self.recovery = mod.Recovery(
            self.base, os.getuid(), self.execute, lambda _: None, self.volume_root
        )

    def execute(self, *argv: str, **kwargs: Any) -> bytes:
        self.calls.append(argv)
        if argv[0] == mod.CURL:
            if self.network_error:
                raise mod.RecoveryError("fixture local HTTPS unreachable")
            path = argv[-1].removeprefix("https://" + mod.PORTAL)
            return b"unexpected" if self.bad_asset_response and path == ASSET else CONTENT[path]
        assert argv[0] == mod.DOCKER, argv
        op, *args = argv[1:]
        if op == "compose":
            assert args[-3:] == ["config", "--format", "json"]
            return encoded(self.compose)
        if op == "ps":
            return "\n".join(item["Id"] for item in self.objects.values()).encode()
        if op == "inspect":
            return encoded([self.objects[self.service_for[item]] for item in args])
        if op == "image" and args[0] == "inspect":
            return encoded([{"Id": self.refs[args[1]]}])
        if op == "volume" and args[0] == "inspect":
            return encoded([self.volumes[args[1]]])
        if op == "start":
            for item in args:
                service = self.service_for[item]
                state = self.objects[service]["State"]
                state["Status"] = "running"
                state["StartedAt"] = NOT_YET
                if service == "postgres" and self.data_unhealthy:
                    state["Health"] = {"Status": "unhealthy"}
                self.started.append(service)
                if service == "backend" and self.mutate_release_on_backend:
                    self.state.joinpath("routine-migration.pending").write_text("hold")
                if service == self.start_failure:
                    raise mod.RecoveryError("fixture start returned uncertain failure")
            return b""
        if op == "kill":
            assert args[0] == "--signal=TERM"
            service = self.service_for[args[1]]
            self.signalled.append(service)
            if service == self.containment_failure:
                raise mod.RecoveryError("fixture TERM failed")
            self.objects[service]["State"]["Status"] = "exited"
            return b""
        if op == "exec":
            service = self.service_for[args[0]]
            if service == "postgres":
                assert "SELECT version_num FROM alembic_version" in args[-1]
                return self.schema_result
            if service == "redis":
                return b"PONG\n"
            if service == "backend":
                return CONTENT["/health/readiness"]
            if service == "celery_worker":
                return encoded({"worker": {"ok": "pong"}} if self.worker_ping else {})
        if op == "logs":
            return (
                encoded(
                    {
                        "logger": "celery.beat",
                        "timestamp": "2027-01-02T08:00:11Z",
                        "message": "beat: Starting...",
                    }
                )
                if self.beat_log
                else b""
            )
        raise AssertionError("Unexpected command " + str(argv))

    def run(self, boot: Any = BOOT) -> str:
        return mod.recover_once(self.recovery, boot, self.run_dir)


@pytest.fixture
def host(tmp_path: Path) -> Host:
    return Host(tmp_path)


def test_clean_boot_restarts_exact_dependencies_and_verifies_receipt(host: Host) -> None:
    before = host.receipt.read_bytes()
    assert "restored" in host.run()
    assert host.started == [
        "postgres",
        "redis",
        "minio",
        "backend",
        "celery_worker",
        "celery_beat",
        "nginx",
    ]
    assert host.signalled == []
    assert host.receipt.read_bytes() == before
    assert host.run_dir.joinpath("attempt").read_text().endswith("verified\n")
    assert not any(
        x[1:2]
        in {("run",), ("up",), ("down",), ("rm",), ("pull",), ("build",), ("update",), ("restart",)}
        for x in host.calls
    )
    schema_index = next(
        i for i, x in enumerate(host.calls) if "SELECT version_num FROM alembic_version" in x[-1]
    )
    back_id = host.objects["backend"]["Id"]
    assert schema_index < host.calls.index((mod.DOCKER, "start", back_id))


@pytest.mark.parametrize(
    "marker",
    [
        "routine-migration.pending",
        "boot-recovery.disabled",
        "unreviewed.permit",
        "incident-hold",
        ".current-next",
    ],
)
def test_operator_and_migration_holds_never_start(host: Host, marker: str) -> None:
    host.state.joinpath(marker).touch()
    with pytest.raises(mod.RecoveryError, match="marker"):
        host.run()
    assert host.calls == []


def test_disabled_and_unreconciled_previous_incident_never_start(host: Host) -> None:
    host.state.joinpath("boot-recovery.enabled").write_bytes(b"unexpected")
    with pytest.raises(mod.RecoveryError, match="not explicitly enabled"):
        host.run()
    host.state.joinpath("boot-recovery.enabled").write_bytes(mod.ENABLE_BYTES)
    host.state.joinpath("forward097.attempt").touch()
    with pytest.raises(mod.RecoveryError, match="not reconciled"):
        host.run()
    assert host.calls == []


def test_newer_maintenance_start_blocks_but_preserves_history(host: Host) -> None:
    marker = host.state / "postgres19-maintenance.started"
    marker.touch()
    os.utime(marker, (BOOT_TIME.timestamp(), BOOT_TIME.timestamp()))
    with pytest.raises(mod.RecoveryError, match="maintenance began"):
        host.run()
    assert marker.exists() and host.calls == []


def test_lock_busy_and_late_manual_start_never_mutate(host: Host) -> None:
    with host.state.joinpath("deploy.lock").open("rb") as acquired:
        fcntl.flock(acquired, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(mod.RecoveryError, match="lock is busy"):
            host.run()
    with pytest.raises(mod.RecoveryError, match="bounded system boot window"):
        host.run(mod.Boot(BOOT_TIME, 1000, BOOT.identity))
    assert host.calls == []


@pytest.mark.parametrize(
    "mutation",
    [
        "stale_receipt",
        "duplicate_field",
        "old_readiness",
        "configuration_drift",
        "schema_multiple",
        "unknown_container",
        "missing_helper",
        "restart_policy",
        "writer_image",
        "extra_network",
        "wrong_volume",
        "port_binding",
        "frontend_bytes",
    ],
)
def test_inconsistent_release_and_topology_never_start(host: Host, mutation: str) -> None:
    if mutation == "stale_receipt":
        host.receipt.write_text(host.receipt.read_text().replace(COMMIT, "c" * 40))
    elif mutation == "old_readiness":
        host.release.joinpath("READINESS.json").write_text('{"status":"failed"}')
    elif mutation == "configuration_drift":
        host.state.joinpath("production.env").write_text("different fixture")
    elif mutation == "duplicate_field":
        with host.receipt.open("a") as out:
            out.write("Commit: " + COMMIT + "\n")
    elif mutation == "schema_multiple":
        host.receipt.write_text(host.receipt.read_text().replace(SCHEMA, SCHEMA + " 202612290002"))
    elif mutation == "unknown_container":
        host.objects["minio"]["Config"]["Labels"]["com.docker.compose.service"] = "other"
    elif mutation == "missing_helper":
        del host.objects["frontend_dist"]
    elif mutation == "restart_policy":
        host.objects["backend"]["HostConfig"]["RestartPolicy"]["Name"] = "always"
    elif mutation == "writer_image":
        host.objects["celery_worker"]["Image"] = "sha256:" + "9" * 64
    elif mutation == "extra_network":
        host.objects["backend"]["NetworkSettings"]["Networks"]["foreign"] = {}
    elif mutation == "wrong_volume":
        host.objects["postgres"]["Mounts"][0]["Name"] = "foreign"
    elif mutation == "port_binding":
        host.objects["backend"]["HostConfig"]["PortBindings"] = {"8000/tcp": []}
    elif mutation == "frontend_bytes":
        host.volume_root.joinpath("garrison-portal_frontend_dist", "_data", "sw.js").write_bytes(
            b"bad"
        )
    with pytest.raises(mod.RecoveryError):
        host.run()
    assert host.started == host.signalled == []


@pytest.mark.parametrize(
    "mutation", ["long_poweroff", "oom", "unclean", "mixed", "stopped_before_boot"]
)
def test_ambiguous_shutdown_is_not_automatic(host: Host, mutation: str) -> None:
    state = host.objects["backend"]["State"]
    if mutation == "long_poweroff":
        state["FinishedAt"] = "2027-01-01T20:00:00Z"
    elif mutation == "oom":
        state["OOMKilled"] = True
    elif mutation == "unclean":
        state["ExitCode"] = 137
    elif mutation == "mixed":
        state["Status"] = "running"
    elif mutation == "stopped_before_boot":
        state["FinishedAt"] = "2027-01-02T08:01:00Z"
    with pytest.raises(mod.RecoveryError):
        host.run()
    assert host.started == host.signalled == []


@pytest.mark.parametrize(
    "response",
    [b"180000\n202612290001\n", b"190000\n202612290002\n", b"190000\n202612290001\n202612290002\n"],
)
def test_schema_or_major_mismatch_keeps_app_and_ingress_stopped(
    host: Host, response: bytes
) -> None:
    host.schema_result = response
    with pytest.raises(mod.RecoveryError, match="database major or schema"):
        host.run()
    assert host.started == list(mod.DATA)
    assert host.signalled == []


def test_unready_data_and_same_boot_no_retry(host: Host) -> None:
    host.data_unhealthy = True
    with pytest.raises(mod.RecoveryError, match="readiness timeout"):
        host.run()
    assert host.started == list(mod.DATA)
    assert host.run_dir.joinpath("attempt").read_text().endswith("failed; containment verified\n")
    with pytest.raises(mod.RecoveryError, match="one attempt already recorded"):
        host.run()
    assert host.started == list(mod.DATA)


@pytest.mark.parametrize("failure", ["worker", "beat", "partial", "new_hold"])
def test_failure_before_ingress_containment(host: Host, failure: str) -> None:
    if failure == "worker":
        host.worker_ping = False
    elif failure == "beat":
        host.beat_log = False
    elif failure == "partial":
        host.start_failure = "celery_worker"
    elif failure == "new_hold":
        host.mutate_release_on_backend = True
    with pytest.raises(mod.RecoveryError):
        host.run()
    assert "nginx" not in host.started
    assert all(s in mod.WRITERS for s in host.signalled)
    assert "backend" in host.signalled
    assert host.run_dir.joinpath("attempt").read_text().endswith("failed; containment verified\n")


@pytest.mark.parametrize("failure", ["network", "hash", "uncertain_stop"])
def test_after_ingress_failure_only_attempt_writers_receive_term(host: Host, failure: str) -> None:
    host.network_error = failure in {"network", "uncertain_stop"}
    host.bad_asset_response = failure == "hash"
    host.containment_failure = "celery_beat" if failure == "uncertain_stop" else None
    with pytest.raises(mod.RecoveryError, match="local TLS"):
        host.run()
    assert host.signalled == ["nginx", "celery_beat", "celery_worker", "backend"]
    expected = "unknown" if failure == "uncertain_stop" else "verified"
    assert (
        host.run_dir.joinpath("attempt").read_text().endswith(f"failed; containment {expected}\n")
    )
    assert all(
        host.objects[s]["State"]["Status"] == "running" for s in (*mod.DATA, *mod.OBSERVABILITY)
    )


def test_existing_running_portal_is_verified_without_starting_or_stopping(host: Host) -> None:
    for service in mod.CORE:
        host.objects[service]["State"].update(Status="running", StartedAt=NOT_YET)
    assert "already running" in host.run()
    assert host.started == host.signalled == []
    with pytest.raises(mod.RecoveryError, match="one attempt already recorded"):
        host.run()
    assert host.started == host.signalled == []


def test_systemd_unit_is_opt_in_boot_only_no_restart_and_no_stop_hook() -> None:
    unit = PATH.with_name("garrison-portal-boot-recovery.service").read_text()
    assert "WantedBy=multi-user.target" in unit
    assert "After=network-online.target docker.service" in unit
    assert "ConditionPathExists=/opt/garrison-portal/deploy/boot-recovery.enabled" in unit
    assert "ConditionPathExists=!/opt/garrison-portal/deploy/boot-recovery.disabled" in unit
    assert "RuntimeDirectoryPreserve=yes" in unit and "Restart=no" in unit
    assert "ExecStop=" not in unit and "Restart=always" not in unit
