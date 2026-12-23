from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from hashlib import sha256
from typing import Any, Literal, Protocol
from uuid import UUID

from sqlalchemy import Select, and_, exists, func, or_, select, text, tuple_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer, selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.business_policy import MAX_MONEY
from app.models.approval import Approval
from app.models.daily_report import DailyReport, ReportMaterialConsumption
from app.models.idempotency_record import IdempotencyRecord
from app.models.inventory import (
    InventoryAsset,
    InventoryItem,
    InventoryLocationStock,
    InventoryMovement,
    InventoryRegistration,
    MaterialRequest,
    MaterialRequestLine,
    MaterialRequestSubmission,
    StorageLocation,
)
from app.models.notification import Notification
from app.models.photo import Photo
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.supplier import Supplier
from app.models.user import User
from app.schemas.approvals import ApprovalCreateRequest
from app.schemas.inventory import (
    AssetCreateRequest,
    InventoryCatalogueItemCreateRequest,
    InventoryCatalogueItemResponse,
    InventoryCatalogueItemUpdateRequest,
    InventoryCatalogueLifecycleRequest,
    InventoryCatalogueSupplierOption,
    InventoryItemCreateRequest,
    LocationCreateRequest,
    MaterialDraftSave,
    MaterialQuantityCommand,
    MaterialRequestAction,
    MaterialRequestDraftCreate,
    MaterialRequestReplacementRequest,
    MaterialRequestResponse,
    MaterialRequestResubmitRequest,
    MaterialRequestSubmitRequest,
    MovementCreateRequest,
)
from app.services.approval_service import (
    MATERIAL_STAGE_ROLES,
    ApprovalService,
    frozen_material_stages,
)
from app.services.audit_service import AuditService
from app.services.authorization import (
    accessible_project_ids,
    ensure_project_access,
    inventory_project_ids,
)
from app.services.document_service import DocumentService
from app.services.idempotency import bind, resolve_or_reserve
from app.services.notification_service import NotificationService
from app.services.supplier_service import SupplierService
from app.utils.exceptions import (
    AppException,
    ErrorDetail,
    NotFoundException,
    PermissionDeniedException,
)
from app.utils.permissions import (
    COMPANY_RESOURCE_ROLES,
    PERMISSION_INVENTORY_CATALOGUE_MANAGE,
    PERMISSION_INVENTORY_MANAGE,
    PERMISSION_INVENTORY_VIEW,
    PROJECT_OPERATIONAL_MANAGER_ROLES,
    ROLE_ADMINISTRATIVE_EXECUTIVE,
    ROLE_QUANTITY_SURVEYOR,
    SUPERVISOR_ROLES,
    ensure_permission,
    has_permission,
    roles_with_permission,
)
from app.utils.security import utc_now

STOCK_OUT_TYPES = {"issue", "consume", "wastage", "damaged"}
MOVEMENT_IDEMPOTENCY_ROUTE = "inventory.movements.create"
MATERIAL_FULFILLMENT_STATES = {"approved", "partially_reserved", "reserved", "partially_issued"}
MATERIAL_REPLACEMENT_STATES = MATERIAL_FULFILLMENT_STATES
class _ConsumptionLine(Protocol):
    material_name: str
    unit: str
    quantity: Decimal


def _optional_text(value: object) -> str | None:
    return str(value) if value not in (None, "") else None


# Register filters: "open" still needs a decision, correction or fulfilment step.
MATERIAL_REQUEST_STATUS_GROUPS: dict[str, tuple[str, ...]] = {
    "open": (
        "requested",
        "pending_engineer",
        "pending_gpm",
        "pending_operations",
        "pending_md",
        "returned",
        *sorted(MATERIAL_FULFILLMENT_STATES),
    ),
    "closed": ("issued", "rejected", "cancelled"),
}


class InventoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditService(session)
        self.notifications = NotificationService(session)

    async def create_location(self, payload: LocationCreateRequest, actor: User) -> StorageLocation:
        ensure_permission(actor, PERMISSION_INVENTORY_MANAGE)
        location = StorageLocation(**payload.model_dump())
        self.session.add(location)
        await self.session.flush()
        await self.audit.record(
            action="inventory.locations.created",
            user_id=actor.id,
            entity_type="storage_locations",
            entity_id=location.id,
            new_values=payload.model_dump(mode="json"),
        )
        await self.session.commit()
        return location

    async def list_locations(
        self,
        actor: User,
        *,
        location_ids: set[UUID] | None = None,
        include_shared: bool = False,
    ) -> list[StorageLocation]:
        query = select(StorageLocation).where(StorageLocation.deleted_at.is_(None))
        if location_ids is not None:
            query = query.where(StorageLocation.id.in_(location_ids))
        project_ids = await self._inventory_project_scope(actor)
        if project_ids is not None:
            if include_shared:
                # Shared locations are valid material request sources, but do not
                # make them eligible for project-scoped stock or PDF reads.
                query = query.where(
                    or_(
                        StorageLocation.project_id.is_(None),
                        StorageLocation.project_id.in_(project_ids),
                    )
                )
            else:
                if not project_ids:
                    return []
                query = query.where(StorageLocation.project_id.in_(project_ids))
        return list((await self.session.scalars(query.order_by(StorageLocation.name.asc()))).all())

    async def create_item(self, payload: InventoryItemCreateRequest, actor: User) -> InventoryItem:
        ensure_permission(actor, PERMISSION_INVENTORY_MANAGE)
        if payload.item_type == "asset" and not payload.item_code:
            raise AppException(
                "Material code is required for tools and asset-tagged items.",
                status_code=422,
                error_code="ITEM_CODE_REQUIRED",
            )
        await SupplierService(self.session).get_active_supplier(payload.supplier_id)
        item = InventoryItem(**payload.model_dump())
        self.session.add(item)
        await self.session.flush()
        await self.audit.record(
            action="inventory.items.created",
            user_id=actor.id,
            entity_type="inventory_items",
            entity_id=item.id,
            new_values=payload.model_dump(mode="json"),
        )
        await self.session.commit()
        return item

    async def create_catalogue_item(
        self, payload: InventoryCatalogueItemCreateRequest, actor: User
    ) -> InventoryItem:
        ensure_permission(actor, PERMISSION_INVENTORY_CATALOGUE_MANAGE)
        if payload.supplier_id is not None:
            await SupplierService(self.session).get_active_supplier(
                payload.supplier_id, lock_selection=True
            )
        await self._ensure_catalogue_code_available(payload.item_code)
        item = InventoryItem(**payload.model_dump(), unit_cost=None)
        self.session.add(item)
        try:
            await self.session.flush()
            await self.audit.record(
                action="inventory.catalogue.items.created",
                user_id=actor.id,
                entity_type="inventory_items",
                entity_id=item.id,
                new_values=payload.model_dump(mode="json"),
            )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            if self._is_inventory_item_code_conflict(exc):
                raise self._catalogue_code_conflict() from exc
            raise
        await self.session.refresh(
            item,
            attribute_names=[
                "id",
                "name",
                "item_code",
                "category",
                "item_type",
                "unit",
                "minimum_stock",
                "reorder_level",
                "supplier_id",
                "is_active",
                "updated_at",
            ],
        )
        return item

    async def list_catalogue_item_page(
        self,
        *,
        search: str | None = None,
        active: bool | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[InventoryCatalogueItemResponse], int]:
        conditions: list[ColumnElement[bool]] = [InventoryItem.deleted_at.is_(None)]
        if active is not None:
            conditions.append(InventoryItem.is_active.is_(active))
        if search:
            pattern = f"%{search.strip().lower()}%"
            conditions.append(
                or_(
                    func.lower(InventoryItem.name).like(pattern),
                    func.lower(InventoryItem.item_code).like(pattern),
                    func.lower(InventoryItem.category).like(pattern),
                    func.lower(InventoryItem.unit).like(pattern),
                )
            )
        total = int(
            await self.session.scalar(
                select(func.count()).select_from(
                    select(InventoryItem.id).where(*conditions).subquery()
                )
            )
            or 0
        )
        statement = select(
            InventoryItem.id.label("id"),
            InventoryItem.name.label("name"),
            InventoryItem.item_code.label("item_code"),
            InventoryItem.category.label("category"),
            InventoryItem.item_type.label("item_type"),
            InventoryItem.unit.label("unit"),
            InventoryItem.minimum_stock.label("minimum_stock"),
            InventoryItem.reorder_level.label("reorder_level"),
            InventoryItem.supplier_id.label("supplier_id"),
            InventoryItem.is_active.label("is_active"),
            InventoryItem.updated_at.label("updated_at"),
        ).where(*conditions)
        rows = (
            await self.session.execute(
                statement.order_by(InventoryItem.name.asc(), InventoryItem.id.asc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return [InventoryCatalogueItemResponse.model_validate(row._mapping) for row in rows], total

    async def list_catalogue_supplier_options(
        self, *, search: str | None, limit: int, offset: int
    ) -> tuple[list[InventoryCatalogueSupplierOption], int]:
        query = select(Supplier.id.label("id"), Supplier.name.label("name")).where(
            Supplier.deleted_at.is_(None), Supplier.is_active.is_(True)
        )
        if search:
            query = query.where(func.lower(Supplier.name).like(f"%{search.strip().lower()}%"))
        count = select(func.count()).select_from(query.with_only_columns(Supplier.id).subquery())
        rows = (
            await self.session.execute(
                query.order_by(Supplier.name.asc(), Supplier.id.asc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        suppliers = [
            InventoryCatalogueSupplierOption(id=row.id, name=row.name) for row in rows
        ]
        total = int(await self.session.scalar(count) or 0)
        return suppliers, total

    async def update_catalogue_item(
        self,
        item_id: UUID,
        payload: InventoryCatalogueItemUpdateRequest,
        actor: User,
    ) -> InventoryItem:
        ensure_permission(actor, PERMISSION_INVENTORY_CATALOGUE_MANAGE)
        item = await self._get_catalogue_item_for_update(item_id)
        self._check_catalogue_item_timestamp(item, payload.expected_updated_at)
        if payload.supplier_id is not None and payload.supplier_id != item.supplier_id:
            await SupplierService(self.session).get_active_supplier(
                payload.supplier_id, lock_selection=True
            )
        if payload.unit != item.unit and await self._catalogue_item_is_referenced(item_id):
            raise AppException(
                "The unit cannot change after this item is referenced by inventory activity.",
                status_code=409,
                error_code="INVENTORY_ITEM_IN_USE",
            )
        await self._ensure_catalogue_code_available(payload.item_code, exclude_id=item_id)
        old_values = self._catalogue_item_values(item)
        values = payload.model_dump(exclude={"expected_updated_at"})
        changed = {key: value for key, value in values.items() if getattr(item, key) != value}
        if not changed:
            return item
        for key, value in changed.items():
            setattr(item, key, value)
        try:
            await self.session.flush()
            await self.audit.record(
                action="inventory.catalogue.items.updated",
                user_id=actor.id,
                entity_type="inventory_items",
                entity_id=item.id,
                old_values={key: self._safe_catalogue_value(old_values[key]) for key in changed},
                new_values={
                    key: self._safe_catalogue_value(value) for key, value in changed.items()
                },
            )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            if self._is_inventory_item_code_conflict(exc):
                raise self._catalogue_code_conflict() from exc
            raise
        await self.session.refresh(item, attribute_names=["updated_at"])
        return item

    async def change_catalogue_item_lifecycle(
        self,
        item_id: UUID,
        payload: InventoryCatalogueLifecycleRequest,
        actor: User,
    ) -> InventoryItem:
        ensure_permission(actor, PERMISSION_INVENTORY_CATALOGUE_MANAGE)
        item = await self._get_catalogue_item_for_update(item_id)
        self._check_catalogue_item_timestamp(item, payload.expected_updated_at)
        old_values = {"is_active": item.is_active, "archived": item.deleted_at is not None}
        if payload.action == "archive":
            if await self._catalogue_item_is_referenced(item_id):
                raise AppException(
                    "This item has inventory history and cannot be archived.",
                    status_code=409,
                    error_code="INVENTORY_ITEM_IN_USE",
                )
            item.is_active = False
            item.deleted_at = utc_now()
        else:
            item.is_active = payload.action == "activate"
        try:
            await self.session.flush()
            await self.audit.record(
                action=f"inventory.catalogue.items.{payload.action}d"
                if payload.action != "activate"
                else "inventory.catalogue.items.activated",
                user_id=actor.id,
                entity_type="inventory_items",
                entity_id=item.id,
                old_values=old_values,
                new_values={"is_active": item.is_active, "archived": item.deleted_at is not None},
            )
            await self.session.commit()
        except Exception:
            await self.session.rollback()
            raise
        await self.session.refresh(item, attribute_names=["updated_at"])
        return item

    async def _get_catalogue_item_for_update(self, item_id: UUID) -> InventoryItem:
        item = await self.session.scalar(
            select(InventoryItem)
            .options(defer(InventoryItem.unit_cost))
            .where(InventoryItem.id == item_id, InventoryItem.deleted_at.is_(None))
            .with_for_update()
        )
        if item is None:
            raise NotFoundException("Inventory item")
        return item

    @staticmethod
    def _check_catalogue_item_timestamp(item: InventoryItem, expected: datetime) -> None:
        if item.updated_at != expected:
            raise AppException(
                "The inventory item changed. Refresh it before trying again.",
                status_code=409,
                error_code="INVENTORY_ITEM_REVISION_CONFLICT",
            )

    async def _ensure_catalogue_code_available(
        self, item_code: str | None, *, exclude_id: UUID | None = None
    ) -> None:
        if item_code is None:
            return
        query = select(InventoryItem.id).where(
            InventoryItem.item_code == item_code,
            InventoryItem.deleted_at.is_(None),
        )
        if exclude_id is not None:
            query = query.where(InventoryItem.id != exclude_id)
        if await self.session.scalar(query.limit(1)) is not None:
            raise self._catalogue_code_conflict()

    async def _catalogue_item_is_referenced(self, item_id: UUID) -> bool:
        checks = await self.session.execute(
            select(
                exists().where(InventoryLocationStock.item_id == item_id),
                exists().where(InventoryAsset.item_id == item_id),
                exists().where(InventoryMovement.item_id == item_id),
                exists().where(MaterialRequestLine.item_id == item_id),
                exists().where(InventoryRegistration.confirmed_item_id == item_id),
            )
        )
        return any(checks.one())

    async def get_catalogue_item(self, item_id: UUID) -> InventoryCatalogueItemResponse:
        result = await self.session.execute(
            select(
                InventoryItem.id.label("id"),
                InventoryItem.name.label("name"),
                InventoryItem.item_code.label("item_code"),
                InventoryItem.category.label("category"),
                InventoryItem.item_type.label("item_type"),
                InventoryItem.unit.label("unit"),
                InventoryItem.minimum_stock.label("minimum_stock"),
                InventoryItem.reorder_level.label("reorder_level"),
                InventoryItem.supplier_id.label("supplier_id"),
                InventoryItem.is_active.label("is_active"),
                InventoryItem.updated_at.label("updated_at"),
            ).where(InventoryItem.id == item_id, InventoryItem.deleted_at.is_(None))
        )
        row = result.first()
        if row is None:
            raise NotFoundException("Inventory item")
        return InventoryCatalogueItemResponse.model_validate(row._mapping)

    @staticmethod
    def _catalogue_item_values(item: InventoryItem) -> dict[str, object]:
        return {
            "name": item.name,
            "item_code": item.item_code,
            "category": item.category,
            "unit": item.unit,
            "minimum_stock": item.minimum_stock,
            "reorder_level": item.reorder_level,
            "supplier_id": item.supplier_id,
        }

    @staticmethod
    def _safe_catalogue_value(value: object) -> object:
        return str(value) if isinstance(value, Decimal | UUID) else value

    @staticmethod
    def _is_inventory_item_code_conflict(exc: IntegrityError) -> bool:
        diagnostic = getattr(exc.orig, "diag", None)
        return getattr(diagnostic, "constraint_name", None) == "uq_inventory_items_code_active"

    @staticmethod
    def _catalogue_code_conflict() -> AppException:
        return AppException(
            "An active inventory item already uses this code.",
            status_code=409,
            error_code="INVENTORY_ITEM_CODE_CONFLICT",
        )

    async def list_items(self, search: str | None = None) -> list[InventoryItem]:
        items, _ = await self.list_item_page(search)
        return items

    async def list_item_page(
        self,
        search: str | None = None,
        *,
        active: bool | None = None,
        item_type: str | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[InventoryItem], int]:
        """Return items with their persisted prices intact.

        Price masking is a presentation concern handled by the API layer; mutating
        ``unit_cost`` here would write NULL prices on the next commit in this session.
        """
        query: Select[InventoryItem] = select(InventoryItem).where(
            InventoryItem.deleted_at.is_(None)
        )
        if active is not None:
            query = query.where(InventoryItem.is_active.is_(active))
        if item_type is not None:
            query = query.where(InventoryItem.item_type == item_type)
        if search:
            pattern = f"%{search.strip().lower()}%"
            query = query.where(
                or_(
                    func.lower(InventoryItem.name).like(pattern),
                    func.lower(InventoryItem.item_code).like(pattern),
                    func.lower(InventoryItem.category).like(pattern),
                )
            )
        return await self._list_page(
            query.order_by(InventoryItem.name.asc(), InventoryItem.id.asc()), limit, offset
        )

    async def get_item(self, item_id: UUID) -> InventoryItem:
        item = await self.session.scalar(
            select(InventoryItem).where(
                InventoryItem.id == item_id, InventoryItem.deleted_at.is_(None)
            ).with_for_update(read=True)
        )
        if not item:
            raise NotFoundException("Inventory item")
        return item

    async def list_stock(self, item_id: UUID, actor: User) -> list[InventoryLocationStock]:
        return await self.list_stock_for_items([item_id], actor)

    async def list_stock_for_items(
        self, item_ids: list[UUID], actor: User, *, location_id: UUID | None = None,
    ) -> list[InventoryLocationStock]:
        if not item_ids:
            return []
        query = (
            select(InventoryLocationStock)
            .join(StorageLocation, StorageLocation.id == InventoryLocationStock.location_id)
            .where(
                InventoryLocationStock.item_id.in_(item_ids),
                InventoryLocationStock.deleted_at.is_(None),
                StorageLocation.deleted_at.is_(None),
            )
        )
        if location_id is not None:
            query = query.where(StorageLocation.id == location_id)
        project_ids = await self._inventory_project_scope(actor)
        if project_ids is not None:
            if not project_ids:
                return []
            query = query.where(StorageLocation.project_id.in_(project_ids))
        return list(
            (
                await self.session.scalars(query.order_by(InventoryLocationStock.created_at.asc()))
            ).all()
        )

    async def create_asset(self, payload: AssetCreateRequest, actor: User) -> InventoryAsset:
        ensure_permission(actor, PERMISSION_INVENTORY_MANAGE)
        item = await self._get_item(payload.item_id)
        if item.item_type != "asset":
            raise AppException(
                "Assets can only be created for asset-tagged inventory items.",
                status_code=422,
                error_code="ITEM_NOT_ASSET",
            )
        asset = InventoryAsset(**payload.model_dump())
        self.session.add(asset)
        await self._apply_movement(
            MovementCreateRequest(
                item_id=payload.item_id,
                asset_id=None,
                movement_type="receive",
                quantity=Decimal("1"),
                to_location_id=payload.current_location_id,
                notes=f"Asset {payload.asset_tag} registered",
            ),
            actor,
        )
        await self.session.flush()
        await self.session.commit()
        return asset

    async def list_assets(self, actor: User) -> list[InventoryAsset]:
        query = (
            select(InventoryAsset)
            .join(StorageLocation, StorageLocation.id == InventoryAsset.current_location_id)
            .where(
                InventoryAsset.deleted_at.is_(None),
                StorageLocation.deleted_at.is_(None),
            )
        )
        project_ids = await self._inventory_project_scope(actor)
        if project_ids is not None:
            if not project_ids:
                return []
            query = query.where(StorageLocation.project_id.in_(project_ids))
        return list(
            (await self.session.scalars(query.order_by(InventoryAsset.asset_tag.asc()))).all()
        )

    async def create_movement(
        self,
        payload: MovementCreateRequest,
        actor: User,
        *,
        commit: bool = True,
        import_row: tuple[UUID, int] | None = None,
        idempotency_key: str | None = None,
    ) -> InventoryMovement:
        ensure_permission(actor, PERMISSION_INVENTORY_MANAGE)
        return await self._create_movement(
            payload,
            actor,
            commit=commit,
            import_row=import_row,
            idempotency_key=idempotency_key,
        )

    async def _create_movement(
        self,
        payload: MovementCreateRequest,
        actor: User,
        *,
        commit: bool,
        import_row: tuple[UUID, int] | None = None,
        idempotency_key: str | None = None,
    ) -> InventoryMovement:
        """Apply a movement after its caller has established the authorization boundary.

        Public inventory commands use :meth:`create_movement`, which requires
        ``inventory:manage``. The approved-report workflow is the only internal
        caller that uses this helper directly; its report approval authorization
        permits the bounded automatic material consumption side effect.
        """
        if idempotency_key is not None:
            recorded_id = await resolve_or_reserve(
                self.session,
                key=idempotency_key,
                user_id=actor.id,
                route=MOVEMENT_IDEMPOTENCY_ROUTE,
            )
            if recorded_id is not None:
                recorded = await self.session.get(InventoryMovement, recorded_id)
                if recorded is None or any(
                    getattr(recorded, field) != value
                    for field, value in payload.model_dump().items()
                ):
                    raise AppException(
                        "This movement key was already used for a different stock movement.",
                        status_code=409,
                        error_code="MOVEMENT_REPLAY_CONFLICT",
                    )
                return recorded
        movement = await self._apply_movement(payload, actor, import_row=import_row)
        await self.audit.record(
            action=f"inventory.movements.{payload.movement_type}",
            user_id=actor.id,
            entity_type="inventory_items",
            entity_id=payload.item_id,
            new_values=payload.model_dump(mode="json"),
        )
        await self._notify_low_stock_for_movement(payload)
        if idempotency_key is not None:
            await bind(
                self.session,
                key=idempotency_key,
                user_id=actor.id,
                route=MOVEMENT_IDEMPOTENCY_ROUTE,
                resource_type="inventory_movement",
                resource_id=movement.id,
            )
            await self.session.refresh(movement)
        if commit:
            await self.session.commit()
        return movement

    async def _resolve_consumption_lines(
        self, lines: Sequence[_ConsumptionLine], *, lock: bool = True
    ) -> tuple[list[tuple[int, Any, InventoryItem]], list[ErrorDetail]]:
        """Match each line to one consumable catalogue item by code (preferred) or name and unit."""
        candidates = await self._find_consumption_items(
            {self._normalize_consumption_value(line.material_name) for line in lines}, lock=lock
        )
        resolved: list[tuple[int, Any, InventoryItem]] = []
        errors: list[ErrorDetail] = []
        for index, line in enumerate(lines):
            normalized = self._normalize_consumption_value(line.material_name)
            code_matches = [
                item
                for item in candidates
                if item.item_code
                and self._normalize_consumption_value(item.item_code) == normalized
            ]
            selected_matches = code_matches or [
                item
                for item in candidates
                if self._normalize_consumption_value(item.name) == normalized
            ]
            if not selected_matches:
                errors.append(
                    ErrorDetail(field=f"material_consumption[{index}]", message="item_not_found")
                )
                continue
            if len(selected_matches) != 1:
                errors.append(
                    ErrorDetail(field=f"material_consumption[{index}]", message="item_ambiguous")
                )
                continue

            item = selected_matches[0]
            if item.deleted_at is not None or not item.is_active or item.item_type != "consumable":
                errors.append(
                    ErrorDetail(
                        field=f"material_consumption[{index}]", message="item_not_consumable"
                    )
                )
                continue
            if self._normalize_consumption_value(item.unit) != self._normalize_consumption_value(
                line.unit
            ):
                errors.append(
                    ErrorDetail(field=f"material_consumption[{index}]", message="unit_mismatch")
                )
                continue
            if not line.quantity.is_finite() or line.quantity <= 0:
                errors.append(
                    ErrorDetail(field=f"material_consumption[{index}]", message="quantity_invalid")
                )
                continue
            resolved.append((index, line, item))

        return resolved, errors

    async def _project_stock_by_item(
        self, project_id: UUID, item_ids: Sequence[UUID]
    ) -> dict[UUID, list[Decimal]]:
        """Unreserved quantity per active project location, read without locking."""
        if not item_ids:
            return {}
        rows = await self.session.execute(
            select(
                InventoryLocationStock.item_id,
                InventoryLocationStock.on_hand_qty - InventoryLocationStock.reserved_qty,
            )
            .join(StorageLocation, StorageLocation.id == InventoryLocationStock.location_id)
            .where(
                StorageLocation.project_id == project_id,
                StorageLocation.deleted_at.is_(None),
                StorageLocation.is_active.is_(True),
                InventoryLocationStock.deleted_at.is_(None),
                InventoryLocationStock.item_id.in_(list(item_ids)),
            )
        )
        available: dict[UUID, list[Decimal]] = {}
        for item_id, quantity in rows:
            available.setdefault(item_id, []).append(Decimal(quantity))
        return available

    async def check_daily_report_materials(
        self, project_id: UUID, lines: Sequence[_ConsumptionLine]
    ) -> list[ErrorDetail]:
        """
        Report the problems approval would raise for these lines, without locking or posting
        anything, so the engineer can fix them before the report is sent. Stock can still
        change before approval, so this is advice rather than a reservation.
        """
        if not lines:
            return []
        resolved, errors = await self._resolve_consumption_lines(lines, lock=False)
        available = await self._project_stock_by_item(
            project_id, sorted({item.id for _, _, item in resolved}, key=str)
        )
        required: dict[UUID, Decimal] = {}
        for index, line, item in resolved:
            required[item.id] = required.get(item.id, Decimal("0")) + line.quantity
            locations = available.get(item.id)
            if not locations:
                errors.append(
                    ErrorDetail(
                        field=f"material_consumption[{index}]", message="project_stock_missing"
                    )
                )
            elif max(locations) < required[item.id]:
                errors.append(
                    ErrorDetail(
                        field=f"material_consumption[{index}]", message="insufficient_project_stock"
                    )
                )
        return sorted(errors, key=lambda error: error.field or "")

    async def daily_report_material_options(
        self, project_id: UUID, *, search: str | None, limit: int
    ) -> list[dict[str, Any]]:
        """Consumable items stocked at the project's locations, for the report's material picker."""
        stocked = (
            select(InventoryLocationStock.item_id)
            .join(StorageLocation, StorageLocation.id == InventoryLocationStock.location_id)
            .where(
                StorageLocation.project_id == project_id,
                StorageLocation.deleted_at.is_(None),
                StorageLocation.is_active.is_(True),
                InventoryLocationStock.deleted_at.is_(None),
            )
        )
        query = (
            select(InventoryItem)
            .where(
                InventoryItem.deleted_at.is_(None),
                InventoryItem.is_active.is_(True),
                InventoryItem.item_type == "consumable",
                InventoryItem.id.in_(stocked),
            )
            .order_by(InventoryItem.name, InventoryItem.id)
            .limit(limit)
        )
        if search and search.strip():
            term = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{term}%"
            query = query.where(
                or_(
                    InventoryItem.name.ilike(pattern, escape="\\"),
                    InventoryItem.item_code.ilike(pattern, escape="\\"),
                )
            )
        items = list((await self.session.scalars(query)).all())
        available = await self._project_stock_by_item(project_id, [item.id for item in items])
        return [
            {
                "id": item.id,
                "item_code": item.item_code,
                "name": item.name,
                "unit": item.unit,
                "available_quantity": max(available.get(item.id, [Decimal("0")])),
            }
            for item in items
        ]

    async def consume_daily_report_materials(
        self,
        report: DailyReport,
        actor: User,
    ) -> int:
        lines = list(report.material_consumption)
        if not lines:
            return 0

        resolved, errors = await self._resolve_consumption_lines(lines)
        if errors:
            self._raise_daily_report_consumption_error(errors)

        item_ids = sorted({item.id for _, _, item in resolved}, key=str)
        locations = list(
            (
                await self.session.scalars(
                    select(StorageLocation)
                    .where(
                        StorageLocation.project_id == report.project_id,
                        StorageLocation.deleted_at.is_(None),
                        StorageLocation.is_active.is_(True),
                    )
                    .order_by(StorageLocation.id)
                    .with_for_update(read=True)
                )
            ).all()
        )
        location_ids = [location.id for location in locations]
        stocks: list[InventoryLocationStock] = []
        if location_ids:
            stocks = list(
                (
                    await self.session.scalars(
                        select(InventoryLocationStock)
                        .where(
                            InventoryLocationStock.item_id.in_(item_ids),
                            InventoryLocationStock.location_id.in_(location_ids),
                            InventoryLocationStock.deleted_at.is_(None),
                        )
                        .order_by(
                            InventoryLocationStock.item_id,
                            InventoryLocationStock.location_id,
                            InventoryLocationStock.id,
                        )
                        .with_for_update()
                    )
                ).all()
            )

        stocks_by_item: dict[UUID, list[InventoryLocationStock]] = {}
        for stock in stocks:
            stocks_by_item.setdefault(stock.item_id, []).append(stock)
        total_by_item: dict[UUID, Decimal] = {}
        lines_by_item: dict[UUID, list[tuple[int, ReportMaterialConsumption, InventoryItem]]] = {}
        for resolved_line in resolved:
            _, line, item = resolved_line
            total_by_item[item.id] = total_by_item.get(item.id, Decimal("0")) + line.quantity
            lines_by_item.setdefault(item.id, []).append(resolved_line)

        chosen_stock: dict[UUID, InventoryLocationStock] = {}
        for item_id in item_ids:
            item_lines = lines_by_item[item_id]
            item_stocks = stocks_by_item.get(item_id, [])
            if not item_stocks:
                errors.append(
                    ErrorDetail(
                        field=f"material_consumption[{item_lines[0][0]}]",
                        message="project_stock_missing",
                    )
                )
                continue
            required = total_by_item[item_id]
            available_by_stock = {
                stock.id: stock.on_hand_qty - stock.reserved_qty for stock in item_stocks
            }
            sufficient = next(
                (stock for stock in item_stocks if available_by_stock[stock.id] >= required),
                None,
            )
            if sufficient is None:
                maximum_available = max(available_by_stock.values())
                cumulative = Decimal("0")
                failing_index = item_lines[-1][0]
                for index, line, _item in item_lines:
                    cumulative += line.quantity
                    if cumulative > maximum_available:
                        failing_index = index
                        break
                errors.append(
                    ErrorDetail(
                        field=f"material_consumption[{failing_index}]",
                        message="insufficient_project_stock",
                    )
                )
                continue
            chosen_stock[item_id] = sufficient

        if errors:
            self._raise_daily_report_consumption_error(errors)

        consumed = 0
        for _index, line, item in resolved:
            stock = chosen_stock[item.id]
            await self._create_movement(
                MovementCreateRequest(
                    item_id=item.id,
                    movement_type="consume",
                    quantity=line.quantity,
                    from_location_id=stock.location_id,
                    project_id=report.project_id,
                    reference_type="daily_report",
                    reference_id=report.id,
                    notes=f"Daily report consumption: {report.report_number or report.id}",
                ),
                actor,
                commit=False,
            )
            consumed += 1
        await self.audit.record(
            action="inventory.daily_report_consumption_applied",
            user_id=actor.id,
            entity_type="daily_reports",
            entity_id=report.id,
            new_values={"lines_consumed": consumed},
        )
        return consumed

    @staticmethod
    def _normalize_consumption_value(value: str) -> str:
        return value.strip().lower()

    @staticmethod
    def _raise_daily_report_consumption_error(errors: list[ErrorDetail]) -> None:
        raise AppException(
            "Daily report material consumption could not be fulfilled.",
            status_code=409,
            error_code="DAILY_REPORT_MATERIAL_CONSUMPTION_FAILED",
            errors=errors,
        )

    async def list_movements(
        self,
        *,
        actor: User,
        item_id: UUID | None = None,
        location_id: UUID | None = None,
        project_id: UUID | None = None,
        movement_id: UUID | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[InventoryMovement], int]:
        query: Select[InventoryMovement] = select(InventoryMovement).where(
            InventoryMovement.deleted_at.is_(None)
        )
        if movement_id is not None:
            query = query.where(InventoryMovement.id == movement_id)
        if item_id:
            query = query.where(InventoryMovement.item_id == item_id)
        if project_id:
            query = query.where(InventoryMovement.project_id == project_id)
        if location_id:
            query = query.where(
                or_(
                    InventoryMovement.from_location_id == location_id,
                    InventoryMovement.to_location_id == location_id,
                )
            )
        project_ids = await self._inventory_project_scope(actor)
        if project_ids is not None:
            if not project_ids:
                return [], 0
            query = query.where(InventoryMovement.project_id.in_(project_ids))
        return await self._list_page(
            query.order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc()),
            limit,
            offset,
        )

    async def low_stock(self, actor: User | None = None) -> list[InventoryLocationStock]:
        query = (
            select(InventoryLocationStock)
            .join(InventoryItem, InventoryItem.id == InventoryLocationStock.item_id)
            .join(StorageLocation, StorageLocation.id == InventoryLocationStock.location_id)
            .where(
                InventoryLocationStock.deleted_at.is_(None),
                InventoryItem.deleted_at.is_(None),
                StorageLocation.deleted_at.is_(None),
                InventoryItem.reorder_level > 0,
                InventoryLocationStock.on_hand_qty <= InventoryItem.reorder_level,
            )
        )
        if actor is not None:
            project_ids = await self._inventory_project_scope(actor)
            if project_ids is not None:
                if not project_ids:
                    return []
                query = query.where(StorageLocation.project_id.in_(project_ids))
        return list((await self.session.scalars(query.order_by(InventoryItem.name.asc()))).all())

    async def create_material_draft(
        self, payload: MaterialRequestDraftCreate, actor: User
    ) -> MaterialRequest:
        project_id = payload.project_id
        if actor.role not in SUPERVISOR_ROLES:
            raise PermissionDeniedException("create material evidence drafts")
        self._ensure_material_submitter(actor)
        projects = await self._request_projects_query(actor)
        if await self.session.scalar(projects.where(Project.id == project_id)) is None:
            raise NotFoundException("Eligible request project")
        if payload.correction_target_id is not None:
            original = await self._get_material_request(payload.correction_target_id)
            if original.project_id != project_id or original.requester_id != actor.id:
                raise NotFoundException("Material request")
            self._check_material_draft_revision(original, payload.correction_expected_revision)
            if original.status not in {"requested", "approved", "returned", "rejected"}:
                raise AppException(
                    "This request is no longer eligible for correction.",
                    status_code=409,
                    error_code="REQUEST_STATUS_INVALID",
                )
        draft = await self._new_material_request(project_id, actor)
        draft.status = "draft"
        draft.correction_target_id = payload.correction_target_id
        draft.correction_expected_revision = payload.correction_expected_revision
        self.session.add(draft)
        await self.session.flush()
        await self.audit.record(
            action="inventory.requests.drafted",
            user_id=actor.id,
            entity_type="material_requests",
            entity_id=draft.id,
        )
        await self.session.commit()
        return draft

    @staticmethod
    def _check_material_draft_revision(request: MaterialRequest, expected: int | None) -> None:
        if request.revision != expected:
            raise AppException(
                "Refresh the request before editing it.",
                status_code=409,
                error_code="REQUEST_REVISION_CONFLICT",
            )

    async def _editable_material_draft(self, draft_id: UUID, actor: User) -> MaterialRequest:
        self._ensure_material_submitter(actor)
        if not self._material_draft_role(actor):
            raise PermissionDeniedException("edit material evidence drafts")
        draft = await self._get_material_request(draft_id, for_update=True, lock_lines=False)
        if not self._owns_material_draft(draft, actor):
            raise NotFoundException("Material request draft")
        await ensure_project_access(self.session, draft.project_id, actor)
        return draft

    async def save_material_draft(
        self, draft_id: UUID, payload: MaterialDraftSave, actor: User
    ) -> MaterialRequest:
        draft = await self._editable_material_draft(draft_id, actor)
        self._check_material_draft_revision(draft, payload.expected_revision)
        await self._supporting_document_versions(
            payload.payload.supporting_document_ids, draft.project_id, actor
        )
        draft.draft_payload = payload.payload.model_dump(mode="json")
        draft.revision += 1
        await self.session.commit()
        return draft

    async def submit_material_correction_draft(
        self, draft_id: UUID, payload: MaterialRequestResubmitRequest, actor: User
    ) -> MaterialRequest:
        draft = await self._editable_material_draft(draft_id, actor)
        self._check_material_draft_revision(draft, payload.expected_revision)
        if draft.correction_target_id is None or draft.correction_expected_revision is None:
            raise NotFoundException("Material correction draft")
        return await self.resubmit_material_request(
            draft.correction_target_id,
            payload.model_copy(update={"expected_revision": draft.correction_expected_revision}),
            actor,
            correction_draft=draft,
        )

    async def create_material_request(
        self, payload: MaterialRequestSubmitRequest, actor: User
    ) -> MaterialRequest:
        self._ensure_material_submitter(actor)
        request = await self._new_material_request(payload.project_id, actor)
        return await self._submit_material_requirements(request, payload, actor)

    async def _new_material_request(self, project_id: UUID, actor: User) -> MaterialRequest:
        sequence = int(
            await self.session.scalar(text("select nextval('material_request_number_seq')"))
        )
        return MaterialRequest(
            request_number=f"MR-{sequence:05d}",
            project_id=project_id,
            requester_id=actor.id,
            total_estimated_cost=Decimal("0"),
            lines=[],
        )

    async def resubmit_material_request(
        self,
        request_id: UUID,
        payload: MaterialRequestResubmitRequest,
        actor: User,
        *,
        correction_draft: MaterialRequest | None = None,
    ) -> MaterialRequest:
        self._ensure_material_submitter(actor)
        request = await self._get_material_request(request_id, for_update=True, lock_lines=False)
        await ensure_project_access(self.session, request.project_id, actor)
        if request.requester_id != actor.id and actor.role not in COMPANY_RESOURCE_ROLES:
            raise NotFoundException("Material request")
        if request.correction_target_id is not None:
            raise AppException(
                "Submit the correction draft through its correction endpoint.",
                status_code=409,
                error_code="REQUEST_STATUS_INVALID",
            )
        if request.project_id != payload.project_id:
            raise AppException(
                "A corrected request must remain on its original project.",
                status_code=422,
                error_code="REQUEST_PROJECT_INVALID",
            )
        if request.revision != payload.expected_revision:
            raise AppException(
                "Refresh the request before correcting it.",
                status_code=409,
                error_code="REQUEST_REVISION_CONFLICT",
            )
        approved = request.submission_revision is not None and request.status == "approved"
        if approved and not (payload.reason or "").strip():
            raise AppException("A correction reason is required.", status_code=422)
        if not self._material_can_resubmit(request, actor):
            raise AppException(
                "Only returned or rejected requests may be corrected.",
                status_code=409,
                error_code="REQUEST_STATUS_INVALID",
            )
        await ApprovalService(self.session).cancel_material_request_approvals(request.id, actor)
        await self._lock_request_lines(request.id)
        if self._material_has_stock_activity(request):
            raise AppException(
                "A request with stock reservations or issues cannot be amended.",
                status_code=409,
                error_code="REQUEST_HAS_STOCK_ACTIVITY",
            )
        if approved:
            await self.audit.record(
                action="inventory.requests.corrected",
                user_id=actor.id,
                entity_type="material_requests",
                entity_id=request.id,
                comments=(payload.reason or "").strip(),
            )
        for line in request.lines:
            line.deleted_at = utc_now()
        request.revision += 1
        request.requester_id = actor.id
        return await self._submit_material_requirements(
            request, payload, actor, correction_draft=correction_draft
        )

    async def replace_material_remainder(
        self, request_id: UUID, payload: MaterialRequestReplacementRequest, actor: User
    ) -> MaterialRequest:
        ensure_permission(actor, PERMISSION_INVENTORY_MANAGE)
        # A replacement is a new request, so the actor must be able to raise and correct one.
        self._ensure_material_submitter(actor)
        original = await self._get_material_request(request_id, for_update=True, lock_lines=False)
        reason = payload.reason.strip()
        if not reason or original.project_id != payload.project_id:
            raise AppException("Give a reason and retain the original project.", status_code=422)
        if original.revision != payload.expected_revision:
            raise AppException("Refresh the request before replacing it.", status_code=409)
        if original.status not in MATERIAL_REPLACEMENT_STATES:
            raise AppException("This request cannot be replaced.", status_code=409)
        await ApprovalService(self.session).cancel_material_request_approvals(original.id, actor)
        await self._lock_request_lines(original.id)
        if not self._material_has_stock_activity(original):
            raise AppException(
                "Use ordinary correction for a request without stock.", status_code=409
            )
        remaining = {line.item_id: line.quantity - line.issued_quantity for line in original.lines}
        if any(line.quantity > remaining.get(line.item_id, 0) for line in payload.lines):
            raise AppException(
                "Replacement exceeds the original unissued remainder.", status_code=422
            )
        await self._cancel_locked_request(original, actor)
        replacement = await self._new_material_request(original.project_id, actor)
        replacement.previous_id = original.id
        await self.audit.record(
            action="inventory.requests.replaced",
            user_id=actor.id,
            entity_type="material_requests",
            entity_id=original.id,
            comments=reason,
        )
        return await self._submit_material_requirements(replacement, payload, actor)

    @staticmethod
    def _can_submit_material(actor: User) -> bool:
        return actor.role in SUPERVISOR_ROLES | COMPANY_RESOURCE_ROLES | {ROLE_QUANTITY_SURVEYOR}

    @classmethod
    def _ensure_material_submitter(cls, actor: User) -> None:
        ensure_permission(actor, PERMISSION_INVENTORY_VIEW)
        if not cls._can_submit_material(actor):
            raise PermissionDeniedException("submit material requests")

    @staticmethod
    def _material_draft_role(actor: User) -> bool:
        return actor.role in SUPERVISOR_ROLES | COMPANY_RESOURCE_ROLES

    @staticmethod
    def _owns_material_draft(request: MaterialRequest, actor: User) -> bool:
        return request.status == "draft" and request.requester_id == actor.id

    @staticmethod
    def _material_can_resubmit(request: MaterialRequest, actor: User) -> bool:
        return (
            request.status in {"approved", "returned", "rejected"}
            or (request.status == "requested" and request.submission_revision is None)
            or (InventoryService._owns_material_draft(request, actor)
                and actor.role in SUPERVISOR_ROLES)
        )

    @staticmethod
    def _material_has_stock_activity(request: MaterialRequest) -> bool:
        return any(line.reserved_quantity or line.issued_quantity for line in request.lines)

    async def _supporting_document_versions(
        self, document_ids: list[UUID], project_id: UUID, actor: User
    ) -> dict[str, int]:
        versions = {}
        for document_id in document_ids:
            document = await DocumentService(self.session).get(document_id, actor)
            if document.project_id != project_id or document.active_version is None:
                raise NotFoundException("Project supporting document")
            versions[str(document.id)] = document.active_version
        return versions

    async def _submit_material_requirements(
        self,
        request: MaterialRequest,
        payload: MaterialRequestSubmitRequest,
        actor: User,
        *,
        correction_draft: MaterialRequest | None = None,
    ) -> MaterialRequest:
        projects = await self._request_projects_query(actor)
        project = await self.session.scalar(projects.where(Project.id == payload.project_id))
        if project is None:
            raise NotFoundException("Eligible request project")
        location = await self.session.scalar(
            select(StorageLocation).where(
                StorageLocation.id == payload.from_location_id,
                StorageLocation.deleted_at.is_(None),
                StorageLocation.is_active.is_(True),
                or_(StorageLocation.project_id.is_(None), StorageLocation.project_id == project.id),
            )
        )
        if location is None:
            raise NotFoundException("Eligible request source location")
        evidence_versions = await self._supporting_document_versions(
            payload.requirements.supporting_document_ids, project.id, actor
        )
        approvals = ApprovalService(self.session)
        engineer = await approvals.require_project_reviewer(
            project.id, MATERIAL_STAGE_ROLES[1], excluded_user_ids={actor.id}
        )
        # A GPM may fill the technical stage, so the manager must be selected separately.
        manager = await approvals.require_project_reviewer(
            project.id, MATERIAL_STAGE_ROLES[2], excluded_user_ids={actor.id, engineer.id}
        )
        processor_id = await self.session.scalar(
            select(User.id)
            .join(ProjectMember, ProjectMember.user_id == User.id)
            .where(
                ProjectMember.project_id == project.id,
                ProjectMember.deleted_at.is_(None),
                User.role == ROLE_ADMINISTRATIVE_EXECUTIVE,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
            .order_by(ProjectMember.assigned_at, User.id)
            .limit(1)
        )
        submission_revision = (request.submission_revision or 0) + 1
        request.submission_revision = submission_revision
        request.from_location_id = location.id
        request.status = "pending_engineer"
        request.draft_payload = None
        request.notes = payload.notes
        request.total_estimated_cost = Decimal("0")
        self.session.add(request)
        await self.session.flush()
        total = Decimal("0")
        valuation_complete = True
        line_snapshots = []
        for line_payload in payload.lines:
            item = await self._get_item(line_payload.item_id)
            if not item.is_active:
                raise AppException(
                    "Select an active inventory item.", status_code=422, error_code="ITEM_INACTIVE"
                )
            if item.unit_cost is None:
                valuation_complete = False
            else:
                total += item.unit_cost * line_payload.quantity
            self.session.add(
                MaterialRequestLine(
                    request_id=request.id,
                    item_id=item.id,
                    quantity=line_payload.quantity,
                    unit_cost=item.unit_cost,
                )
            )
            line_snapshots.append(
                {
                    **line_payload.model_dump(mode="json"),
                    "name": item.name,
                    "unit": item.unit,
                }
            )
        if total > MAX_MONEY:
            raise AppException(
                "Material request total exceeds the allowed amount.",
                status_code=422,
                error_code="MATERIAL_REQUEST_AMOUNT_TOO_LARGE",
            )
        # Keep the known subtotal for internal reconciliation; response
        # projections must not present it as a complete estimate.
        request.total_estimated_cost = total
        snapshot = payload.model_dump(mode="json", exclude={"expected_revision", "reason"})
        snapshot["lines"] = line_snapshots
        snapshot["evidence_versions"] = evidence_versions
        snapshot["valuation_complete"] = valuation_complete
        snapshot["valuation_status"] = "complete" if valuation_complete else "incomplete"
        evidence_owner_id = correction_draft.id if correction_draft else request.id
        snapshot["evidence_file_ids"] = [
            str(file_id)
            for file_id in await self.session.scalars(
                select(Photo.id)
                .where(
                    Photo.entity_type == "material_request",
                    Photo.entity_id == evidence_owner_id,
                    Photo.deleted_at.is_(None),
                )
                .order_by(Photo.id)
            )
        ]
        if correction_draft is not None:
            await self.session.execute(
                update(Photo)
                .where(
                    Photo.entity_type == "material_request",
                    Photo.entity_id == correction_draft.id,
                    Photo.deleted_at.is_(None),
                )
                .values(entity_id=request.id)
            )
            correction_draft.deleted_at = utc_now()
        submission = MaterialRequestSubmission(
            request_id=request.id,
            submission_revision=submission_revision,
            submitted_by=actor.id,
            engineer_id=engineer.id,
            manager_id=manager.id,
            processor_id=processor_id,
            requirements=snapshot,
        )
        self.session.add(submission)
        await self.session.flush()
        await approvals.create_approval(
            ApprovalCreateRequest(
                request_type="material_request",
                request_id=request.id,
                project_id=request.project_id,
                title=f"{request.request_number} · Technical verification",
                amount=total if valuation_complete else None,
                comments=payload.notes,
            ),
            actor,
            commit=False,
            internal=True,
            material_submission=submission,
        )
        await self.audit.record(
            action="inventory.requests.submitted",
            user_id=actor.id,
            entity_type="material_requests",
            entity_id=request.id,
            new_values={"submission_revision": submission_revision, "revision": request.revision},
        )
        request_id = request.id
        await self.session.commit()
        self.session.expire(request, ["lines"])
        return await self._get_material_request(request_id)

    async def material_submission_history(
        self, request_id: UUID, actor: User
    ) -> tuple[list[MaterialRequestSubmission], list[Approval]]:
        ensure_permission(actor, PERMISSION_INVENTORY_VIEW)
        request = await self._get_material_request(request_id)
        if request.status == "draft" and request.requester_id != actor.id:
            raise NotFoundException("Material request")
        if not has_permission(actor, PERMISSION_INVENTORY_MANAGE):
            await ensure_project_access(self.session, request.project_id, actor)
        submissions = await self.session.scalars(
            select(MaterialRequestSubmission)
            .where(MaterialRequestSubmission.request_id == request.id)
            .order_by(MaterialRequestSubmission.submission_revision.desc())
        )
        decisions = await self.session.scalars(
            select(Approval)
            .where(
                Approval.request_type == "material_request",
                Approval.request_id == request.id,
                Approval.submission_revision.is_not(None),
                Approval.deleted_at.is_(None),
            )
            .order_by(Approval.submission_revision.desc(), Approval.step_order.asc())
        )
        return list(submissions), list(decisions)

    async def _ensure_material_fulfillment(
        self, request: MaterialRequest, actor: User, *, check_decisions: bool = True
    ) -> None:
        managing = has_permission(actor, PERMISSION_INVENTORY_MANAGE)
        if not managing:
            if actor.role != ROLE_ADMINISTRATIVE_EXECUTIVE:
                raise PermissionDeniedException("fulfill material requests")
            await ApprovalService(self.session).require_project_reviewer(
                request.project_id,
                ROLE_ADMINISTRATIVE_EXECUTIVE,
                approver_id=actor.id,
                excluded_user_ids=set(),
            )
        if not check_decisions and managing:
            return
        submissions, decisions = await self._material_fulfillment_context(
            [request], include_decisions=check_decisions,
        )
        if not self._can_process_material(actor, submissions.get(request.id)):
            raise PermissionDeniedException("fulfill this material request")
        if not check_decisions or self._material_approvals_recorded(
            submissions.get(request.id), decisions[request.id]
        ):
            return
        raise AppException(
            "Every required approval of the current material submission must be recorded.",
            status_code=409,
            error_code="MATERIAL_APPROVALS_REQUIRED",
        )

    @staticmethod
    def _can_process_material(actor: User, submission: MaterialRequestSubmission | None) -> bool:
        return has_permission(actor, PERMISSION_INVENTORY_MANAGE) or (
            actor.role == ROLE_ADMINISTRATIVE_EXECUTIVE
            and submission is not None
            and submission.processor_id == actor.id
        )

    @staticmethod
    def _material_approvals_recorded(
        submission: MaterialRequestSubmission | None, decisions: list[tuple[int, UUID]]
    ) -> bool:
        if submission is None:
            return False
        stages = frozen_material_stages(submission)
        required = [
            (stage, actor_id) for stage, actor_id in decisions
            if stage in stages and actor_id != submission.submitted_by
        ]
        return bool(stages) and (
            len(required) == len(stages)
            and {stage for stage, _ in required} == set(stages)
            and len({actor_id for _, actor_id in required}) == len(stages)
        )

    async def _material_fulfillment_context(
        self, requests: list[MaterialRequest], *, include_decisions: bool = True
    ) -> tuple[dict[UUID, MaterialRequestSubmission], dict[UUID, list[tuple[int, UUID]]]]:
        keys = [(row.id, row.submission_revision) for row in requests
                if row.submission_revision is not None]
        decisions: dict[UUID, list[tuple[int, UUID]]] = defaultdict(list)
        if not keys:
            return {}, decisions
        submissions = {
            row.request_id: row
            for row in await self.session.scalars(
                select(MaterialRequestSubmission).where(
                    tuple_(MaterialRequestSubmission.request_id,
                           MaterialRequestSubmission.submission_revision).in_(keys),
                )
            )
        }
        if submissions and include_decisions:
            rows = await self.session.execute(
                select(Approval.request_id, Approval.step_order, Approval.decided_by).where(
                    Approval.request_type == "material_request",
                    tuple_(Approval.request_id, Approval.submission_revision).in_(keys),
                    Approval.status == "approved",
                    Approval.deleted_at.is_(None),
                    Approval.decided_by.is_not(None),
                )
            )
            for request_id, stage, actor_id in rows:
                if actor_id is not None:
                    decisions[request_id].append((stage, actor_id))
        return submissions, decisions

    async def material_request_actions(
        self, requests: list[MaterialRequest], actor: User
    ) -> dict[UUID, list[MaterialRequestAction]]:
        """Project record actions after the caller has authorized the listing or write."""
        if not requests or not has_permission(actor, PERMISSION_INVENTORY_VIEW):
            return {}
        managing = has_permission(actor, PERMISSION_INVENTORY_MANAGE)
        active_projects = set(await self.session.scalars(
            select(Project.id).where(
                Project.id.in_({row.project_id for row in requests}),
                Project.status == "active",
                Project.deleted_at.is_(None),
            )
        ))
        target_ids = {
            row.correction_target_id for row in requests
            if row.correction_target_id is not None and self._owns_material_draft(row, actor)
        }
        correction_targets = {}
        if target_ids:
            correction_targets = {
                row.id: row for row in await self.session.scalars(
                    select(MaterialRequest)
                    .where(
                        MaterialRequest.id.in_(target_ids),
                        MaterialRequest.deleted_at.is_(None),
                    )
                    .options(selectinload(MaterialRequest.lines))
                )
            }
        scoped_projects = (
            set(await accessible_project_ids(self.session, actor) or [])
            if actor.role == ROLE_ADMINISTRATIVE_EXECUTIVE else set()
        )
        fulfillment = [
            row for row in requests if row.status in MATERIAL_FULFILLMENT_STATES
            and (managing or row.project_id in scoped_projects)
        ]
        submissions, decisions = await self._material_fulfillment_context(fulfillment)
        actions: dict[UUID, list[MaterialRequestAction]] = {}
        for row in requests:
            allowed: list[MaterialRequestAction] = []
            if managing and row.status not in {"issued", "cancelled"}:
                allowed.append("cancel")
            own_draft = self._owns_material_draft(row, actor) and self._material_draft_role(actor)
            if own_draft:
                allowed.append("save_draft")
            if row.project_id in active_projects:
                target = (correction_targets.get(row.correction_target_id)
                          if row.correction_target_id is not None else None)
                if (
                    own_draft
                    and target is not None
                    and target.correction_target_id is None
                    and target.project_id == row.project_id
                    and target.revision == row.correction_expected_revision
                    and (target.requester_id == actor.id or actor.role in COMPANY_RESOURCE_ROLES)
                    and self._material_can_resubmit(target, actor)
                    and not self._material_has_stock_activity(target)
                ):
                    allowed.append("submit_correction")
                if (
                    managing
                    and self._can_submit_material(actor)
                    and row.status in MATERIAL_REPLACEMENT_STATES
                    and self._material_has_stock_activity(row)
                    and any(line.quantity > line.issued_quantity for line in row.lines)
                ):
                    allowed.append("replace_remainder")
                elif (
                    self._can_submit_material(actor)
                    and (row.requester_id == actor.id or actor.role in COMPANY_RESOURCE_ROLES)
                    and row.correction_target_id is None
                    and self._material_can_resubmit(row, actor)
                    and not self._material_has_stock_activity(row)
                ):
                    allowed.append("resubmit")
            if (
                row.status in MATERIAL_FULFILLMENT_STATES
                and (managing or row.project_id in scoped_projects)
                and self._can_process_material(actor, submissions.get(row.id))
                and self._material_approvals_recorded(submissions.get(row.id), decisions[row.id])
            ):
                if any(line.quantity > line.issued_quantity + line.reserved_quantity
                       for line in row.lines):
                    allowed.append("reserve")
                if any(line.reserved_quantity > 0 and line.quantity > line.issued_quantity
                       for line in row.lines):
                    allowed.append("issue")
            actions[row.id] = allowed
        return actions

    async def _request_projects_query(self, actor: User) -> Select[Project]:
        if not has_permission(actor, PERMISSION_INVENTORY_VIEW):
            raise AppException(
                "You cannot create material requests.",
                status_code=403,
                error_code="REQUEST_CREATE_FORBIDDEN",
            )
        query = select(Project).where(Project.deleted_at.is_(None), Project.status == "active")
        ids = await self._inventory_project_scope(actor)
        if ids is not None:
            query = query.where(Project.id.in_(ids))
        return query

    async def list_request_projects(
        self,
        actor: User,
        *,
        search: str | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Project], int]:
        query = await self._request_projects_query(actor)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            query = query.where(or_(Project.code.ilike(pattern), Project.name.ilike(pattern)))
        return await self._list_page(query.order_by(Project.name, Project.id), limit, offset)

    async def list_material_requests(
        self,
        actor: User,
        *,
        request_id: UUID | None = None,
        limit: int | None = None,
        offset: int = 0,
        search: str | None = None,
        project_id: UUID | None = None,
        status: str | None = None,
        status_group: Literal["open", "closed"] | None = None,
        stage: str | None = None,
        urgency: str | None = None,
        required_from: date | None = None,
        required_to: date | None = None,
        sort: str = "newest",
    ) -> tuple[list[MaterialRequest], int]:
        query = (
            select(MaterialRequest)
            .where(
                MaterialRequest.deleted_at.is_(None),
                self._material_parent_exists(),
                or_(MaterialRequest.status != "draft", MaterialRequest.requester_id == actor.id),
            )
            .options(
                selectinload(MaterialRequest.lines).selectinload(MaterialRequestLine.item)
            )
        )
        if request_id:
            query = query.where(MaterialRequest.id == request_id)
        project_ids = await self._inventory_project_scope(actor)
        if project_ids is not None:
            if not project_ids:
                return [], 0
            query = query.where(MaterialRequest.project_id.in_(project_ids))
        if request_id is None:
            invalid_date_range = (
                required_from is not None
                and required_to is not None
                and required_from > required_to
            )
            if invalid_date_range:
                raise AppException(
                    "The required delivery date range is invalid.",
                    status_code=422,
                    error_code="DATE_RANGE_INVALID",
                )
            if project_id is not None:
                query = query.where(MaterialRequest.project_id == project_id)
            if search and search.strip():
                # People quote the request number printed on the PDF or the project code.
                term = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                pattern = f"%{term}%"
                matching_projects = select(Project.id).where(
                    or_(
                        Project.code.ilike(pattern, escape="\\"),
                        Project.name.ilike(pattern, escape="\\"),
                    )
                )
                query = query.where(
                    or_(
                        MaterialRequest.request_number.ilike(pattern, escape="\\"),
                        MaterialRequest.project_id.in_(matching_projects),
                    )
                )
            if status is not None:
                query = query.where(MaterialRequest.status == status)
            if status_group is not None:
                query = query.where(
                    MaterialRequest.status.in_(MATERIAL_REQUEST_STATUS_GROUPS[status_group])
                )
            stage_statuses = {
                "drafts": {"draft"},
                "awaiting_review": {
                    "pending_engineer", "pending_gpm", "pending_operations", "pending_md"
                },
                "returned": {"returned"},
                "approved": {"approved"},
                "partially_fulfilled": {"partially_reserved", "partially_issued"},
                "completed": {"issued"},
            }
            if stage is not None:
                query = query.where(MaterialRequest.status.in_(stage_statuses[stage]))

            needs_snapshot_filters = (
                urgency is not None
                or required_from is not None
                or required_to is not None
                or sort == "required_date_asc"
            )
            if needs_snapshot_filters:
                query = query.outerjoin(
                    MaterialRequestSubmission,
                    and_(
                        MaterialRequestSubmission.request_id == MaterialRequest.id,
                        MaterialRequestSubmission.submission_revision
                        == MaterialRequest.submission_revision,
                    ),
                )
            required_date_value = func.coalesce(
                MaterialRequest.draft_payload["required_date"].as_string(),
                MaterialRequestSubmission.requirements["requirements"]["required_date"].as_string()
                if needs_snapshot_filters
                else None,
            )
            urgency_value = func.coalesce(
                MaterialRequest.draft_payload["urgency"].as_string(),
                MaterialRequestSubmission.requirements["requirements"]["urgency"].as_string()
                if needs_snapshot_filters
                else None,
            )
            if urgency is not None:
                query = query.where(urgency_value == urgency)
            if required_from is not None:
                query = query.where(required_date_value >= required_from.isoformat())
            if required_to is not None:
                query = query.where(required_date_value <= required_to.isoformat())
            if sort == "required_date_asc":
                query = query.order_by(
                    required_date_value.asc().nulls_last(),
                    MaterialRequest.created_at.desc(),
                    MaterialRequest.id.desc(),
                )
            else:
                query = query.order_by(MaterialRequest.created_at.desc(), MaterialRequest.id.desc())
        else:
            # A request-ID link resolves its authorized record independently of list filters.
            query = query.order_by(MaterialRequest.created_at.desc(), MaterialRequest.id.desc())
        return await self._list_page(query, limit, offset)

    async def material_request_context(
        self, requests: list[MaterialRequest]
    ) -> dict[UUID, dict[str, str | None]]:
        """Return register labels for requests that the caller already listed in scope."""
        if not requests:
            return {}
        project_ids = {request.project_id for request in requests}
        projects = {
            row.id: row
            for row in await self.session.execute(
                select(Project.id, Project.code, Project.name).where(Project.id.in_(project_ids))
            )
        }
        keys = [
            (request.id, request.submission_revision)
            for request in requests
            if request.submission_revision is not None
        ]
        requirements: dict[UUID, dict] = {}
        if keys:
            rows = await self.session.execute(
                select(
                    MaterialRequestSubmission.request_id, MaterialRequestSubmission.requirements
                ).where(
                    tuple_(
                        MaterialRequestSubmission.request_id,
                        MaterialRequestSubmission.submission_revision,
                    ).in_(keys)
                )
            )
            requirements = {
                row.request_id: (row.requirements or {}).get("requirements") or {} for row in rows
            }
        context: dict[UUID, dict[str, str | None]] = {}
        for request in requests:
            project = projects.get(request.project_id)
            submitted = requirements.get(request.id, {})
            draft = request.draft_payload or {}
            context[request.id] = {
                "project_code": project.code if project else None,
                "project_name": project.name if project else None,
                "urgency": _optional_text(submitted.get("urgency") or draft.get("urgency")),
                "required_date": _optional_text(
                    submitted.get("required_date") or draft.get("required_date")
                ),
            }
        return context

    async def _inventory_project_scope(self, actor: User) -> list[UUID] | None:
        return await inventory_project_ids(self.session, actor)

    async def _list_page[T](
        self, query: Select[T], limit: int | None, offset: int
    ) -> tuple[list[T], int]:
        if limit is None and not offset:
            rows = list(await self.session.scalars(query))
            return rows, len(rows)
        count = select(func.count()).select_from(query.order_by(None).subquery())
        total = await self.session.scalar(count)
        page_rows = await self.session.scalars(query.limit(limit or 100).offset(offset))
        return list(page_rows), int(total or 0)

    async def reserve_request(self, request_id: UUID, actor: User) -> MaterialRequest:
        request = await self._get_material_request(request_id, for_update=True)
        await self._ensure_material_fulfillment(request, actor)
        if request.status != "approved":
            raise AppException(
                "Only approved material requests can be reserved.",
                status_code=409,
                error_code="REQUEST_STATUS_INVALID",
            )
        for line in sorted(request.lines, key=lambda line: (line.item_id, line.id)):
            # ``reserved_quantity`` tracks only what is reserved and NOT yet issued, so
            # re-reserving a partially issued request must not reserve the issued part again.
            remaining = line.quantity - line.reserved_quantity - line.issued_quantity
            if remaining <= 0:
                continue
            await self._reserve_stock(line.item_id, request.from_location_id, remaining)
            line.reserved_quantity += remaining
            self.session.add(
                InventoryMovement(
                    item_id=line.item_id,
                    movement_type="reserve",
                    quantity=remaining,
                    from_location_id=request.from_location_id,
                    project_id=request.project_id,
                    reference_type="material_request",
                    reference_id=request.id,
                    handled_by=actor.id,
                )
            )
        request.status = "reserved"
        request.revision += 1
        await self.session.commit()
        return request

    async def issue_request(self, request_id: UUID, actor: User) -> MaterialRequest:
        request = await self._get_material_request(request_id, for_update=True)
        await self._ensure_material_fulfillment(request, actor)
        if request.status not in {"reserved", "partially_issued"}:
            raise AppException(
                "Only reserved material requests can be issued.",
                status_code=409,
                error_code="REQUEST_STATUS_INVALID",
            )
        fully_issued = True
        for line in sorted(request.lines, key=lambda line: (line.item_id, line.id)):
            remaining = line.quantity - line.issued_quantity
            if remaining <= 0:
                continue
            stock = await self._get_stock(line.item_id, request.from_location_id, for_update=True)
            if (
                line.reserved_quantity < remaining
                or stock.reserved_qty < remaining
                or stock.on_hand_qty < remaining
            ):
                fully_issued = False
                continue
            stock.reserved_qty -= remaining
            stock.on_hand_qty -= remaining
            await self._notify_low_stock(
                item_id=line.item_id,
                location_id=request.from_location_id,
                project_id=request.project_id,
            )
            line.issued_quantity += remaining
            # Issuing consumes the reservation: keep the line invariant
            # reserved_quantity == quantity - issued_quantity (floored at zero).
            line.reserved_quantity = max(Decimal("0"), line.reserved_quantity - remaining)
            self.session.add(
                InventoryMovement(
                    item_id=line.item_id,
                    movement_type="issue",
                    quantity=remaining,
                    from_location_id=request.from_location_id,
                    project_id=request.project_id,
                    reference_type="material_request",
                    reference_id=request.id,
                    handled_by=actor.id,
                )
            )
        request.status = "issued" if fully_issued else "partially_issued"
        request.revision += 1
        await self.session.commit()
        return request

    async def cancel_request(self, request_id: UUID, actor: User) -> MaterialRequest:
        ensure_permission(actor, PERMISSION_INVENTORY_MANAGE)
        request = await self._get_material_request(request_id, for_update=True, lock_lines=False)
        if request.status == "issued":
            raise AppException(
                "Material request cannot be cancelled.",
                status_code=409,
                error_code="REQUEST_STATUS_INVALID",
            )
        await ApprovalService(self.session).cancel_material_request_approvals(request.id, actor)
        if request.status == "cancelled":
            await self.session.commit()
            return request
        await self._lock_request_lines(request.id)
        await self._cancel_locked_request(request, actor)
        await self.session.commit()
        return request

    async def _cancel_locked_request(self, request: MaterialRequest, actor: User) -> None:
        for line in sorted(request.lines, key=lambda line: (line.item_id, line.id)):
            if line.reserved_quantity > 0:
                stock = await self._get_stock(
                    line.item_id,
                    request.from_location_id,
                    for_update=True,
                )
                # Legacy lines can still include the portion already issued.
                # The stock pool also includes reservations for other requests.
                unissued = max(Decimal("0"), line.quantity - line.issued_quantity)
                available_reservation = max(Decimal("0"), stock.reserved_qty)
                release = min(line.reserved_quantity, unissued, available_reservation)
                stock.reserved_qty -= release
                line.reserved_quantity = Decimal("0")
        request.status = "cancelled"
        request.revision += 1
        await self.audit.record(
            action="inventory.requests.cancelled",
            user_id=actor.id,
            entity_type="material_requests",
            entity_id=request.id,
        )

    async def fulfill_quantities(
        self,
        request_id: UUID,
        actor: User,
        command: MaterialQuantityCommand,
        *,
        action: Literal["reserve", "issue"],
        key: str,
    ) -> MaterialRequestResponse:
        ensure_permission(actor, PERMISSION_INVENTORY_VIEW)
        route = f"inventory.requests.{action}"
        amounts = {line.line_id: line.quantity for line in command.lines}
        payload = "|".join(
            [
                str(request_id),
                str(command.expected_revision),
                *(f"{line_id}:{amount:.3f}" for line_id, amount in sorted(amounts.items())),
            ]
        )
        fingerprint = sha256(payload.encode()).hexdigest()
        replay = await resolve_or_reserve(self.session, key=key, user_id=actor.id, route=route)
        record = await self.session.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.key == key,
                IdempotencyRecord.user_id == actor.id,
                IdempotencyRecord.route == route,
            )
        )
        assert record is not None
        if replay is not None:
            request = await self._get_material_request(
                request_id, for_update=True, lock_lines=False
            )
            await self._ensure_material_fulfillment(request, actor, check_decisions=False)
            if record.request_fingerprint != fingerprint or record.response_json is None:
                raise AppException(
                    "This command key was used for different quantities.",
                    status_code=409,
                    error_code="REQUEST_REPLAY_CONFLICT",
                )
            receipt = MaterialRequestResponse.model_validate(record.response_json)
            if receipt.revision == request.revision:
                actions = await self.material_request_actions([request], actor)
                receipt.allowed_actions = actions.get(request.id, [])
            return receipt

        request = await self._get_material_request(request_id, for_update=True)
        await self._ensure_material_fulfillment(request, actor)
        if request.revision != command.expected_revision:
            raise AppException(
                "Refresh the request before making further changes.",
                status_code=409,
                error_code="REQUEST_REVISION_CONFLICT",
            )
        if request.status not in MATERIAL_FULFILLMENT_STATES:
            raise AppException(
                "This material request is no longer eligible for fulfillment.",
                status_code=409,
                error_code="REQUEST_STATUS_INVALID",
            )

        lines = [line for line in request.lines if line.deleted_at is None]
        selected = sorted(
            (line for line in lines if line.id in amounts), key=lambda line: (line.item_id, line.id)
        )
        if len(selected) != len(amounts):
            raise AppException(
                "Every selected line must belong to this request.",
                status_code=422,
                error_code="REQUEST_LINE_INVALID",
            )
        stocks: dict[UUID, InventoryLocationStock] = {}
        allocated: dict[UUID, Decimal] = {}
        for line in selected:
            if line.item_id not in stocks:
                stocks[line.item_id] = await self._get_stock(
                    line.item_id, request.from_location_id, for_update=True
                )
            stock = stocks[line.item_id]
            quantity = amounts[line.id]
            prior = allocated.get(line.item_id, Decimal("0"))
            outstanding = line.quantity - line.issued_quantity
            if action == "reserve":
                allowed = min(
                    outstanding - line.reserved_quantity,
                    stock.on_hand_qty - stock.reserved_qty - prior,
                )
            else:
                allowed = min(
                    outstanding,
                    line.reserved_quantity,
                    stock.reserved_qty - prior,
                    stock.on_hand_qty - prior,
                )
            if quantity > allowed:
                raise AppException(
                    "A selected quantity exceeds the line or available stock balance.",
                    status_code=409,
                    error_code="REQUEST_QUANTITY_UNAVAILABLE",
                )
            allocated[line.item_id] = prior + quantity

        for line in selected:
            quantity = amounts[line.id]
            stock = stocks[line.item_id]
            if action == "reserve":
                stock.reserved_qty += quantity
                line.reserved_quantity += quantity
            else:
                stock.reserved_qty -= quantity
                stock.on_hand_qty -= quantity
                line.reserved_quantity -= quantity
                line.issued_quantity += quantity
            self.session.add(
                InventoryMovement(
                    item_id=line.item_id,
                    movement_type=action,
                    quantity=quantity,
                    from_location_id=request.from_location_id,
                    project_id=request.project_id,
                    reference_type="material_request",
                    reference_id=request.id,
                    handled_by=actor.id,
                )
            )
        if action == "issue":
            for item_id in stocks:
                await self._notify_low_stock(
                    item_id=item_id,
                    location_id=request.from_location_id,
                    project_id=request.project_id,
                )
        if all(line.issued_quantity == line.quantity for line in lines):
            request.status = "issued"
        elif any(line.issued_quantity > 0 for line in lines):
            request.status = "partially_issued"
        elif all(line.reserved_quantity == line.quantity for line in lines):
            request.status = "reserved"
        else:
            request.status = "partially_reserved"
        request.revision += 1
        await self.audit.record(
            action=f"inventory.requests.{action}",
            user_id=actor.id,
            entity_type="material_requests",
            entity_id=request.id,
            new_values={"revision": request.revision, "status": request.status},
        )
        response = MaterialRequestResponse.model_validate(request)
        record.resource_type = "material_request"
        record.resource_id = request.id
        record.request_fingerprint = fingerprint
        record.response_json = response.model_dump(mode="json", exclude={"allowed_actions"})
        await self.session.flush()
        response.allowed_actions = (await self.material_request_actions([request], actor)).get(
            request.id, []
        )
        await self.session.commit()
        return response

    async def _apply_movement(
        self,
        payload: MovementCreateRequest,
        actor: User,
        *,
        import_row: tuple[UUID, int] | None = None,
        registration: InventoryRegistration | None = None,
    ) -> InventoryMovement:
        if payload.reference_type == "material_request":
            raise AppException(
                "Use the material request workflow to post request stock movements.",
                status_code=409,
                error_code="MATERIAL_REQUEST_WORKFLOW_REQUIRED",
            )
        if payload.reference_type == "inventory_registration" and (
            registration is None
            or registration.id != payload.reference_id
            or registration.reviewer_id != actor.id
            or registration.status != "pending_engineer"
        ):
            raise PermissionDeniedException("receive an inventory registration")
        await self._get_item(payload.item_id)
        if payload.movement_type == "receive":
            if not payload.to_location_id:
                raise AppException("Receive requires destination.", status_code=422)
            destination_id = await self.session.scalar(
                select(StorageLocation.id)
                .where(
                    StorageLocation.id == payload.to_location_id,
                    StorageLocation.deleted_at.is_(None),
                    StorageLocation.is_active.is_(True),
                )
                .with_for_update(read=True)
            )
            if destination_id is None:
                raise NotFoundException("Eligible receipt destination")
            stock = await self._get_or_create_stock(payload.item_id, destination_id)
            stock.on_hand_qty += payload.quantity
        elif payload.movement_type == "transfer":
            if not payload.from_location_id or not payload.to_location_id:
                raise AppException("Transfer requires source and destination.", status_code=422)
            if payload.from_location_id == payload.to_location_id:
                raise AppException(
                    "Choose different source and destination locations.",
                    status_code=422,
                    error_code="TRANSFER_SAME_LOCATION",
                )
            active_locations = set(
                await self.session.scalars(
                    select(StorageLocation.id)
                    .where(
                        StorageLocation.id.in_([payload.from_location_id, payload.to_location_id]),
                        StorageLocation.deleted_at.is_(None),
                        StorageLocation.is_active.is_(True),
                    )
                    .order_by(StorageLocation.id)
                    .with_for_update(read=True)
                )
            )
            if len(active_locations) != 2:
                raise NotFoundException("Eligible transfer location")
            asset = await self._lock_transfer_asset(payload) if payload.asset_id else None
            first_loc = sorted([str(payload.from_location_id), str(payload.to_location_id)])[0]

            if first_loc == str(payload.from_location_id):
                await self._decrease_available(
                    payload.item_id, payload.from_location_id, payload.quantity
                )
                destination = await self._get_or_create_stock(
                    payload.item_id, payload.to_location_id
                )
                destination.on_hand_qty += payload.quantity
            else:
                destination = await self._get_or_create_stock(
                    payload.item_id, payload.to_location_id
                )
                destination.on_hand_qty += payload.quantity
                await self._decrease_available(
                    payload.item_id, payload.from_location_id, payload.quantity
                )
            if asset:
                asset.current_location_id = payload.to_location_id
        elif payload.movement_type == "return":
            if not payload.to_location_id:
                raise AppException("Return requires destination.", status_code=422)
            stock = await self._get_or_create_stock(payload.item_id, payload.to_location_id)
            stock.on_hand_qty += payload.quantity
        elif payload.movement_type in STOCK_OUT_TYPES:
            if not payload.from_location_id:
                raise AppException("Outgoing movement requires source.", status_code=422)
            await self._decrease_available(
                payload.item_id, payload.from_location_id, payload.quantity
            )
        elif payload.movement_type == "adjustment":
            if not payload.to_location_id:
                raise AppException("Adjustment requires target location.", status_code=422)
            # _get_or_create_stock already holds an advisory lock plus FOR UPDATE on the row.
            stock = await self._get_or_create_stock(payload.item_id, payload.to_location_id)
            if payload.quantity < 0 and stock.on_hand_qty + payload.quantity < stock.reserved_qty:
                raise AppException(
                    "Adjustment would consume reserved stock.",
                    status_code=409,
                    error_code="INSUFFICIENT_STOCK",
                )
            stock.on_hand_qty += payload.quantity
        elif payload.movement_type == "reserve":
            if not payload.from_location_id:
                raise AppException("Reservation requires source.", status_code=422)
            await self._reserve_stock(payload.item_id, payload.from_location_id, payload.quantity)

        movement = InventoryMovement(**payload.model_dump(), handled_by=actor.id)
        if registration is not None:
            movement.registration_id = registration.id
        if import_row:
            movement.import_batch_id, movement.import_row_index = import_row
        self.session.add(movement)
        await self.session.flush()
        return movement

    async def _lock_transfer_asset(self, payload: MovementCreateRequest) -> InventoryAsset:
        asset = await self.session.scalar(
            select(InventoryAsset)
            .where(
                InventoryAsset.id == payload.asset_id,
                InventoryAsset.deleted_at.is_(None),
            )
            .with_for_update()
        )
        if asset is None:
            raise NotFoundException("Inventory asset")
        if asset.item_id != payload.item_id or payload.quantity != Decimal(1):
            raise AppException(
                "A tagged transfer must move one unit of the item assigned to the asset tag.",
                status_code=422,
                error_code="INVALID_ASSET_TRANSFER",
            )
        if asset.current_location_id != payload.from_location_id or asset.status not in {
            "active",
            "available",
        }:
            raise AppException(
                "The asset is no longer available at the selected source.",
                status_code=409,
                error_code="ASSET_NOT_AVAILABLE",
            )
        return asset

    async def _decrease_available(
        self, item_id: UUID, location_id: UUID, quantity: Decimal
    ) -> None:
        stock = await self._get_stock(item_id, location_id, for_update=True)
        available = stock.on_hand_qty - stock.reserved_qty
        if available < quantity:
            raise AppException(
                f"Insufficient stock. Available quantity is {available}.",
                status_code=409,
                error_code="INSUFFICIENT_STOCK",
            )
        stock.on_hand_qty -= quantity

    async def _reserve_stock(
        self, item_id: UUID, location_id: UUID | None, quantity: Decimal
    ) -> None:
        if not location_id:
            raise AppException("Reservation requires source location.", status_code=422)
        stock = await self._get_stock(item_id, location_id, for_update=True)
        available = stock.on_hand_qty - stock.reserved_qty
        if available < quantity:
            raise AppException(
                f"Insufficient stock. Available quantity is {available}.",
                status_code=409,
                error_code="INSUFFICIENT_STOCK",
            )
        stock.reserved_qty += quantity

    async def _notify_low_stock_for_movement(self, payload: MovementCreateRequest) -> None:
        if payload.movement_type not in STOCK_OUT_TYPES:
            return
        await self._notify_low_stock(
            item_id=payload.item_id,
            location_id=payload.from_location_id,
            project_id=payload.project_id,
        )

    async def _notify_low_stock(
        self,
        *,
        item_id: UUID,
        location_id: UUID | None,
        project_id: UUID | None,
    ) -> None:
        if not location_id:
            return
        item = await self._get_item(item_id)
        if not item.reorder_level or item.reorder_level <= 0:
            return
        stock = await self._get_stock(item_id, location_id)
        if stock.on_hand_qty > item.reorder_level:
            return
        recipients = await self._low_stock_recipients(project_id)
        for user_id in recipients:
            existing = await self.session.scalar(
                select(Notification.id).where(
                    Notification.user_id == user_id,
                    Notification.title == "Low Stock Alert",
                    Notification.reference_type == "inventory_item",
                    Notification.reference_id == item.id,
                    Notification.deleted_at.is_(None),
                )
            )
            if existing:
                continue
            await self.notifications.create(
                user_id=user_id,
                title="Low Stock Alert",
                body=f"{item.name} stock is at or below reorder level.",
                notification_type="inventory",
                reference_type="inventory_item",
                reference_id=item.id,
            )

    async def _low_stock_recipients(self, project_id: UUID | None) -> set[UUID]:
        recipients = set(
            (
                await self.session.scalars(
                    select(User.id).where(
                        User.role.in_(roles_with_permission(PERMISSION_INVENTORY_VIEW)),
                        User.is_active.is_(True),
                        User.deleted_at.is_(None),
                    )
                )
            ).all()
        )
        if project_id:
            recipients.update(
                (
                    await self.session.scalars(
                        select(ProjectMember.user_id)
                        .join(User, User.id == ProjectMember.user_id)
                        .where(
                            ProjectMember.project_id == project_id,
                            ProjectMember.deleted_at.is_(None),
                            User.role.in_(
                                PROJECT_OPERATIONAL_MANAGER_ROLES - COMPANY_RESOURCE_ROLES
                            ),
                            User.is_active.is_(True),
                            User.deleted_at.is_(None),
                        )
                    )
                ).all()
            )
        return recipients

    async def _get_stock(
        self,
        item_id: UUID,
        location_id: UUID | None,
        *,
        for_update: bool = False,
    ) -> InventoryLocationStock:
        if not location_id:
            raise AppException("Location is required.", status_code=422)
        query = select(InventoryLocationStock).where(
            InventoryLocationStock.item_id == item_id,
            InventoryLocationStock.location_id == location_id,
            InventoryLocationStock.deleted_at.is_(None),
        )
        if for_update:
            query = query.with_for_update()
        stock = await self.session.scalar(query)
        if not stock:
            raise AppException("Stock is not available at this location.", status_code=409)
        return stock

    async def _get_or_create_stock(
        self,
        item_id: UUID,
        location_id: UUID,
    ) -> InventoryLocationStock:
        await self.session.execute(
            text("select pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
            {"lock_key": f"inventory-stock:{item_id}:{location_id}"},
        )
        stock = await self.session.scalar(
            select(InventoryLocationStock)
            .where(
                InventoryLocationStock.item_id == item_id,
                InventoryLocationStock.location_id == location_id,
                InventoryLocationStock.deleted_at.is_(None),
            )
            .with_for_update()
        )
        if stock:
            return stock
        stock = InventoryLocationStock(item_id=item_id, location_id=location_id)
        self.session.add(stock)
        await self.session.flush()
        return stock

    async def _get_item(self, item_id: UUID) -> InventoryItem:
        item = await self.session.scalar(
            select(InventoryItem).where(
                InventoryItem.id == item_id, InventoryItem.deleted_at.is_(None)
            )
        )
        if not item:
            raise NotFoundException("Inventory item")
        return item

    async def _find_consumption_items(
        self, material_names: set[str], *, lock: bool = True
    ) -> list[InventoryItem]:
        if not material_names:
            return []
        query = (
            select(InventoryItem)
            .where(
                or_(
                    func.lower(func.trim(InventoryItem.name)).in_(material_names),
                    func.lower(func.trim(InventoryItem.item_code)).in_(material_names),
                ),
            )
            .order_by(InventoryItem.id)
        )
        if lock:
            query = query.with_for_update(read=True)
        return list((await self.session.scalars(query)).all())

    @staticmethod
    def _material_parent_exists() -> ColumnElement[bool]:
        return select(Project.id).where(
            Project.id == MaterialRequest.project_id, Project.deleted_at.is_(None)
        ).exists()

    async def _get_material_request(
        self,
        request_id: UUID,
        *,
        for_update: bool = False,
        lock_lines: bool = True,
    ) -> MaterialRequest:
        query = (
            select(MaterialRequest)
            .where(
                MaterialRequest.id == request_id,
                MaterialRequest.deleted_at.is_(None),
                self._material_parent_exists(),
            )
            .options(selectinload(MaterialRequest.lines))
        )
        if for_update:
            query = query.with_for_update()
        request = await self.session.scalar(query)
        if not request:
            raise NotFoundException("Material request")
        if for_update and lock_lines:
            await self._lock_request_lines(request.id)
        return request

    async def _lock_request_lines(self, request_id: UUID) -> None:
        await self.session.scalars(
            select(MaterialRequestLine)
            .where(
                MaterialRequestLine.request_id == request_id,
                MaterialRequestLine.deleted_at.is_(None),
            )
            .order_by(MaterialRequestLine.id)
            .with_for_update()
        )
