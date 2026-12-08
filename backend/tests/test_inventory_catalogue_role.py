import asyncio
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import func, select

from app.database import AsyncSessionLocal, check_database, engine
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.approval import Approval
from app.models.inventory import (
    InventoryItem,
    InventoryLocationStock,
    InventoryMovement,
    StorageLocation,
)
from app.models.supplier import Supplier
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.utils.permissions import ROLE_INVENTORY_CATALOGUE_MANAGER
from tests.password_fixtures import hash_fixture_password

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
async def isolated_engine_pool():
    await engine.dispose()
    yield
    await engine.dispose()


async def skip_if_database_unavailable() -> None:
    if not await check_database():
        pytest.skip("database is not available")


async def create_user(role: str) -> tuple[User, str]:
    password = "Catalog123!"
    user = User(
        email=f"catalogue-{role}-{uuid4().hex}@example.com",
        full_name="Synthetic Catalogue User",
        role=role,
        employee_code=f"CAT-{uuid4().hex[:10]}",
        phone="+97455550123",
        designation=role.replace("_", " ").title(),
        password_hash=hash_fixture_password(password),
        must_change_password=False,
    )
    async with AsyncSessionLocal() as session:
        await UserRepository(session).add(user)
        await session.commit()
        await session.refresh(user)
    return user, password


def create_test_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app()), base_url="http://testserver"
    )


async def login_for_token(client: httpx.AsyncClient, user: User, password: str) -> str:
    response = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": password}
    )
    challenge = response.json()
    verified = await client.post(
        "/api/v1/auth/verify-otp",
        json={
            "challenge_id": challenge["challenge_id"],
            "otp": challenge.get("dev_otp") or "123456",
        },
    )
    return str(verified.json()["access_token"])


async def create_supplier(name_prefix: str = "Synthetic supplier") -> Supplier:
    supplier = Supplier(
        name=f"{name_prefix} {uuid4().hex[:6]}",
        category="Construction",
        rating="A",
        payment_terms="30 days",
        contact_person="Synthetic Contact",
        phone="+97455550124",
        email=f"supplier-{uuid4().hex}@example.invalid",
        address="Synthetic address",
        tax_registration_number=f"SYN-{uuid4().hex[:8]}",
        compliance_status="compliant",
    )
    async with AsyncSessionLocal() as session:
        session.add(supplier)
        await session.commit()
        await session.refresh(supplier)
    return supplier


async def create_item(*, supplier_id=None, unit_cost: Decimal | None = None) -> InventoryItem:
    item = InventoryItem(
        name=f"Synthetic item {uuid4().hex[:6]}",
        item_code=f"SYN-{uuid4().hex[:10]}",
        category="Tools",
        item_type="consumable",
        unit="Nos",
        minimum_stock=Decimal("2"),
        reorder_level=Decimal("4"),
        unit_cost=unit_cost,
        supplier_id=supplier_id,
    )
    async with AsyncSessionLocal() as session:
        session.add(item)
        await session.commit()
        await session.refresh(item)
    return item


async def test_catalogue_role_has_only_catalogue_permissions_and_directors_can_assign_it() -> None:
    await skip_if_database_unavailable()
    director, director_password = await create_user("managing_director")
    catalogue_user, catalogue_password = await create_user(ROLE_INVENTORY_CATALOGUE_MANAGER)

    async with create_test_client() as client:
        director_token = await login_for_token(client, director, director_password)
        catalogue_token = await login_for_token(client, catalogue_user, catalogue_password)
        roles = await client.get(
            "/api/v1/users/roles", headers={"Authorization": f"Bearer {director_token}"}
        )
        assert roles.status_code == 200
        option = next(
            row for row in roles.json()["items"] if row["role"] == ROLE_INVENTORY_CATALOGUE_MANAGER
        )
        assert option["label"] == "Inventory Catalogue Manager"
        assert option["permissions"] == ["inventory:catalogue:manage", "inventory:catalogue:read"]
        assert option["assignable"] is True
        own_roles = await client.get(
            "/api/v1/users/roles", headers={"Authorization": f"Bearer {catalogue_token}"}
        )
        assert own_roles.status_code == 403
        for path in ("/api/v1/notifications", "/api/v1/notifications/unread-count"):
            denied_notifications = await client.get(
                path, headers={"Authorization": f"Bearer {catalogue_token}"}
            )
            assert denied_notifications.status_code == 403, (path, denied_notifications.text)
        created = await client.post(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {director_token}"},
            json={
                "email": f"new-catalogue-{uuid4().hex}@example.com",
                "full_name": "Synthetic New Catalogue User",
                "role": ROLE_INVENTORY_CATALOGUE_MANAGER,
                "employee_code": f"NEWCAT-{uuid4().hex[:8]}",
                "phone": "+97455550125",
                "temporary_password": "Synthetic123!",
            },
        )
        assert created.status_code == 201, created.text
        assert created.json()["role"] == ROLE_INVENTORY_CATALOGUE_MANAGER

        assignment_target = await client.post(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {director_token}"},
            json={
                "email": f"assign-catalogue-{uuid4().hex}@example.com",
                "full_name": "Synthetic Role Assignment Target",
                "role": "site_supervisor",
                "employee_code": f"ASSIGN-{uuid4().hex[:8]}",
                "phone": "+97455550126",
                "temporary_password": "Synthetic123!",
            },
        )
        assert assignment_target.status_code == 201, assignment_target.text
        assigned = await client.patch(
            f"/api/v1/users/{assignment_target.json()['id']}",
            headers={"Authorization": f"Bearer {director_token}"},
            json={
                "role": ROLE_INVENTORY_CATALOGUE_MANAGER,
                "expected_updated_at": assignment_target.json()["updated_at"],
            },
        )
        assert assigned.status_code == 200, assigned.text
        assert assigned.json()["role"] == ROLE_INVENTORY_CATALOGUE_MANAGER


async def test_catalogue_manager_cannot_access_approval_api_surface() -> None:
    await skip_if_database_unavailable()
    user, password = await create_user(ROLE_INVENTORY_CATALOGUE_MANAGER)
    approval_id = uuid4()
    request_id = uuid4()

    async with create_test_client() as client:
        token = await login_for_token(client, user, password)
        headers = {"Authorization": f"Bearer {token}"}
        outbox = await client.get(
            "/api/v1/approvals", headers=headers, params={"box": "outbox"}
        )
        assert outbox.status_code == 403, outbox.text
        assert outbox.json()["error_code"] == "PERMISSION_DENIED"

        created = await client.post(
            "/api/v1/approvals",
            headers=headers,
            json={
                "request_type": "catalogue_item",
                "request_id": str(request_id),
                "title": "Synthetic catalogue approval",
            },
        )
        assert created.status_code == 403, created.text
        assert created.json()["error_code"] == "PERMISSION_DENIED"
        async with AsyncSessionLocal() as session:
            assert await session.scalar(
                select(Approval.id).where(Approval.request_id == request_id)
            ) is None

        detail = await client.get(f"/api/v1/approvals/{approval_id}", headers=headers)
        assert detail.status_code == 403
        decision = await client.post(
            f"/api/v1/approvals/{approval_id}/approve",
            headers=headers,
            json={"expected_submission_revision": 1},
        )
        assert decision.status_code == 403


async def test_catalogue_manager_can_crud_lifecycle_without_financial_or_stock_access() -> None:
    await skip_if_database_unavailable()
    supplier_prefix = f"Catalogue lookup {uuid4().hex[:8]}"
    supplier = await create_supplier(supplier_prefix)
    second_supplier = await create_supplier(supplier_prefix)
    inactive_supplier = await create_supplier(supplier_prefix)
    async with AsyncSessionLocal() as session:
        inactive_supplier_row = await session.get(Supplier, inactive_supplier.id)
        assert inactive_supplier_row is not None
        inactive_supplier_row.is_active = False
        await session.commit()
    historical_item = await create_item(supplier_id=supplier.id, unit_cost=Decimal("125.50"))
    item_with_inactive_supplier = await create_item(supplier_id=inactive_supplier.id)
    archive_item = await create_item()
    location = StorageLocation(
        name=f"Synthetic stock location {uuid4().hex[:5]}",
        code=f"SL-{uuid4().hex[:8]}",
        location_type="warehouse",
    )
    async with AsyncSessionLocal() as session:
        session.add(location)
        await session.flush()
        session.add(
            InventoryLocationStock(
                item_id=historical_item.id,
                location_id=location.id,
                on_hand_qty=Decimal("4"),
                reserved_qty=Decimal("0"),
            )
        )
        await session.commit()

    user, password = await create_user(ROLE_INVENTORY_CATALOGUE_MANAGER)
    director, director_password = await create_user("managing_director")
    async with create_test_client() as client:
        token = await login_for_token(client, user, password)
        director_token = await login_for_token(client, director, director_password)
        headers = {"Authorization": f"Bearer {token}"}
        director_headers = {"Authorization": f"Bearer {director_token}"}
        catalogue_url = "/api/v1/inventory/catalogue/items"

        options = await client.get("/api/v1/inventory/catalogue/suppliers", headers=headers)
        assert options.status_code == 200
        supplier_option = next(
            row for row in options.json()["items"] if row["id"] == str(supplier.id)
        )
        assert set(supplier_option) == {"id", "name"}
        assert "tax_registration_number" not in options.text
        assert "payment_terms" not in options.text
        assert str(inactive_supplier.id) not in options.text
        first_supplier_page = await client.get(
            "/api/v1/inventory/catalogue/suppliers",
            headers=headers,
            params={"search": supplier_prefix, "limit": 1, "offset": 0},
        )
        second_supplier_page = await client.get(
            "/api/v1/inventory/catalogue/suppliers",
            headers=headers,
            params={"search": supplier_prefix, "limit": 1, "offset": 1},
        )
        assert first_supplier_page.json()["total"] == 2
        assert len(first_supplier_page.json()["items"]) == 1
        assert len(second_supplier_page.json()["items"]) == 1
        assert (
            first_supplier_page.json()["items"][0]["id"]
            != second_supplier_page.json()["items"][0]["id"]
        )
        searched_supplier = await client.get(
            "/api/v1/inventory/catalogue/suppliers",
            headers=headers,
            params={"search": second_supplier.name},
        )
        assert [row["id"] for row in searched_supplier.json()["items"]] == [
            str(second_supplier.id)
        ]
        director_options = await client.get(
            "/api/v1/inventory/catalogue/suppliers", headers=director_headers
        )
        assert director_options.status_code == 403

        detail = await client.get(f"{catalogue_url}/{historical_item.id}", headers=headers)
        assert detail.status_code == 200
        assert detail.json()["id"] == str(historical_item.id)
        assert "unit_cost" not in detail.json()

        listing = await client.get(
            catalogue_url, headers=headers, params={"search": historical_item.item_code}
        )
        assert listing.status_code == 200
        row = listing.json()[0]
        assert row["id"] == str(historical_item.id)
        assert "unit_cost" not in row
        assert listing.headers["x-total-count"] == "1"

        denied = await client.get("/api/v1/inventory/items", headers=headers)
        assert denied.status_code == 403
        assert denied.json()["error_code"] == "PERMISSION_DENIED"
        for path in (
            "/api/v1/inventory/locations",
            "/api/v1/inventory/movements",
            "/api/v1/inventory/requests",
            "/api/v1/inventory/registrations",
            "/api/v1/suppliers",
            "/api/v1/projects",
            "/api/v1/users",
            "/api/v1/notifications",
        ):
            denied = await client.get(path, headers=headers)
            assert denied.status_code == 403, (path, denied.text)
        denied = await client.get(
            f"/api/v1/inventory/items/{historical_item.id}/stock", headers=headers
        )
        assert denied.status_code == 403
        denied = await client.post(
            "/api/v1/inventory/locations",
            headers=headers,
            json={
                "name": "Forbidden location",
                "code": f"DENY-{uuid4().hex[:8]}",
                "location_type": "warehouse",
            },
        )
        assert denied.status_code == 403
        denied_code = f"DENY-{uuid4().hex[:8]}"
        denied = await client.post(
            "/api/v1/inventory/items",
            headers=headers,
            json={
                "name": "Forbidden broad inventory write",
                "item_code": denied_code,
                "category": "Synthetic",
                "item_type": "consumable",
                "unit": "Nos",
                "unit_cost": "1.00",
                "supplier_id": str(supplier.id),
            },
        )
        assert denied.status_code == 403
        async with AsyncSessionLocal() as session:
            assert (
                await session.scalar(
                    select(InventoryItem.id).where(InventoryItem.item_code == denied_code)
                )
                is None
            )

        create_payload = {
            "name": "Synthetic catalogue creation",
            "item_code": f"NEW-{uuid4().hex[:8]}",
            "category": "Electrical",
            "item_type": "consumable",
            "unit": "Nos",
            "minimum_stock": "1.000",
            "reorder_level": "3.000",
            "supplier_id": str(supplier.id),
        }
        created = await client.post(catalogue_url, headers=headers, json=create_payload)
        assert created.status_code == 201, created.text
        assert "unit_cost" not in created.json()
        created_id = created.json()["id"]
        concurrent_item = await create_item()
        concurrent_timestamp = concurrent_item.updated_at.isoformat()
        concurrent_responses = await asyncio.gather(
            *(
                client.put(
                    f"{catalogue_url}/{concurrent_item.id}",
                    headers=headers,
                    json={
                        "name": f"Concurrent catalogue update {index}",
                        "item_code": concurrent_item.item_code,
                        "category": concurrent_item.category,
                        "unit": concurrent_item.unit,
                        "minimum_stock": str(concurrent_item.minimum_stock),
                        "reorder_level": str(concurrent_item.reorder_level),
                        "supplier_id": None,
                        "expected_updated_at": concurrent_timestamp,
                    },
                )
                for index in (1, 2)
            )
        )
        assert sorted(response.status_code for response in concurrent_responses) == [200, 409]
        rejected_concurrent = next(
            response for response in concurrent_responses if response.status_code == 409
        )
        assert rejected_concurrent.json()["error_code"] == "INVENTORY_ITEM_REVISION_CONFLICT"
        async with AsyncSessionLocal() as session:
            concurrent_audits = await session.scalar(
                select(func.count(ActivityLog.id)).where(
                    ActivityLog.entity_id == concurrent_item.id,
                    ActivityLog.action == "inventory.catalogue.items.updated",
                )
            )
        assert concurrent_audits == 1
        denied_create = await client.post(
            catalogue_url,
            headers=director_headers,
            json={**create_payload, "item_code": f"DENY-{uuid4().hex[:8]}"},
        )
        assert denied_create.status_code == 403
        denied_update = await client.put(
            f"{catalogue_url}/{historical_item.id}",
            headers=director_headers,
            json={
                "name": "Unauthorized catalogue update",
                "item_code": historical_item.item_code,
                "category": historical_item.category,
                "unit": historical_item.unit,
                "minimum_stock": str(historical_item.minimum_stock),
                "reorder_level": str(historical_item.reorder_level),
                "supplier_id": str(supplier.id),
                "expected_updated_at": historical_item.updated_at.isoformat(),
            },
        )
        assert denied_update.status_code == 403
        async with AsyncSessionLocal() as session:
            created_row = await session.get(InventoryItem, created_id)
            assert created_row is not None and created_row.unit_cost is None
            denied_row = await session.scalar(
                select(InventoryItem.id).where(
                    InventoryItem.name == "Unauthorized catalogue update"
                )
            )
            assert denied_row is None

        duplicate = await client.post(catalogue_url, headers=headers, json=create_payload)
        assert duplicate.status_code == 409
        assert duplicate.json()["error_code"] == "INVENTORY_ITEM_CODE_CONFLICT"

        update_payload = {
            "name": "Synthetic catalogue edited",
            "item_code": historical_item.item_code,
            "category": "Tools",
            "unit": "Nos",
            "minimum_stock": "5.000",
            "reorder_level": "8.000",
            "supplier_id": str(supplier.id),
            "expected_updated_at": row["updated_at"],
        }
        updated = await client.put(
            f"{catalogue_url}/{historical_item.id}", headers=headers, json=update_payload
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["name"] == update_payload["name"]
        assert "unit_cost" not in updated.json()
        stale = await client.put(
            f"{catalogue_url}/{historical_item.id}", headers=headers, json=update_payload
        )
        assert stale.status_code == 409
        assert stale.json()["error_code"] == "INVENTORY_ITEM_REVISION_CONFLICT"

        async with AsyncSessionLocal() as session:
            stored = await session.scalar(
                select(InventoryItem).where(InventoryItem.id == historical_item.id)
            )
            assert stored is not None
            assert stored.unit_cost == Decimal("125.50")
            assert stored.minimum_stock == Decimal("5.000")

        retained_supplier_update = await client.put(
            f"{catalogue_url}/{item_with_inactive_supplier.id}",
            headers=headers,
            json={
                "name": "Edited with retained inactive supplier",
                "item_code": item_with_inactive_supplier.item_code,
                "category": item_with_inactive_supplier.category,
                "unit": item_with_inactive_supplier.unit,
                "minimum_stock": str(item_with_inactive_supplier.minimum_stock),
                "reorder_level": str(item_with_inactive_supplier.reorder_level),
                "supplier_id": str(inactive_supplier.id),
                "expected_updated_at": item_with_inactive_supplier.updated_at.isoformat(),
            },
        )
        assert retained_supplier_update.status_code == 200, retained_supplier_update.text
        assert retained_supplier_update.json()["supplier_id"] == str(inactive_supplier.id)

        item_after_update = updated.json()
        unit_change = await client.put(
            f"{catalogue_url}/{historical_item.id}",
            headers=headers,
            json={
                **update_payload,
                "unit": "KG",
                "expected_updated_at": item_after_update["updated_at"],
            },
        )
        assert unit_change.status_code == 409
        assert unit_change.json()["error_code"] == "INVENTORY_ITEM_IN_USE"

        deactivate = await client.patch(
            f"{catalogue_url}/{historical_item.id}/lifecycle",
            headers=headers,
            json={"action": "deactivate", "expected_updated_at": item_after_update["updated_at"]},
        )
        assert deactivate.status_code == 200, deactivate.text
        assert deactivate.json()["action"] == "deactivate"
        reactivate = await client.patch(
            f"{catalogue_url}/{historical_item.id}/lifecycle",
            headers=headers,
            json={"action": "activate", "expected_updated_at": deactivate.json()["updated_at"]},
        )
        assert reactivate.status_code == 200
        archived_reference = await client.patch(
            f"{catalogue_url}/{historical_item.id}/lifecycle",
            headers=headers,
            json={"action": "archive", "expected_updated_at": reactivate.json()["updated_at"]},
        )
        assert archived_reference.status_code == 409
        assert archived_reference.json()["error_code"] == "INVENTORY_ITEM_IN_USE"

        archive_result = await client.patch(
            f"{catalogue_url}/{archive_item.id}/lifecycle",
            headers=headers,
            json={"action": "archive", "expected_updated_at": archive_item.updated_at.isoformat()},
        )
        assert archive_result.status_code == 200, archive_result.text
        hidden = await client.get(f"{catalogue_url}/{archive_item.id}", headers=headers)
        assert hidden.status_code == 404
        visible = await client.get(catalogue_url, headers=headers)
        assert all(item["id"] != str(archive_item.id) for item in visible.json())
        after_archive_movement = await client.post(
            "/api/v1/inventory/movements",
            headers=director_headers,
            json={
                "item_id": str(archive_item.id),
                "movement_type": "receive",
                "quantity": "1.000",
                "to_location_id": str(location.id),
            },
        )
        assert after_archive_movement.status_code == 404
        director_inventory = await client.get(
            "/api/v1/inventory/items", headers={"Authorization": f"Bearer {director_token}"}
        )
        assert director_inventory.status_code == 200
        async with AsyncSessionLocal() as session:
            assert await session.scalar(
                select(InventoryMovement.id).where(InventoryMovement.item_id == archive_item.id)
            ) is None
            actions = set(
                await session.scalars(
                    select(ActivityLog.action).where(
                        ActivityLog.entity_type == "inventory_items",
                        ActivityLog.entity_id.in_(
                            [historical_item.id, created_id, archive_item.id]
                        ),
                        ActivityLog.action.like("inventory.catalogue.items.%"),
                    )
                )
            )
            created_event = await session.scalar(
                select(ActivityLog).where(
                    ActivityLog.entity_id == created_id,
                    ActivityLog.action == "inventory.catalogue.items.created",
                )
            )
        assert actions >= {
            "inventory.catalogue.items.created",
            "inventory.catalogue.items.updated",
            "inventory.catalogue.items.deactivated",
            "inventory.catalogue.items.activated",
            "inventory.catalogue.items.archived",
        }
        assert created_event is not None
        assert "unit_cost" not in (created_event.new_values or {})
