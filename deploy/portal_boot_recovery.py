"""Root-installed, opt-in recovery of an existing Garrisons release after a clean reboot.

No release, migration, compose up/down, build, pull, container recreation, volume
creation, or restart-policy change is allowed here. Deploy and incident tooling keep
their existing authority. Do not run this file directly from a release archive.
"""

from __future__ import annotations

import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

BASE = Path("/opt/garrison-portal")
RUNTIME = Path("/run/garrison-portal-boot-recovery")
PROJECT = "garrison-portal"
PORTAL = "portal.garrisons.lk"
DOCKER = "/usr/bin/docker"
CURL = "/usr/bin/curl"
FORWARD_HELPER = Path("/usr/local/lib/garrison-release/forward097_reconcile.py")
FORWARD_HELPER_SHA = "32cc7de95a8c97d10684ad1106237dd260b55d32a84e8177e1c68ccd36ac5aed"
BOOT_WINDOW = 600
SHUTDOWN_WINDOW = 300
DATA = ("postgres", "redis", "minio")
WRITERS = ("backend", "celery_worker", "celery_beat")
CORE = (*DATA, *WRITERS, "nginx")
OBSERVABILITY = ("grafana", "loki", "alloy")
HELPERS = ("frontend_dist", "grafana_db_init", "loki_minio_init")
SERVICES = set((*CORE, *OBSERVABILITY, *HELPERS))
VOLUMES = {
    "postgres": ("garrison-portal_pgdata19", "/var/lib/postgresql", True),
    "redis": ("garrison-portal_redisdata", "/data", True),
    "minio": ("garrison-portal_miniodata", "/data", True),
    "nginx": ("garrison-portal_frontend_dist", "/usr/share/nginx/html", False),
}
HEX = re.compile(r"[a-f0-9]{64}")
COMMIT = re.compile(r"[a-f0-9]{40}")
IMAGE_ID = re.compile(r"sha256:[a-f0-9]{64}")
ASSET = re.compile(r"/assets/index-[A-Za-z0-9_-]+\.js")
SCHEMA = re.compile(r"[0-9]{12}")
ENABLE_BYTES = b"garrisons-portal-boot-recovery-v1\n"


class RecoveryError(RuntimeError):
    """Failure details are controlled, never raw command output or credentials."""


def need(condition: Any, message: str) -> None:
    if not condition:
        raise RecoveryError(message)


def protected(path: Path, owner: int, directory: bool = False) -> None:
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    need(
        kind(info.st_mode) and info.st_uid == owner and not info.st_mode & 0o022,
        "unsafe host file or directory: " + path.name,
    )


def read_protected(path: Path, owner: int, limit: int = 64 * 1024) -> bytes:
    protected(path, owner)
    with path.open("rb") as source:
        content = source.read(limit + 1)
    need(len(content) <= limit, "oversize host evidence: " + path.name)
    return content


def when(value: str) -> dt.datetime:
    result = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    need(result.tzinfo is not None, "timestamp has no timezone")
    return result.astimezone(dt.timezone.utc)


@dataclass(frozen=True)
class Receipt:
    directory: Path
    raw: bytes
    commit: str
    schema: str
    backend_id: str
    frontend_id: str
    asset: str
    asset_digest: str
    worker_digest: str
    released: dt.datetime

    @classmethod
    def read(cls, base: Path, owner: int) -> Receipt:
        state, releases = base / "deploy", base / "releases"
        current = state / "current"
        need(
            current.is_symlink() and current.lstat().st_uid == owner,
            "current release pointer must be a protected symlink",
        )
        directory = current.resolve(strict=True)
        need(
            directory.parent == releases
            and re.fullmatch(r"[a-f0-9]{40}\.[A-Za-z0-9]+", directory.name),
            "current release is outside the exact release directory contract",
        )
        protected(directory, owner, directory=True)
        need(
            not os.path.lexists(directory / "FORWARD_ACTIVATION_PENDING"),
            "unfinished forward activation",
        )
        raw = read_protected(directory / "DEPLOYED", owner)
        need(
            json.loads(read_protected(directory / "READINESS.json", owner))
            == {"status": "ready", "database": "connected"},
            "missing or unsuccessful captured deployment readiness",
        )
        fields: dict[str, str] = {}
        for line in raw.decode("utf-8").splitlines():
            key, separator, value = line.partition(": ")
            need(
                bool(separator) and key not in fields,
                "malformed or duplicate receipt field",
            )
            fields[key] = value.strip()
        need(
            fields.get("Status") == "Deployed — Formal Acceptance Pending",
            "current receipt is not a successfully deployed release",
        )
        commit = fields.get("Commit", "")
        need(
            COMMIT.fullmatch(commit) and directory.name.startswith(commit + "."),
            "receipt commit does not match current pointer",
        )
        for key in ("CI run", "CI attempt", "Deploy run", "Deploy attempt"):
            need(
                re.fullmatch(r"[1-9][0-9]*", fields.get(key, "")),
                "receipt lacks exact CI/deploy identity",
            )
        schema = fields.get("Schema heads", "")
        need(SCHEMA.fullmatch(schema), "receipt must contain exactly one schema head")
        backend_id, frontend_id = (
            fields.get("Backend image", ""),
            fields.get("Frontend image", ""),
        )
        need(
            IMAGE_ID.fullmatch(backend_id) and IMAGE_ID.fullmatch(frontend_id),
            "receipt image IDs missing or invalid",
        )
        asset = fields.get("Frontend asset", "")
        asset_digest = fields.get("Asset SHA-256", "")
        worker_digest = fields.get("Service worker SHA-256", "")
        need(
            ASSET.fullmatch(asset)
            and HEX.fullmatch(asset_digest)
            and HEX.fullmatch(worker_digest),
            "receipt frontend identity invalid",
        )
        return cls(
            directory,
            raw,
            commit,
            schema,
            backend_id,
            frontend_id,
            asset,
            asset_digest,
            worker_digest,
            when(fields["UTC"]),
        )


@dataclass(frozen=True)
class Boot:
    started: dt.datetime
    age: float
    identity: str

    @classmethod
    def read(cls) -> Boot:
        lines = Path("/proc/stat").read_text().splitlines()
        values = [int(line.split()[1]) for line in lines if line.startswith("btime ")]
        need(len(values) == 1, "kernel boot timestamp unavailable")
        identity = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        need(re.fullmatch(r"[a-f0-9-]{36}", identity), "kernel boot identity invalid")
        return cls(
            dt.datetime.fromtimestamp(values[0], tz=dt.timezone.utc),
            time.clock_gettime(time.CLOCK_BOOTTIME),
            identity,
        )


def command(*argv: str, timeout: float = 15, pass_fds: tuple[int, ...] = ()) -> bytes:
    try:
        result = subprocess.run(
            argv,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT
            if argv[:2] == (DOCKER, "logs")
            else subprocess.PIPE,
            timeout=timeout,
            pass_fds=pass_fds,
            env={
                "PATH": "/usr/bin:/bin",
                "LANG": "C.UTF-8",
                "HOME": "/root",
            },
        )
        return result.stdout
    except (OSError, subprocess.SubprocessError):
        # Docker Compose output can contain deployment secrets. Never log stderr,
        # stdout, a CalledProcessError, or the environment.
        raise RecoveryError(
            "bounded host command failed: "
            + Path(argv[0]).name
            + " "
            + (argv[1] if len(argv) > 1 else "")
        ) from None


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class Recovery:
    def __init__(
        self,
        base: Path = BASE,
        owner: int = 0,
        execute: Callable[..., bytes] = command,
        pause: Callable[[float], None] = time.sleep,
        volume_root: Path = Path("/var/lib/docker/volumes"),
    ):
        self.base, self.owner, self.execute, self.pause = base, owner, execute, pause
        self.volume_root = volume_root
        self.state = base / "deploy"
        self.ids: dict[str, str] = {}
        self.initial: dict[str, dict[str, Any]] = {}
        self.attempted_writers: list[str] = []
        self.receipt: Receipt
        self.index_digest = ""

    def docker(self, *argv: str, timeout: float = 15) -> bytes:
        return self.execute(DOCKER, *argv, timeout=timeout)

    def json_docker(self, *argv: str) -> Any:
        return json.loads(self.docker(*argv))

    def guard(self, initial: bool = False) -> None:
        for path in self.state.iterdir():
            name = path.name
            if name.endswith((".pending", ".permit", ".hold")) or name in {
                "boot-recovery.disabled",
                "incident-hold",
                "maintenance-hold",
                ".current-next",
            }:
                raise RecoveryError(
                    "persistent recovery or maintenance marker present: " + name
                )
        need(
            read_protected(self.state / "boot-recovery.enabled", self.owner)
            == ENABLE_BYTES,
            "boot recovery is not explicitly enabled",
        )
        receipt = Receipt.read(self.base, self.owner)
        if initial:
            self.receipt = receipt
        else:
            need(
                receipt.directory == self.receipt.directory
                and receipt.raw == self.receipt.raw,
                "release changed during boot recovery",
            )
        for marker in self.state.glob("*maintenance.started"):
            # The old PostgreSQL maintenance markers are retained as audit history.
            # A start at/after the verified publication has no newer success receipt.
            protected(marker, self.owner)
            need(
                marker.stat().st_mtime < receipt.released.timestamp(),
                "maintenance began after the current release receipt",
            )

    def forward_clear(self, lock_fd: int) -> None:
        attempt = self.state / "forward097.attempt"
        reconciled = self.state / "forward097.reconciled.json"
        if os.path.lexists(attempt) or os.path.lexists(reconciled):
            need(
                os.path.lexists(attempt) and os.path.lexists(reconciled),
                "historical forward incident is not reconciled",
            )
            protected(attempt, self.owner)
            protected(reconciled, self.owner)
            for parent in (
                Path("/usr/local"),
                Path("/usr/local/lib"),
                FORWARD_HELPER.parent,
            ):
                protected(parent, self.owner, directory=True)
            need(
                digest(read_protected(FORWARD_HELPER, self.owner, 512 * 1024))
                == FORWARD_HELPER_SHA,
                "forward incident verification helper changed",
            )
            self.execute(
                "/usr/bin/python3",
                "-I",
                str(FORWARD_HELPER),
                "verify",
                "--lock-fd",
                str(lock_fd),
                pass_fds=(lock_fd,),
                timeout=25,
            )

    def compose(self) -> dict[str, Any]:
        release = self.receipt.directory
        for path in (
            release / ".env",
            release / ".images.env",
            release / "docker-compose.prod.yml",
            self.state / "compose.vps.yml",
        ):
            protected(path, self.owner)
        for path in (release / ".env", release / ".images.env"):
            need(
                not path.stat().st_mode & 0o077, "release environment is not root-only"
            )
        installed_env = self.state / "production.env"
        protected(installed_env, self.owner)
        need(
            not installed_env.stat().st_mode & 0o077
            and digest(read_protected(installed_env, self.owner))
            == digest(read_protected(release / ".env", self.owner)),
            "installed production configuration differs from current release",
        )
        # The exact existing Compose model is read, never printed, applied, or saved.
        # It may contain secrets. Retain only the service contracts needed here.
        raw = self.docker(
            "compose",
            "--project-name",
            PROJECT,
            "--project-directory",
            str(release),
            "--env-file",
            str(release / ".env"),
            "--env-file",
            str(release / ".images.env"),
            "-f",
            str(release / "docker-compose.prod.yml"),
            "-f",
            str(self.state / "compose.vps.yml"),
            "config",
            "--format",
            "json",
            timeout=25,
        )
        model = json.loads(raw)
        services = model["services"]
        need(set(services) == SERVICES, "Compose service inventory changed")
        need(
            set(model["networks"]) == {"default", "backend_proxy"}
            and model["networks"]["backend_proxy"].get("internal") is True,
            "unexpected Compose network topology",
        )
        return {
            name: {
                "image": service["image"],
                "restart": service.get("restart", "no"),
                "networks": {
                    model["networks"][label]["name"] for label in service["networks"]
                },
                "mounts": {
                    (
                        m["type"],
                        model["volumes"][m["source"]]["name"]
                        if m["type"] == "volume"
                        else m["source"],
                        m["target"],
                        not m.get("read_only", False),
                    )
                    for m in service.get("volumes", [])
                },
            }
            for name, service in services.items()
        }

    def inspect(self, name: str) -> dict[str, Any]:
        objects = self.json_docker("inspect", self.ids[name])
        need(
            len(objects) == 1 and objects[0]["Id"] == self.ids[name],
            "container changed during recovery: " + name,
        )
        obj = objects[0]
        labels = obj["Config"]["Labels"]
        need(
            labels.get("com.docker.compose.project") == PROJECT
            and labels.get("com.docker.compose.service") == name
            and labels.get("com.docker.compose.oneoff") == "False",
            "container identity changed during recovery: " + name,
        )
        return obj

    def inventory(self) -> None:
        config = self.compose()
        ids = (
            self.docker(
                "ps",
                "-aq",
                "--no-trunc",
                "--filter",
                "label=com.docker.compose.project=" + PROJECT,
            )
            .decode()
            .split()
        )
        need(
            bool(ids)
            and len(ids) <= len(SERVICES)
            and all(HEX.fullmatch(i) for i in ids),
            "invalid or unexpected Compose container inventory",
        )
        objects = self.json_docker("inspect", *ids)
        need(len(objects) == len(ids), "incomplete container inventory")
        for obj in objects:
            labels = obj["Config"]["Labels"]
            name = labels.get("com.docker.compose.service")
            need(
                labels.get("com.docker.compose.project") == PROJECT
                and name in SERVICES
                and labels.get("com.docker.compose.oneoff") == "False"
                and name not in self.ids
                and obj["Name"] == f"/{PROJECT}-{name}-1"
                and obj["Id"] in ids,
                "unexpected Compose container identity",
            )
            self.ids[name], self.initial[name] = obj["Id"], obj
        need(set(self.ids) == SERVICES, "Compose service container missing")
        for name in (*CORE, *OBSERVABILITY):
            obj = self.initial[name]
            want_ref = config[name]["image"]
            need(
                obj["Config"]["Image"] == want_ref,
                "existing image reference does not match Compose: " + name,
            )
            actual_id = self.json_docker("image", "inspect", want_ref)[0]["Id"]
            need(
                obj["Image"] == actual_id and IMAGE_ID.fullmatch(actual_id),
                "existing image ID does not match installed image: " + name,
            )
            runtime_restart = obj["HostConfig"]["RestartPolicy"]["Name"] or "no"
            need(
                runtime_restart == config[name]["restart"],
                "restart policy differs from exact Compose: " + name,
            )
            if name in CORE:
                need(
                    runtime_restart == "no",
                    "automatic core restart violates maintenance safety",
                )
            need(
                set(obj["NetworkSettings"]["Networks"]) == config[name]["networks"]
                and not obj["HostConfig"].get("Privileged")
                and obj["HostConfig"].get("NetworkMode") in config[name]["networks"],
                "existing network or privilege differs from Compose: " + name,
            )
            mounts = {
                (
                    m["Type"],
                    m["Name"] if m["Type"] == "volume" else m["Source"],
                    m["Destination"],
                    m["RW"],
                )
                for m in obj["Mounts"]
            }
            need(
                mounts == config[name]["mounts"],
                "existing mounts differ from Compose: " + name,
            )
            ports = obj["HostConfig"].get("PortBindings") or {}
            if name == "nginx":
                need(
                    set(ports) == {"443/tcp"}
                    and ports["443/tcp"] == [{"HostIp": "", "HostPort": "443"}],
                    "unexpected public ingress binding",
                )
            else:
                need(not ports, "unexpected directly exposed service: " + name)
        expected_files = ",".join(
            str(p)
            for p in (
                self.receipt.directory / "docker-compose.prod.yml",
                self.state / "compose.vps.yml",
            )
        )
        for name in (*WRITERS, "nginx"):
            obj = self.initial[name]
            need(
                obj["Config"]["Labels"].get("com.docker.compose.project.config_files")
                == expected_files,
                "stale release container: " + name,
            )
            if name in WRITERS:
                need(
                    obj["Image"] == self.receipt.backend_id,
                    "writer image differs from verified receipt: " + name,
                )
        for name in HELPERS:
            need(
                self.initial[name]["State"]["Status"] == "exited"
                and self.initial[name]["State"]["ExitCode"] == 0,
                "initializer not complete: " + name,
            )
        need(
            self.json_docker("image", "inspect", config["frontend_dist"]["image"])[0][
                "Id"
            ]
            == self.receipt.frontend_id,
            "verified frontend image is missing or changed",
        )
        for name, (volume, target, write) in VOLUMES.items():
            matches = [
                m for m in self.initial[name]["Mounts"] if m["Destination"] == target
            ]
            need(
                len(matches) == 1
                and matches[0]["Type"] == "volume"
                and matches[0]["Name"] == volume
                and matches[0]["RW"] is write,
                "persistent volume changed: " + name,
            )
            info = self.json_docker("volume", "inspect", volume)
            need(
                len(info) == 1
                and info[0]["Name"] == volume
                and info[0]["Driver"] == "local"
                and not info[0].get("Options"),
                "persistent volume missing or unsupported",
            )
            mount = Path(info[0]["Mountpoint"])
            need(
                mount == self.volume_root / volume / "_data"
                and mount.resolve(strict=True) == mount
                and mount.is_dir(),
                "unexpected persistent volume mountpoint",
            )
            if name == "nginx":
                self.verify_frontend(mount)

    def verify_frontend(self, mount: Path) -> None:
        def read_static(relative: str, limit: int) -> bytes:
            path = mount / relative
            need(
                path.resolve(strict=True) == path and path.is_file(),
                "unsafe frontend asset",
            )
            with path.open("rb") as source:
                value = source.read(limit + 1)
            need(len(value) <= limit, "oversize frontend asset")
            return value

        index = read_static("index.html", 512 * 1024)
        need(
            self.receipt.asset.encode() in index
            and digest(read_static(self.receipt.asset.lstrip("/"), 16 * 1024 * 1024))
            == self.receipt.asset_digest
            and digest(read_static("sw.js", 4 * 1024 * 1024))
            == self.receipt.worker_digest,
            "existing frontend volume does not match verified receipt",
        )
        self.index_digest = digest(index)

    def start(self, *names: str) -> None:
        self.guard()
        for name in names:
            obj = self.inspect(name)
            need(
                obj["State"]["Status"] == "exited",
                "unexpected state before start: " + name,
            )
            if name in (*WRITERS, "nginx"):
                # Track before invoking; a timed-out docker start may actually succeed.
                self.attempted_writers.append(name)
        self.docker("start", *(self.ids[name] for name in names), timeout=30)

    def wait(self, name: str, check: Callable[[], bool], attempts: int = 30) -> None:
        for _ in range(attempts):
            if check():
                return
            self.pause(2)
        raise RecoveryError("readiness timeout: " + name)

    def healthy(self, name: str, has_health: bool = True) -> bool:
        obj = self.inspect(name)
        state = obj["State"]
        return state["Status"] == "running" and (
            not has_health or state.get("Health", {}).get("Status") == "healthy"
        )

    def verify_database(self) -> None:
        sql = (
            "SELECT current_setting('server_version_num'); "
            "SELECT version_num FROM alembic_version;"
        )
        result = self.docker(
            "exec",
            self.ids["postgres"],
            "sh",
            "-ec",
            'exec psql -XAt -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" '
            '-d "$POSTGRES_DB" -c "$1"',
            "garrison-boot-schema",
            sql,
        )
        lines = result.decode().splitlines()
        need(
            len(lines) == 2
            and re.fullmatch(r"19[0-9]{4}", lines[0])
            and lines[1] == self.receipt.schema,
            "database major or schema differs from verified receipt",
        )

    def check_backend(self) -> bool:
        if not self.healthy("backend"):
            return False
        try:
            response = self.docker(
                "exec",
                self.ids["backend"],
                CURL,
                "-fsS",
                "--max-time",
                "5",
                "http://127.0.0.1:8000/health/readiness",
            )
            return json.loads(response) == {"status": "ready", "database": "connected"}
        except (RecoveryError, ValueError):
            return False

    def worker_ready(self) -> bool:
        if not self.healthy("celery_worker", False):
            return False
        try:
            result = self.json_docker(
                "exec",
                self.ids["celery_worker"],
                "celery",
                "-A",
                "app.tasks.celery_app.celery_app",
                "inspect",
                "ping",
                "--json",
                "--timeout=3",
            )
            return (
                isinstance(result, dict)
                and len(result) == 1
                and all(
                    isinstance(item, dict) and item.get("ok") == "pong"
                    for item in result.values()
                )
            )
        except (RecoveryError, ValueError):
            return False

    def beat_ready(self) -> bool:
        state = self.inspect("celery_beat")["State"]
        if state["Status"] != "running":
            return False
        try:
            output = self.docker(
                "logs",
                "--since",
                state["StartedAt"],
                "--tail",
                "100",
                self.ids["celery_beat"],
            )
            # Docker writes both streams; structured logging normally uses stdout.
            for line in output.decode(errors="replace").splitlines():
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if (
                    isinstance(event, dict)
                    and event.get("logger") == "celery.beat"
                    and event.get("message") == "beat: Starting..."
                    and when(event["timestamp"]) >= when(state["StartedAt"])
                ):
                    return True
        except (RecoveryError, ValueError, KeyError):
            return False
        return False

    def local_https(self, path: str) -> bytes:
        return self.execute(
            CURL,
            "--fail",
            "--silent",
            "--show-error",
            "--noproxy",
            "*",
            "--connect-timeout",
            "3",
            "--max-time",
            "8",
            "--resolve",
            PORTAL + ":443:127.0.0.1",
            "https://" + PORTAL + path,
            timeout=10,
        )

    def verify_ingress(self) -> bool:
        if not self.healthy("nginx", False):
            return False
        try:
            return (
                json.loads(self.local_https("/health/readiness"))
                == {"status": "ready", "database": "connected"}
                and digest(self.local_https("/login")) == self.index_digest
                and digest(self.local_https(self.receipt.asset))
                == self.receipt.asset_digest
                and digest(self.local_https("/sw.js")) == self.receipt.worker_digest
            )
        except (RecoveryError, ValueError):
            return False

    def contain(self) -> bool:
        # Only processes whose exact IDs this attempt tried to start are signalled.
        # Never stop data stores, monitoring, an unrelated container or a preexisting
        # application; do not escalate to SIGKILL. A timeout remains an incident.
        failures = False
        for name in ("nginx", "celery_beat", "celery_worker", "backend"):
            if name not in self.attempted_writers:
                continue
            try:
                status = self.inspect(name)["State"]["Status"]
                if status == "running":
                    self.docker("kill", "--signal=TERM", self.ids[name])
                self.wait(
                    name + " graceful containment",
                    lambda: self.inspect(name)["State"]["Status"]
                    in {"exited", "created"},
                )
            except (RecoveryError, ValueError, OSError, KeyError):
                failures = True
        return not failures

    def restore(self, boot: Boot) -> str:
        self.inventory()
        states = [self.initial[name]["State"] for name in CORE]
        if all(s["Status"] == "running" for s in states):
            self.verify_database()
            need(
                self.check_backend()
                and self.worker_ready()
                and self.beat_ready()
                and self.verify_ingress(),
                "already running portal failed verification; no mutation",
            )
            return "already running; exact release verified"
        need(
            all(
                s["Status"] == "exited" and s["ExitCode"] == 0 and not s["OOMKilled"]
                for s in states
            ),
            "mixed, failed or ambiguous pre-boot service state; no auto restart",
        )
        finished = [when(s["FinishedAt"]) for s in states]
        need(
            all(
                0 <= (boot.started - stamp).total_seconds() <= SHUTDOWN_WINDOW
                for stamp in finished
            )
            and all(when(s["StartedAt"]) < stamp for s, stamp in zip(states, finished))
            and self.receipt.released < min(finished),
            "services did not all stop cleanly immediately before this boot",
        )
        self.start(*DATA)
        for name in ("postgres", "minio"):
            self.wait(name, lambda name=name: self.healthy(name))
        self.wait("redis", lambda: self.healthy("redis", False))
        need(
            self.docker("exec", self.ids["redis"], "redis-cli", "ping").strip()
            == b"PONG",
            "Redis did not answer PING",
        )
        self.verify_database()
        self.start("backend")
        self.wait("backend", self.check_backend)
        # These observability containers already have their normal policies; never
        # start or restart them ourselves. Nginx requires Grafana to be healthy.
        for name in ("grafana", "loki", "alloy"):
            self.wait(name, lambda name=name: self.healthy(name))
        self.start("celery_worker", "celery_beat")
        self.wait("celery worker", self.worker_ready)
        self.wait("celery beat", self.beat_ready)
        self.guard()
        self.verify_database()
        need(
            self.check_backend() and self.worker_ready() and self.beat_ready(),
            "application readiness changed before ingress",
        )
        self.verify_frontend(
            self.volume_root / "garrison-portal_frontend_dist" / "_data"
        )
        self.start("nginx")
        self.wait("local TLS and release identity", self.verify_ingress, attempts=12)
        self.guard()
        return "existing portal restored and exact local TLS/readiness/assets verified"


def recover_once(recovery: Recovery, boot: Boot, runtime: Path) -> str:
    """Single attempt under the same host lock as the deployment launcher."""
    for path in (
        recovery.base.parent,
        recovery.base,
        recovery.state,
        recovery.base / "releases",
        runtime,
    ):
        protected(path, recovery.owner, directory=True)
    need(0 <= boot.age <= BOOT_WINDOW, "outside the bounded system boot window")
    lock = recovery.state / "deploy.lock"
    protected(lock, recovery.owner)
    with lock.open("rb") as unlocked:
        try:
            fcntl.flock(unlocked, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RecoveryError("deployment lock is busy; no host action") from None
        recovery.guard(initial=True)
        recovery.forward_clear(unlocked.fileno())
        # An exclusive root-only marker survives the unit stopping or failing.
        # On the same boot there is no automatic retry after a partial start.
        try:
            fd = os.open(
                runtime / "attempt",
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o600,
            )
        except FileExistsError:
            raise RecoveryError("one attempt already recorded for this boot") from None
        with os.fdopen(fd, "w") as journal:
            journal.write(boot.identity + " " + recovery.receipt.commit + "\n")
            journal.flush()
            os.fsync(journal.fileno())

            def on_term(_signal: int, _frame: Any) -> None:
                raise RecoveryError("recovery interrupted; contain attempted writers")

            previous_signal = signal.signal(signal.SIGTERM, on_term)
            try:
                result = recovery.restore(boot)
            except (RecoveryError, OSError, KeyError, ValueError, TypeError):
                contained = recovery.contain()
                journal.write(
                    "failed; containment "
                    + ("verified" if contained else "unknown")
                    + "\n"
                )
                journal.flush()
                os.fsync(journal.fileno())
                raise
            finally:
                signal.signal(signal.SIGTERM, previous_signal)
            journal.write("verified\n")
            journal.flush()
            os.fsync(journal.fileno())
        return result


def main() -> int:
    """No user-controlled options, arbitrary commands, paths or secret inputs."""
    try:
        need(
            os.geteuid() == 0 and len(sys.argv) == 1,
            "root-only boot recovery; no arguments",
        )
        print(recover_once(Recovery(), Boot.read(), RUNTIME))
        return 0
    except RecoveryError as exc:
        print("Portal boot recovery refused: " + str(exc), file=sys.stderr)
        return 2
    except (OSError, KeyError, TypeError, ValueError):
        print(
            "Portal boot recovery refused: host evidence unavailable or invalid",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
