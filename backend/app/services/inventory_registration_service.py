from decimal import Decimal
from uuid import UUID

from sqlalchemy import String, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.inventory import (
    InventoryAsset,
    InventoryItem,
    InventoryLocationStock,
    InventoryMovement,
    InventoryRegistration,
    StorageLocation,
)
from app.models.photo import Photo
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.user import User
from app.schemas.inventory import (
    InventoryRegistrationAction,
    InventoryRegistrationCorrectionRequest,
    InventoryRegistrationCreateRequest,
    InventoryRegistrationDecisionRequest,
    MovementCreateRequest,
)
from app.services.approval_service import ApprovalService
from app.services.audit_service import AuditService
from app.services.authorization import (
    INVENTORY_REGISTRATION_READER_ROLES,
    accessible_project_ids,
    ensure_inventory_registration_access,
    ensure_project_access,
    inventory_project_ids,
)
from app.services.inventory_service import InventoryService
from app.services.notification_service import NotificationService
from app.services.supplier_service import SupplierService
from app.utils.exceptions import AppException, NotFoundException, PermissionDeniedException
from app.utils.links import append_link, build_frontend_url
from app.utils.permissions import (
    COMPANY_RESOURCE_ROLES,
    PROJECT_ENGINEER_REVIEW_ROLES,
    SUPERVISOR_ROLES,
)
from app.utils.security import utc_now


class InventoryRegistrationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditService(session)
        self.notifications = NotificationService(session)

    @staticmethod
    def _can_submit_row(
        row: InventoryRegistration,
        actor: User,
        *,
        active_location: bool,
        has_access: bool,
    ) -> bool:
        return (
            actor.role in SUPERVISOR_ROLES
            and row.created_by == actor.id
            and row.status == "draft"
            and active_location
            and has_access
        )

    @staticmethod
    def _can_decide_row(
        row: InventoryRegistration,
        actor: User,
        *,
        active_location: bool,
        is_project_member: bool,
    ) -> bool:
        return (
            actor.role in PROJECT_ENGINEER_REVIEW_ROLES
            and row.status == "pending_engineer"
            and row.reviewer_id == actor.id
            and row.created_by != actor.id
            and active_location
            and is_project_member
        )

    @staticmethod
    def _can_correct_row(
        row: InventoryRegistration,
        actor: User,
        *,
        active_location: bool,
        has_successor: bool,
        has_access: bool,
    ) -> bool:
        return (
            actor.role in SUPERVISOR_ROLES
            and row.created_by == actor.id
            and row.status in {"returned", "rejected", "approved"}
            and not has_successor
            and active_location
            and has_access
        )

    async def registration_actions(
        self, rows: list[InventoryRegistration], actor: User
    ) -> dict[UUID, list[InventoryRegistrationAction]]:
        """Project actor-specific registration actions in bounded batched queries."""
        if not rows:
            return {}
        project_ids = {row.project_id for row in rows}
        location_ids = {row.location_id for row in rows}
        active_locations = set(
            (
                await self.session.execute(
                    select(StorageLocation.project_id, StorageLocation.id)
                    .join(Project, Project.id == StorageLocation.project_id)
                    .where(
                        StorageLocation.id.in_(location_ids),
                        StorageLocation.project_id.in_(project_ids),
                        StorageLocation.is_active.is_(True),
                        StorageLocation.deleted_at.is_(None),
                        Project.status == "active",
                        Project.deleted_at.is_(None),
                    )
                )
            ).all()
        )
        candidate_correct_ids = [
            row.id
            for row in rows
            if row.status in {"returned", "rejected", "approved"}
            and actor.role in SUPERVISOR_ROLES
            and row.created_by == actor.id
        ]
        successors = (
            set(
                await self.session.scalars(
                    select(InventoryRegistration.previous_id).where(
                        InventoryRegistration.previous_id.in_(candidate_correct_ids)
                    )
                )
            )
            if candidate_correct_ids
            else set()
        )
        scoped_projects = await accessible_project_ids(
            self.session, actor, project_ids=project_ids
        )
        member_projects = (
            set(
                await self.session.scalars(
                    select(ProjectMember.project_id).where(
                        ProjectMember.project_id.in_(project_ids),
                        ProjectMember.user_id == actor.id,
                        ProjectMember.deleted_at.is_(None),
                    )
                )
            )
            if scoped_projects is None
            else set(scoped_projects)
        )
        company_wide = actor.role in COMPANY_RESOURCE_ROLES
        actions: dict[UUID, list[InventoryRegistrationAction]] = {}
        for row in rows:
            active_loc = (row.project_id, row.location_id) in active_locations
            is_member = row.project_id in member_projects
            has_access = company_wide or is_member
            allowed: list[InventoryRegistrationAction] = []
            if self._can_submit_row(
                row, actor, active_location=active_loc, has_access=has_access
            ):
                allowed.append("submit")
            if self._can_decide_row(
                row, actor, active_location=active_loc, is_project_member=is_member
            ):
                allowed.extend(["approve", "reject", "return"])
            if self._can_correct_row(
                row,
                actor,
                active_location=active_loc,
                has_successor=row.id in successors,
                has_access=has_access,
            ):
                allowed.append("correct")
            actions[row.id] = allowed
        return actions

    async def list_registrations(
        self, actor: User, *, limit: int, offset: int, registration_id: UUID | None = None
    ) -> tuple[list[InventoryRegistration], int]:
        replacement = aliased(InventoryRegistration)
        query = select(InventoryRegistration).join(
            Project, Project.id == InventoryRegistration.project_id
        )
        query = query.where(Project.deleted_at.is_(None))
        if actor.role in SUPERVISOR_ROLES:
            query = query.where(InventoryRegistration.created_by == actor.id)
        elif actor.role in INVENTORY_REGISTRATION_READER_ROLES:
            query = query.where(InventoryRegistration.status != "draft")
        else:
            raise PermissionDeniedException("read inventory registrations")
        scoped = await inventory_project_ids(self.session, actor)
        if scoped is not None:
            query = query.where(InventoryRegistration.project_id.in_(scoped))
        if registration_id is not None:
            query = query.where(InventoryRegistration.id == registration_id)
        else:
            successor = select(replacement.id).where(
                replacement.previous_id == InventoryRegistration.id
            )
            if actor.role not in SUPERVISOR_ROLES:
                successor = successor.where(replacement.status != "draft")
            query = query.where(~successor.exists())
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        rows = await self.session.scalars(
            query.order_by(InventoryRegistration.created_at.desc(), InventoryRegistration.id)
            .limit(limit)
            .offset(offset)
        )
        return list(rows), int(total or 0)

    async def history(self, registration_id: UUID, actor: User) -> list[InventoryRegistration]:
        row = await self._get(registration_id)
        await ensure_inventory_registration_access(self.session, row, actor)
        root = row.root_id or row.id
        query = select(InventoryRegistration).where(
            (InventoryRegistration.id == root) | (InventoryRegistration.root_id == root)
        )
        if actor.role not in SUPERVISOR_ROLES:
            query = query.where(InventoryRegistration.status != "draft")
        return list(
            await self.session.scalars(
                query.order_by(InventoryRegistration.submission_revision.desc())
            )
        )

    async def list_correction_assets(
        self, registration_id: UUID, actor: User, *, search: str | None, limit: int, offset: int
    ) -> tuple[list[InventoryAsset], int, Decimal | None]:
        self._ensure_supervisor(actor)
        row = await self._get(registration_id)
        await ensure_inventory_registration_access(self.session, row, actor)
        if row.status not in {"approved", "returned", "rejected"}:
            raise self._state_conflict()
        effective = row if row.status == "approved" else await self._previous_approved(row)
        if effective is None or effective.confirmed_item_id is None:
            return [], 0, None
        root_id = effective.root_id or effective.id
        chain = select(InventoryRegistration.id).where(
            (InventoryRegistration.id == root_id) | (InventoryRegistration.root_id == root_id),
            InventoryRegistration.status == "approved",
            InventoryAsset.asset_tag.startswith(
                func.concat(
                    "REG-", func.replace(InventoryRegistration.id.cast(String), "-", ""), "-"
                )
            ),
        )
        custody = select(InventoryMovement.id).where(
            InventoryMovement.item_id == InventoryAsset.item_id,
            InventoryMovement.movement_type.in_(("transfer", "issue", "consume", "reserve")),
            (InventoryMovement.asset_id == InventoryAsset.id)
            | InventoryMovement.asset_id.is_(None),
        )
        reserved = select(InventoryLocationStock.id).where(
            InventoryLocationStock.item_id == InventoryAsset.item_id,
            InventoryLocationStock.location_id == effective.location_id,
            InventoryLocationStock.deleted_at.is_(None),
            InventoryLocationStock.reserved_qty > 0,
        )
        query = select(InventoryAsset).where(
            InventoryAsset.item_id == effective.confirmed_item_id,
            InventoryAsset.current_location_id == effective.location_id,
            InventoryAsset.deleted_at.is_(None),
            InventoryAsset.status == "active",
            chain.exists(),
            ~custody.exists(),
            ~reserved.exists(),
        )
        if search and search.strip():
            query = query.where(InventoryAsset.asset_tag.icontains(search.strip(), autoescape=True))
        total = await self.session.scalar(select(func.count()).select_from(query.subquery()))
        items = await self.session.scalars(
            query.order_by(InventoryAsset.asset_tag, InventoryAsset.id).limit(limit).offset(offset)
        )
        quantity = InventoryRegistrationCreateRequest.model_validate(
            effective.requirements
        ).quantity
        return list(items), int(total or 0), quantity

    async def create(
        self, payload: InventoryRegistrationCreateRequest, actor: User
    ) -> InventoryRegistration:
        self._ensure_supervisor(actor)
        return await self._create_draft(payload, actor)

    async def correct(
        self, registration_id: UUID, payload: InventoryRegistrationCorrectionRequest, actor: User
    ) -> InventoryRegistration:
        self._ensure_supervisor(actor)
        row = await self._get(registration_id, lock=True)
        await ensure_inventory_registration_access(self.session, row, actor)
        self._check_revision(row, payload.expected_submission_revision)
        if (
            row.status not in {"returned", "rejected", "approved"}
            or payload.project_id != row.project_id
        ):
            raise self._state_conflict()
        if await self.session.scalar(
            select(InventoryRegistration.id).where(InventoryRegistration.previous_id == row.id)
        ):
            raise self._state_conflict()
        reason = (payload.reason or "").strip()
        if row.status == "approved" and not reason:
            raise AppException("A correction reason is required.", status_code=422)
        return await self._create_draft(payload, actor, previous=row)

    async def submit(
        self, registration_id: UUID, expected_revision: int, actor: User
    ) -> InventoryRegistration:
        self._ensure_supervisor(actor)
        row = await self._get(registration_id, lock=True)
        await ensure_inventory_registration_access(self.session, row, actor)
        self._check_revision(row, expected_revision)
        if row.status != "draft":
            raise self._state_conflict()
        await self._eligible_location(row.project_id, row.location_id)
        evidence = await self.session.execute(
            select(Photo.id, Photo.kind)
            .where(
                Photo.entity_type == "inventory_registration",
                Photo.entity_id == row.id,
                Photo.uploaded_by == actor.id,
                Photo.deleted_at.is_(None),
                Photo.processing_status == "ready",
                Photo.classification == "operational",
            )
            .order_by(Photo.created_at, Photo.id)
        )
        photos = evidence.all()
        if not any(kind == "photo" for _, kind in photos):
            raise AppException(
                "Upload at least one photograph of the received item.",
                status_code=422,
                error_code="REGISTRATION_PHOTO_REQUIRED",
            )
        reviewer = await ApprovalService(self.session).require_project_reviewer(
            row.project_id, PROJECT_ENGINEER_REVIEW_ROLES, excluded_user_ids={actor.id}
        )
        row.status = "pending_engineer"
        row.reviewer_id = reviewer.id
        row.submitted_at = utc_now()
        row.evidence_ids = [str(photo_id) for photo_id, _ in photos]
        await self._audit(row, actor, "submitted")
        await self._notify(
            reviewer.id,
            row,
            "Inventory registration awaiting review",
            "Review the received items and attached evidence.",
        )
        await self.session.commit()
        return row

    async def decide(
        self, registration_id: UUID, payload: InventoryRegistrationDecisionRequest, actor: User
    ) -> InventoryRegistration:
        if actor.role not in PROJECT_ENGINEER_REVIEW_ROLES:
            raise PermissionDeniedException("decide inventory registrations")
        row = await self._get(registration_id, lock=True)
        await ensure_inventory_registration_access(self.session, row, actor)
        if row.reviewer_id != actor.id or row.created_by == actor.id:
            raise PermissionDeniedException("decide this inventory registration")
        self._check_revision(row, payload.expected_submission_revision)
        if row.status != "pending_engineer":
            raise self._state_conflict()
        await ApprovalService(self.session).require_project_reviewer(
            row.project_id,
            PROJECT_ENGINEER_REVIEW_ROLES,
            approver_id=actor.id,
            excluded_user_ids={row.created_by},
        )
        comments = payload.comments.strip() if payload.comments else None
        if payload.decision != "approved" and not comments:
            raise AppException(
                "Give a reason for returning or rejecting this registration.",
                status_code=422,
                error_code="DECISION_REASON_REQUIRED",
            )
        await self._eligible_location(row.project_id, row.location_id)
        if not self._can_decide_row(
            row, actor, active_location=True, is_project_member=True
        ):
            raise PermissionDeniedException("decide this inventory registration")
        if payload.decision == "approved":
            previous = await self._previous_approved(row)
            if previous is None:
                await self._receive(row, actor)
            else:
                await self._adjust_registration(row, previous, actor)
        row.status = payload.decision
        row.decided_at = utc_now()
        row.decision_comments = comments
        await self._audit(row, actor, payload.decision, comments=comments)
        await self._notify(
            row.created_by,
            row,
            f"Inventory registration {payload.decision}",
            comments or "The inventory receipt is confirmed.",
        )
        await self.session.commit()
        return row

    async def _create_draft(
        self,
        payload: InventoryRegistrationCreateRequest,
        actor: User,
        *,
        previous: InventoryRegistration | None = None,
    ) -> InventoryRegistration:
        await ensure_project_access(self.session, payload.project_id, actor)
        await self._eligible_location(payload.project_id, payload.location_id)
        await self._catalog_item(payload)
        row = InventoryRegistration(
            project_id=payload.project_id,
            location_id=payload.location_id,
            created_by=actor.id,
            root_id=(previous.root_id or previous.id) if previous else None,
            previous_id=previous.id if previous else None,
            submission_revision=previous.submission_revision + 1 if previous else 1,
            status="draft",
            requirements=payload.model_dump(mode="json", exclude={"expected_submission_revision"}),
        )
        self.session.add(row)
        await self.session.flush()
        await self._audit(
            row,
            actor,
            "correction_drafted" if previous else "drafted",
            comments=payload.reason
            if isinstance(payload, InventoryRegistrationCorrectionRequest)
            else None,
        )
        await self.session.commit()
        return row

    async def _catalog_item(
        self, payload: InventoryRegistrationCreateRequest
    ) -> InventoryItem | None:
        if payload.supplier_id is not None:
            await SupplierService(self.session).get_active_supplier(payload.supplier_id)
        if payload.catalog_item_id is None:
            return None
        item = await self.session.scalar(
            select(InventoryItem).where(
                InventoryItem.id == payload.catalog_item_id,
                InventoryItem.is_active.is_(True),
                InventoryItem.deleted_at.is_(None),
                InventoryItem.unit == payload.unit,
                InventoryItem.item_type
                == ("consumable" if payload.category == "material" else "asset"),
            ).with_for_update(read=True)
        )
        if item is None:
            raise NotFoundException("Matching active inventory item")
        return item

    async def _receive(self, row: InventoryRegistration, actor: User) -> None:
        payload = InventoryRegistrationCreateRequest.model_validate(row.requirements)
        item = await self._catalog_item(payload)
        if item is None:
            item = InventoryItem(
                name=payload.name,
                item_code=f"REG-{row.id.hex}",
                category=payload.category,
                item_type="consumable" if payload.category == "material" else "asset",
                unit=payload.unit,
                supplier_id=payload.supplier_id,
            )
            self.session.add(item)
            await self.session.flush()
        if payload.category != "material":
            for index in range(1, int(payload.quantity) + 1):
                self.session.add(
                    InventoryAsset(
                        item_id=item.id,
                        asset_tag=f"REG-{row.id.hex}-{index:03d}",
                        current_location_id=row.location_id,
                        condition=payload.condition,
                    )
                )
        movement = await InventoryService(self.session)._apply_movement(
            MovementCreateRequest(
                item_id=item.id,
                movement_type="receive",
                quantity=payload.quantity,
                to_location_id=row.location_id,
                project_id=row.project_id,
                reference_type="inventory_registration",
                reference_id=row.id,
                notes=payload.remarks,
            ),
            actor,
            registration=row,
        )
        row.confirmed_item_id = item.id
        row.movement_id = movement.id

    async def _previous_approved(self, row: InventoryRegistration) -> InventoryRegistration | None:
        if row.root_id is None:
            return None
        return await self.session.scalar(
            select(InventoryRegistration)
            .where(
                (InventoryRegistration.id == row.root_id)
                | (InventoryRegistration.root_id == row.root_id),
                InventoryRegistration.status == "approved",
                InventoryRegistration.submission_revision < row.submission_revision,
            )
            .order_by(InventoryRegistration.submission_revision.desc())
            .limit(1)
        )

    async def _adjust_registration(
        self, row: InventoryRegistration, previous: InventoryRegistration, actor: User
    ) -> None:
        current = InventoryRegistrationCreateRequest.model_validate(row.requirements)
        original = InventoryRegistrationCreateRequest.model_validate(previous.requirements)
        item_id = previous.confirmed_item_id
        if (
            item_id is None
            or row.location_id != previous.location_id
            or current.category != original.category
            or current.unit != original.unit
            or current.catalog_item_id not in (None, item_id)
        ):
            raise AppException(
                "Use a compensating transaction to change item or location.", status_code=409
            )
        row.confirmed_item_id = item_id
        delta = current.quantity - original.quantity
        remove_ids = [UUID(value) for value in row.requirements.get("remove_asset_ids", [])]
        if remove_ids and (current.category == "material" or delta >= 0):
            raise AppException(
                "Asset removal requires a serialized quantity reduction.", status_code=422
            )
        service = InventoryService(self.session)
        if current.category != "material":
            if delta < 0:
                if len(set(remove_ids)) != -delta or len(remove_ids) != len(set(remove_ids)):
                    raise AppException("Select each asset to remove.", status_code=422)
                assets = list(
                    await self.session.scalars(
                        select(InventoryAsset)
                        .where(
                            InventoryAsset.id.in_(remove_ids),
                            InventoryAsset.item_id == item_id,
                            InventoryAsset.current_location_id == row.location_id,
                            InventoryAsset.deleted_at.is_(None),
                            InventoryAsset.status == "active",
                        )
                        .order_by(InventoryAsset.id)
                        .with_for_update()
                    )
                )
                roots = await self.session.scalars(
                    select(InventoryRegistration.id).where(
                        (InventoryRegistration.id == row.root_id)
                        | (InventoryRegistration.root_id == row.root_id),
                        InventoryRegistration.status == "approved",
                    )
                )
                prefixes = tuple(f"REG-{root.hex}-" for root in roots)
                stock = await service._get_or_create_stock(item_id, row.location_id)
                referenced = await self.session.scalar(
                    select(InventoryMovement.id)
                    .where(
                        InventoryMovement.item_id == item_id,
                        InventoryMovement.movement_type.in_(
                            ("transfer", "issue", "consume", "reserve")
                        ),
                        (InventoryMovement.asset_id.in_(remove_ids))
                        | (InventoryMovement.asset_id.is_(None)),
                    )
                    .limit(1)
                )
                if (
                    len(assets) != len(remove_ids)
                    or stock.reserved_qty
                    or referenced
                    or any(not asset.asset_tag.startswith(prefixes) for asset in assets)
                ):
                    raise AppException(
                        "Asset custody needs a compensating transaction.", status_code=409
                    )
                for asset in assets:
                    asset.deleted_at = utc_now()
            elif delta > 0:
                for index in range(1, int(delta) + 1):
                    self.session.add(
                        InventoryAsset(
                            item_id=item_id,
                            asset_tag=f"REG-{row.id.hex}-{index:03d}",
                            current_location_id=row.location_id,
                            condition=current.condition,
                        )
                    )
        if delta:
            movement = await service._apply_movement(
                MovementCreateRequest(
                    item_id=item_id,
                    movement_type="adjustment",
                    quantity=delta,
                    to_location_id=row.location_id,
                    project_id=row.project_id,
                    reference_type="inventory_registration",
                    reference_id=row.id,
                    notes=row.requirements.get("reason"),
                ),
                actor,
                registration=row,
            )
            row.movement_id = movement.id

    async def _eligible_location(self, project_id: UUID, location_id: UUID) -> None:
        location = await self.session.scalar(
            select(StorageLocation.id)
            .join(Project, Project.id == StorageLocation.project_id)
            .where(
                StorageLocation.id == location_id,
                StorageLocation.project_id == project_id,
                StorageLocation.is_active.is_(True),
                StorageLocation.deleted_at.is_(None),
                Project.status == "active",
                Project.deleted_at.is_(None),
            )
            .with_for_update(read=True, of=[StorageLocation, Project])
        )
        if location is None:
            raise NotFoundException("Active project stock location")

    async def _get(self, registration_id: UUID, *, lock: bool = False) -> InventoryRegistration:
        query = select(InventoryRegistration).where(InventoryRegistration.id == registration_id)
        if lock:
            query = query.with_for_update().execution_options(populate_existing=True)
        row = await self.session.scalar(query)
        if row is None:
            raise NotFoundException("Inventory registration")
        return row

    @staticmethod
    def _check_revision(row: InventoryRegistration, expected_revision: int) -> None:
        if row.submission_revision != expected_revision:
            raise AppException(
                "Reload the inventory submission before taking action.",
                status_code=409,
                error_code="SUBMISSION_REVISION_CONFLICT",
            )

    @staticmethod
    def _state_conflict() -> AppException:
        return AppException(
            "This inventory registration is no longer at the required stage.",
            status_code=409,
            error_code="REGISTRATION_STATUS_INVALID",
        )

    @staticmethod
    def _ensure_supervisor(actor: User) -> None:
        if actor.role not in SUPERVISOR_ROLES:
            raise PermissionDeniedException("submit inventory registrations")

    async def _audit(
        self, row: InventoryRegistration, actor: User, action: str, *, comments: str | None = None
    ) -> None:
        await self.audit.record(
            action=f"inventory.registrations.{action}",
            user_id=actor.id,
            entity_type="inventory_registration",
            entity_id=row.id,
            comments=comments,
            new_values={
                "submission_revision": row.submission_revision,
                "status": row.status,
                "movement_id": str(row.movement_id) if row.movement_id else None,
            },
        )

    async def _notify(
        self, user_id: UUID, row: InventoryRegistration, title: str, body: str
    ) -> None:
        await self.notifications.create(
            user_id=user_id,
            title=title,
            body=append_link(
                body,
                label="Open inventory registration",
                url=build_frontend_url("/materials", query={"registrationId": str(row.id)}),
            ),
            notification_type="inventory",
            reference_type="inventory_registration",
            reference_id=row.id,
        )
