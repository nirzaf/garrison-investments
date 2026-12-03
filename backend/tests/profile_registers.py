"""Opt-in authenticated profiles on a fresh, loopback-only disposable stack."""

import asyncio
import json
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from decimal import Decimal
from functools import partial
from hashlib import sha256
from statistics import median
from time import perf_counter
from uuid import uuid4

import pytest
from sqlalchemy import event, func, insert, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import AsyncSessionLocal, engine
from app.models.approval import Approval
from app.models.document import Document, DocumentVersion
from app.models.inventory import (
    InventoryItem,
    InventoryLocationStock,
    InventoryMovement,
    MaterialRequest,
    MaterialRequestLine,
    StorageLocation,
)
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.services import document_service
from app.utils.security import utc_now
from tests.test_documents import pdf_bytes
from tests.test_inventory_accounting import create_test_client, create_user, login_for_token, seed


@dataclass
class Trace:
    statements: list[tuple[str, tuple]] = field(default_factory=list)
    spans: list[dict] = field(default_factory=list)
    locks_ms: list[float] = field(default_factory=list)
    commits_ms: list[float] = field(default_factory=list)
    storage: list[dict] = field(default_factory=list)
    stock_lock_started: asyncio.Event = field(default_factory=asyncio.Event)


@asynccontextmanager
async def trace_request(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Trace]:
    trace = Trace()
    active: dict[object, float] = {}
    locking: dict[object, float] = {}

    def begin(conn):
        active[conn] = perf_counter()

    def end(conn, outcome):
        started = active.pop(conn, None)
        if started is not None:
            trace.spans.append({"outcome": outcome, "ms": (perf_counter() - started) * 1000})

    def committed(conn):
        end(conn, "commit_requested")

    def rolled_back(conn):
        end(conn, "rollback_requested")

    def before(conn, cursor, statement, params, context, many):
        trace.statements.append((statement, params))
        sql = statement.upper()
        if "FOR UPDATE" in sql or "FOR SHARE" in sql:
            locking[context] = perf_counter()
            if "INVENTORY_LOCATION_STOCK" in sql:
                trace.stock_lock_started.set()

    def after(conn, cursor, statement, params, context, many):
        started = locking.pop(context, None)
        if started is not None:
            trace.locks_ms.append((perf_counter() - started) * 1000)

    commit = AsyncSession.commit
    storage = document_service.run_storage_operation

    async def timed_commit(session):
        started = perf_counter()
        try:
            return await commit(session)
        finally:
            trace.commits_ms.append((perf_counter() - started) * 1000)

    async def timed_storage(*args, **kwargs):
        started = perf_counter()
        overlapping = bool(active)
        try:
            return await storage(*args, **kwargs)
        finally:
            trace.storage.append({"ms": (perf_counter() - started) * 1000, "sql_open": overlapping})

    events = (
        ("begin", begin),
        ("commit", committed),
        ("rollback", rolled_back),
        ("before_cursor_execute", before),
        ("after_cursor_execute", after),
    )
    for name, listener in events:
        event.listen(engine.sync_engine, name, listener)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(AsyncSession, "commit", timed_commit)
            patch.setattr(document_service, "run_storage_operation", timed_storage)
            yield trace
    finally:
        for name, listener in events:
            event.remove(engine.sync_engine, name, listener)


def require_disposable_profile():
    cfg = get_settings()
    db = make_url(cfg.database_url)
    assert cfg.app_env == "test"
    assert db.host in {"127.0.0.1", "::1"} and db.database == "garrison_backend_test"
    assert cfg.minio_endpoint.startswith(("127.0.0.1:", "[::1]:"))


async def populate(scope, foreign, engineer):
    locations = [uuid4(), uuid4()]
    now = utc_now()
    docs = [
        {
            "id": uuid4(),
            "title": f"Synthetic progress specification {i}",
            "document_type": "specification",
            "project_id": scope.project.id if i % 2 == 0 else foreign.project.id,
            "classification": "financial" if i % 5 == 0 else "operational",
            "status": "active",
            "active_version": 3,
            "metadata_json": {},
            "uploaded_by": scope.store.id,
        }
        for i in range(1200)
    ]
    items = [
        {
            "id": uuid4(),
            "name": f"Profile aggregate {i}",
            "category": "Civil",
            "item_type": "consumable",
            "unit": "kg",
            "minimum_stock": Decimal("5.000"),
            "unit_cost": None if i % 9 == 0 else Decimal("12.34"),
        }
        for i in range(1000)
    ]
    requests = [
        {
            "id": uuid4(),
            "request_number": f"PRF-{i:06}",
            "project_id": scope.project.id if i % 2 == 0 else foreign.project.id,
            "requester_id": scope.engineer.id if i % 2 == 0 else foreign.engineer.id,
            "from_location_id": locations[i % 2],
            "status": "requested",
        }
        for i in range(800)
    ]
    approvals = [
        {
            "id": uuid4(),
            "request_type": "material_request",
            "request_id": row["id"],
            "project_id": row["project_id"],
            "submitter_id": row["requester_id"],
            "approver_id": scope.store.id if i % 2 == 0 else foreign.store.id,
            "status": "pending",
            "title": f"Synthetic material request {i}",
            "submitted_at": now,
            "due_at": now,
        }
        for i, row in enumerate(requests)
    ]
    async with AsyncSessionLocal.begin() as db:
        db.add(
            ProjectMember(project_id=scope.project.id, user_id=engineer.id, role_in_project="MEP")
        )
        await db.execute(
            insert(StorageLocation),
            [
                {
                    "id": loc,
                    "name": f"Profile store {i}",
                    "code": f"PRF-STORE-{i}",
                    "location_type": "project_site",
                    "project_id": project,
                }
                for i, (loc, project) in enumerate(
                    zip(locations, (scope.project.id, foreign.project.id), strict=True)
                )
            ],
        )
        await db.execute(insert(InventoryItem), items)
        await db.execute(
            insert(InventoryLocationStock),
            [
                {
                    "item_id": row["id"],
                    "location_id": locations[i % 2],
                    "on_hand_qty": Decimal("4.125"),
                }
                for i, row in enumerate(items)
            ],
        )
        await db.execute(
            insert(InventoryMovement),
            [
                {
                    "item_id": items[i % len(items)]["id"],
                    "project_id": scope.project.id if i % 2 == 0 else foreign.project.id,
                    "movement_type": "receive",
                    "quantity": Decimal("4.125"),
                    "to_location_id": locations[i % 2],
                }
                for i in range(3000)
            ],
        )
        await db.execute(insert(MaterialRequest), requests)
        await db.execute(
            insert(MaterialRequestLine),
            [
                {"request_id": row["id"], "item_id": items[i]["id"], "quantity": Decimal("1.250")}
                for i, row in enumerate(requests)
            ],
        )
        await db.execute(insert(Approval), approvals)
        await db.execute(insert(Document), docs)
        await db.execute(
            insert(DocumentVersion),
            [
                {
                    "document_id": row["id"],
                    "version": version,
                    "status": "active" if version == 3 else "superseded",
                    "classification": row["classification"],
                    "storage_path": f"synthetic/{row['id']}/{version}.pdf",
                    "original_name": "specification.pdf",
                    "mime_type": "application/pdf",
                    "size_bytes": 100,
                    "uploaded_by": scope.store.id,
                }
                for row in docs
                for version in (1, 2, 3)
            ],
        )
        await db.execute(text("ANALYZE"))
    return docs[0]["id"], [row["id"] for row in approvals[::2]][:5]


async def read_profile(client, path, headers, params, monkeypatch):
    samples = []
    count = []
    spans = []
    digest = None
    for trial in range(23):
        async with trace_request(monkeypatch) as trace:
            start = perf_counter()
            response = await client.get(path, headers=headers, params=params)
            elapsed = (perf_counter() - start) * 1000
        response.raise_for_status()
        fingerprint = sha256(response.content).hexdigest()
        if digest is None:
            digest = fingerprint
        assert fingerprint == digest
        if trial >= 3:
            samples.append(round(elapsed, 3))
            count.append(len(trace.statements))
            spans.append(trace.spans)
    plans = []
    async with engine.connect() as conn:
        for sql, params_for_sql in trace.statements:
            if (
                sql.lstrip().upper().startswith(("SELECT ", "WITH "))
                and "FOR UPDATE" not in sql.upper()
            ):
                explain = await conn.exec_driver_sql(
                    "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params_for_sql
                )
                plan = explain.scalar_one()
                plans.append(json.loads(plan) if isinstance(plan, str) else plan)
    return {
        "path": path,
        "params": params,
        "response_sha256": digest,
        "median_ms": median(samples),
        "p95_ms": sorted(samples)[math.ceil(len(samples) * 0.95) - 1],
        "samples_ms": samples,
        "sql_counts_including_auth": count,
        "transaction_spans": spans,
        "plans": plans,
    }, response.json()


async def write_profile(name, request, monkeypatch):
    async with trace_request(monkeypatch) as trace:
        start = perf_counter()
        response = await request()
        elapsed = (perf_counter() - start) * 1000
    return {
        "case": name,
        "http": response.status_code,
        "elapsed_ms": elapsed,
        "sql_statements": len(trace.statements),
        "transaction_spans": trace.spans,
        "lock_statements_ms": trace.locks_ms,
        "commit_calls_ms": trace.commits_ms,
        "storage_calls": trace.storage,
    }, response


async def profile_stock_contention(request, stock, monkeypatch):
    async with AsyncSessionLocal() as blocker:
        await blocker.execute(stock.with_for_update())
        async with trace_request(monkeypatch) as trace:
            async with asyncio.TaskGroup() as tasks:
                waiter = tasks.create_task(request())
                try:
                    await asyncio.wait_for(trace.stock_lock_started.wait(), timeout=5)
                    assert not waiter.done()
                    held_since = perf_counter()
                    await asyncio.sleep(0.02)
                    assert not waiter.done()
                    held_ms = (perf_counter() - held_since) * 1000
                finally:
                    await blocker.rollback()
            waiter.result().raise_for_status()
    return {
        "case": "movement_with_contended_stock_row",
        "hold_after_lock_statement_started_ms": held_ms,
        "lock_statements_ms": trace.locks_ms,
        "transaction_spans": trace.spans,
    }


@pytest.mark.asyncio
async def test_authenticated_register_and_write_profiles(monkeypatch: pytest.MonkeyPatch, tmp_path):
    require_disposable_profile()
    async with AsyncSessionLocal() as session:
        assert await session.scalar(select(func.count(Project.id))) == 0, (
            "Use a fresh disposable DB"
        )
        version = await session.scalar(text("SHOW server_version"))
    scope = await seed(on_hand=Decimal("100.000"), quantity=Decimal("5.000"))
    foreign = await seed(on_hand=Decimal("100.000"), quantity=Decimal("5.000"))
    engineer, password = await create_user("mep_project_manager")
    doc_id, approvals = await populate(scope, foreign, engineer)
    reads, writes = [], []
    async with create_test_client() as client:

        async def headers(actor, secret="Start123!"):
            return {"Authorization": f"Bearer {await login_for_token(client, actor, secret)}"}

        scoped = await headers(engineer, password)
        operator = await headers(scope.store)
        requester = await headers(scope.engineer)
        paths: list[tuple[str, dict[str, str], dict[str, str | int]]] = [
            ("/api/v1/inventory/locations", scoped, {}),
            ("/api/v1/inventory/low-stock", scoped, {}),
            (f"/api/v1/documents/{doc_id}/versions", operator, {}),
            ("/api/v1/dashboard/summary", operator, {}),
            ("/api/v1/analytics/summary", operator, {"project_id": str(scope.project.id)}),
            ("/api/v1/approvals", requester, {"box": "outbox", "limit": 100}),
        ]
        for limit in (1, 25, 100):
            paths.extend(
                [
                    ("/api/v1/inventory/items", scoped, {"limit": limit}),
                    ("/api/v1/inventory/movements", scoped, {"limit": limit}),
                    ("/api/v1/inventory/requests", scoped, {"limit": limit}),
                    (
                        "/api/v1/documents",
                        scoped,
                        {"limit": limit, "search": "progress specification"},
                    ),
                    ("/api/v1/approvals", operator, {"limit": limit}),
                ]
            )
        for path, actor, params in paths:
            measurement, payload = await read_profile(client, path, actor, params, monkeypatch)
            if path in ("/api/v1/inventory/movements", "/api/v1/inventory/requests"):
                assert len(payload) == params["limit"]
                assert {row["project_id"] for row in payload} == {str(scope.project.id)}
            if path == "/api/v1/documents":
                assert len(payload["items"]) == params["limit"]
                assert {row["project_id"] for row in payload["items"]} == {str(scope.project.id)}
                assert {row["classification"] for row in payload["items"]} == {"operational"}
            reads.append(measurement)

        stock = select(InventoryLocationStock).where(
            InventoryLocationStock.item_id == scope.item.id,
            InventoryLocationStock.location_id == scope.location.id,
        )
        movement = {
            "item_id": str(scope.item.id),
            "to_location_id": str(scope.location.id),
            "movement_type": "receive",
            "quantity": "1.125",
        }
        for iteration, approval in enumerate(approvals):
            key = uuid4().hex
            keyed = {**operator, "Idempotency-Key": key}
            cases = [
                (
                    "movement",
                    partial(
                        client.post, "/api/v1/inventory/movements", json=movement, headers=keyed
                    ),
                ),
                (
                    "approval_decision",
                    partial(
                        client.post,
                        f"/api/v1/approvals/{approval}/approve",
                        json={"comments": "Synthetic timing"},
                        headers=operator,
                    ),
                ),
                (
                    "document_version",
                    partial(
                        client.post,
                        f"/api/v1/documents/{doc_id}/versions",
                        data={"classification": "financial"},
                        files={
                            "file": ("profile.pdf", pdf_bytes(str(iteration)), "application/pdf")
                        },
                        headers=keyed,
                    ),
                ),
            ]
            for name, request in cases:
                sample, response = await write_profile(name, request, monkeypatch)
                response.raise_for_status()
                replay, repeated = await write_profile(f"{name}_repeat", request, monkeypatch)
                if name == "approval_decision":
                    assert repeated.status_code == 409
                else:
                    repeated.raise_for_status()
                    assert repeated.json() == response.json()
                writes.extend([sample, replay])

        async with AsyncSessionLocal() as db:
            before = (await db.scalars(stock)).one().on_hand_qty
        contention = await profile_stock_contention(
            partial(
                client.post,
                "/api/v1/inventory/movements",
                json=movement,
                headers={**operator, "Idempotency-Key": uuid4().hex},
            ),
            stock,
            monkeypatch,
        )
        async with AsyncSessionLocal() as db:
            after = (await db.scalars(stock)).one().on_hand_qty
            versions = await db.scalar(
                select(func.count())
                .select_from(DocumentVersion)
                .where(DocumentVersion.document_id == doc_id)
            )
            assert after == before + Decimal("1.125")
            assert versions == 8
        writes.append(contention)

    artifact = tmp_path / "register-profiles.json"
    artifact.write_text(
        json.dumps({"postgresql": version, "read_profiles": reads, "writes": writes}, indent=2)
    )
    print(f"REGISTER_PROFILE {artifact}")
