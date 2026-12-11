from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser, DbSession, require_permission
from app.models.inventory import InventoryItem, InventoryLocationStock, MaterialRequest
from app.models.project import Project
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.inventory import (
    AssetCreateRequest,
    AssetResponse,
    InventoryCatalogueItemCreateRequest,
    InventoryCatalogueItemResponse,
    InventoryCatalogueItemUpdateRequest,
    InventoryCatalogueLifecycleRequest,
    InventoryCatalogueLifecycleResponse,
    InventoryCatalogueSupplierListResponse,
    InventoryItemCreateRequest,
    InventoryItemResponse,
    InventoryRegistrationCorrectionRequest,
    InventoryRegistrationCreateRequest,
    InventoryRegistrationDecisionRequest,
    InventoryRegistrationPageResponse,
    InventoryRegistrationResponse,
    InventoryRegistrationSubmitRequest,
    LocationCreateRequest,
    LocationResponse,
    MaterialDraftSave,
    MaterialQuantityCommand,
    MaterialRequestDraftCreate,
    MaterialRequestReplacementRequest,
    MaterialRequestResponse,
    MaterialRequestResubmitRequest,
    MaterialRequestSubmitRequest,
    MaterialSubmissionHistoryResponse,
    MaterialSubmissionResponse,
    MovementCreateRequest,
    MovementResponse,
    RegistrationCorrectionAsset,
    RegistrationCorrectionAssets,
    RequestProjectOption,
    RequestProjectOptions,
    StockResponse,
)
from app.services.approval_service import ApprovalService
from app.services.evidence_classification import readable_document_ids, readable_photo_ids
from app.services.idempotency import validate_key
from app.services.inventory_registration_service import InventoryRegistrationService
from app.services.inventory_service import InventoryService
from app.services.pdf_delivery import PDF_RESPONSES, PdfDisposition, render_authorized_pdf
from app.services.pdf_rendering import (
    MAX_PDF_ROWS,
    PdfDocumentSpec,
    PdfMetadata,
    PdfTable,
    PdfTextBlock,
    pdf_limit,
)
from app.utils.exceptions import AppException, NotFoundException
from app.utils.permissions import (
    COMPANY_RESOURCE_ROLES,
    PERMISSION_FINANCIAL_VIEW,
    PERMISSION_INVENTORY_CATALOGUE_MANAGE,
    PERMISSION_INVENTORY_CATALOGUE_READ,
    PERMISSION_INVENTORY_MANAGE,
    PERMISSION_INVENTORY_VIEW,
    ROLE_ADMINISTRATIVE_EXECUTIVE,
    ensure_permission,
    has_permission,
)
from app.utils.time import utc_now

router = APIRouter(prefix="/inventory", tags=["Inventory"])

CanViewInventory = Annotated[User, Depends(require_permission(PERMISSION_INVENTORY_VIEW))]
CanManageInventory = Annotated[User, Depends(require_permission(PERMISSION_INVENTORY_MANAGE))]
CanReadInventoryCatalogue = Annotated[
    User, Depends(require_permission(PERMISSION_INVENTORY_CATALOGUE_READ))
]
CanManageInventoryCatalogue = Annotated[
    User, Depends(require_permission(PERMISSION_INVENTORY_CATALOGUE_MANAGE))
]


def require_material_processor(actor: CurrentUser) -> User:
    if actor.role != ROLE_ADMINISTRATIVE_EXECUTIVE:
        ensure_permission(actor, PERMISSION_INVENTORY_MANAGE)
    return actor


CanProcessMaterial = Annotated[User, Depends(require_material_processor)]

PAGINATION_HEADERS: dict[int | str, dict[str, Any]] = {
    200: {"headers": {"X-Total-Count": {"schema": {"type": "integer", "minimum": 0}}}}
}


def stock_response(stock: InventoryLocationStock) -> StockResponse:
    return StockResponse(
        id=stock.id,
        item_id=stock.item_id,
        location_id=stock.location_id,
        location_name=stock.location.name,
        on_hand_qty=stock.on_hand_qty,
        reserved_qty=stock.reserved_qty,
        available_qty=stock.on_hand_qty - stock.reserved_qty,
    )


def item_response(item: InventoryItem, actor: User) -> InventoryItemResponse:
    """Mask unit_cost on the response only — never on the persistent ORM instance."""
    response = InventoryItemResponse.model_validate(item)
    if actor.role not in COMPANY_RESOURCE_ROLES or not has_permission(
        actor, PERMISSION_FINANCIAL_VIEW
    ):
        response.unit_cost = None
    return response


def material_request_response(
    request: MaterialRequest | MaterialRequestResponse, actor: User
) -> MaterialRequestResponse:
    response = (
        request
        if isinstance(request, MaterialRequestResponse)
        else MaterialRequestResponse.model_validate(request)
    )
    can_view_financial = has_permission(actor, PERMISSION_FINANCIAL_VIEW)
    if can_view_financial and response.submission_revision is not None:
        # Current line prices are persisted with the request. A null line cost
        # means the stored total is only a known subtotal, not a full estimate.
        complete = bool(response.lines) and all(
            line.unit_cost is not None for line in response.lines
        )
        response = response.model_copy(
            update={
                "valuation_status": "complete" if complete else "incomplete",
                "total_estimated_cost": response.total_estimated_cost if complete else None,
            }
        )
    else:
        response = response.model_copy(update={"valuation_status": None})
    if not can_view_financial:
        response = response.model_copy(
            update={
                "total_estimated_cost": None,
                "lines": [line.model_copy(update={"unit_cost": None}) for line in response.lines],
            }
        )
    return response


def material_request_list_response(
    request: MaterialRequest, actor: User
) -> MaterialRequestResponse:
    """Add non-financial item labels from the already-batched line relationships."""
    response = material_request_response(request, actor)
    enriched_lines = []
    for response_line, source_line in zip(response.lines, request.lines, strict=True):
        item = source_line.item
        enriched_lines.append(response_line.model_copy(update={
            "item_name": item.name if item else None,
            "item_code": item.item_code if item else None,
            "unit": item.unit if item else None,
        }))
    return response.model_copy(update={"lines": enriched_lines})


async def current_material_request_response(
    request: MaterialRequest, actor: User, session: DbSession
) -> MaterialRequestResponse:
    result = material_request_response(request, actor)
    result.allowed_actions = (await InventoryService(session).material_request_actions(
        [request], actor
    )).get(request.id, [])
    return result


@router.get("/locations", response_model=list[LocationResponse])
async def list_locations(
    current_user: CanViewInventory, session: DbSession
) -> list[LocationResponse]:
    locations = await InventoryService(session).list_locations(current_user, include_shared=True)
    return [LocationResponse.model_validate(location) for location in locations]


@router.post("/locations", response_model=LocationResponse, status_code=status.HTTP_201_CREATED)
async def create_location(
    payload: LocationCreateRequest,
    current_user: CanManageInventory,
    session: DbSession,
) -> LocationResponse:
    location = await InventoryService(session).create_location(payload, current_user)
    return LocationResponse.model_validate(location)


@router.get(
    "/catalogue/items",
    response_model=list[InventoryCatalogueItemResponse],
    responses=PAGINATION_HEADERS,
)
async def list_catalogue_items(
    current_user: CanReadInventoryCatalogue,
    session: DbSession,
    response: Response,
    search: Annotated[str | None, Query(max_length=100)] = None,
    active: Annotated[bool | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[InventoryCatalogueItemResponse]:
    items, total = await InventoryService(session).list_catalogue_item_page(
        search=search, active=active, limit=limit, offset=offset
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get("/catalogue/suppliers", response_model=InventoryCatalogueSupplierListResponse)
async def list_catalogue_supplier_options(
    _: CanReadInventoryCatalogue,
    session: DbSession,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InventoryCatalogueSupplierListResponse:
    suppliers, total = await InventoryService(session).list_catalogue_supplier_options(
        search=search, limit=limit, offset=offset
    )
    return InventoryCatalogueSupplierListResponse(
        items=suppliers,
        total=total,
    )


@router.get("/catalogue/items/{item_id}", response_model=InventoryCatalogueItemResponse)
async def get_catalogue_item(
    item_id: UUID,
    _: CanReadInventoryCatalogue,
    session: DbSession,
) -> InventoryCatalogueItemResponse:
    return await InventoryService(session).get_catalogue_item(item_id)


@router.post(
    "/catalogue/items",
    response_model=InventoryCatalogueItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_catalogue_item(
    payload: InventoryCatalogueItemCreateRequest,
    current_user: CanManageInventoryCatalogue,
    session: DbSession,
) -> InventoryCatalogueItemResponse:
    item = await InventoryService(session).create_catalogue_item(payload, current_user)
    return InventoryCatalogueItemResponse.model_validate(item)


@router.put("/catalogue/items/{item_id}", response_model=InventoryCatalogueItemResponse)
async def update_catalogue_item(
    item_id: UUID,
    payload: InventoryCatalogueItemUpdateRequest,
    current_user: CanManageInventoryCatalogue,
    session: DbSession,
) -> InventoryCatalogueItemResponse:
    item = await InventoryService(session).update_catalogue_item(item_id, payload, current_user)
    return InventoryCatalogueItemResponse.model_validate(item)


@router.patch(
    "/catalogue/items/{item_id}/lifecycle",
    response_model=InventoryCatalogueLifecycleResponse,
)
async def change_catalogue_item_lifecycle(
    item_id: UUID,
    payload: InventoryCatalogueLifecycleRequest,
    current_user: CanManageInventoryCatalogue,
    session: DbSession,
) -> InventoryCatalogueLifecycleResponse:
    item = await InventoryService(session).change_catalogue_item_lifecycle(
        item_id, payload, current_user
    )
    return InventoryCatalogueLifecycleResponse(
        id=item.id, action=payload.action, updated_at=item.updated_at
    )


@router.get("/items", response_model=list[InventoryItemResponse], responses=PAGINATION_HEADERS)
async def list_items(
    current_user: CanViewInventory,
    session: DbSession,
    response: Response,
    search: Annotated[str | None, Query(max_length=100)] = None,
    active: Annotated[bool | None, Query()] = None,
    item_type: Annotated[str | None, Query(pattern="^(consumable|asset)$")] = None,
    limit: Annotated[int | None, Query(ge=1, le=200)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[InventoryItemResponse]:
    items, total = await InventoryService(session).list_item_page(
        search, active=active, item_type=item_type, limit=limit, offset=offset
    )
    response.headers["X-Total-Count"] = str(total)
    return [item_response(item, current_user) for item in items]


@router.post("/items", response_model=InventoryItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: InventoryItemCreateRequest,
    current_user: CanManageInventory,
    session: DbSession,
) -> InventoryItemResponse:
    item = await InventoryService(session).create_item(payload, current_user)
    return item_response(item, current_user)


@router.get("/items/{item_id}", response_model=InventoryItemResponse)
async def get_item(
    item_id: UUID,
    current_user: CanViewInventory,
    session: DbSession,
) -> InventoryItemResponse:
    item = await InventoryService(session).get_item(item_id)
    return item_response(item, current_user)


@router.get("/items/{item_id}/stock", response_model=list[StockResponse])
async def list_item_stock(
    item_id: UUID,
    current_user: CanViewInventory,
    session: DbSession,
) -> list[StockResponse]:
    stock_rows = await InventoryService(session).list_stock(item_id, current_user)
    return [stock_response(stock) for stock in stock_rows]


@router.get("/assets", response_model=list[AssetResponse])
async def list_assets(current_user: CanViewInventory, session: DbSession) -> list[AssetResponse]:
    assets = await InventoryService(session).list_assets(current_user)
    return [AssetResponse.model_validate(asset) for asset in assets]


@router.post("/assets", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def create_asset(
    payload: AssetCreateRequest,
    current_user: CanManageInventory,
    session: DbSession,
) -> AssetResponse:
    asset = await InventoryService(session).create_asset(payload, current_user)
    return AssetResponse.model_validate(asset)


@router.get("/movements", response_model=list[MovementResponse], responses=PAGINATION_HEADERS)
async def list_movements(
    current_user: CanViewInventory,
    session: DbSession,
    response: Response,
    item_id: Annotated[UUID | None, Query()] = None,
    location_id: Annotated[UUID | None, Query()] = None,
    project_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int | None, Query(ge=1, le=200)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[MovementResponse]:
    movements, total = await InventoryService(session).list_movements(
        actor=current_user,
        item_id=item_id,
        location_id=location_id,
        project_id=project_id,
        limit=limit,
        offset=offset,
    )
    response.headers["X-Total-Count"] = str(total)
    return [MovementResponse.model_validate(movement) for movement in movements]


@router.post("/movements", response_model=MovementResponse, status_code=status.HTTP_201_CREATED)
async def create_movement(
    payload: MovementCreateRequest,
    current_user: CanManageInventory,
    session: DbSession,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> MovementResponse:
    movement = await InventoryService(session).create_movement(
        payload, current_user, idempotency_key=validate_key(idempotency_key)
    )
    return MovementResponse.model_validate(movement)


@router.get("/low-stock", response_model=list[StockResponse])
async def low_stock(current_user: CanViewInventory, session: DbSession) -> list[StockResponse]:
    stock_rows = await InventoryService(session).low_stock(current_user)
    return [stock_response(stock) for stock in stock_rows]


@router.get("/requests", response_model=list[MaterialRequestResponse], responses=PAGINATION_HEADERS)
async def list_material_requests(
    current_user: CanViewInventory,
    session: DbSession,
    response: Response,
    request_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int | None, Query(ge=1, le=200)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    search: Annotated[
        str | None,
        Query(max_length=100, description="Request number, project code or project name."),
    ] = None,
    project_id: Annotated[UUID | None, Query()] = None,
    status_group: Annotated[Literal["open", "closed"] | None, Query()] = None,
    status_filter: Annotated[
        Literal[
            "requested", "draft", "pending_engineer", "pending_gpm", "pending_operations",
            "pending_md", "approved", "returned", "rejected", "reserved",
            "partially_reserved", "partially_issued", "issued", "cancelled",
        ] | None,
        Query(alias="status"),
    ] = None,
    stage: Annotated[
        Literal[
            "drafts", "awaiting_review", "returned", "approved", "partially_fulfilled",
            "completed",
        ] | None,
        Query(),
    ] = None,
    urgency: Annotated[Literal["routine", "urgent", "critical"] | None, Query()] = None,
    required_from: Annotated[date | None, Query()] = None,
    required_to: Annotated[date | None, Query()] = None,
    sort: Annotated[Literal["newest", "required_date_asc"] , Query()] = "newest",
) -> list[MaterialRequestResponse]:
    service = InventoryService(session)
    requests, total = await service.list_material_requests(
        current_user,
        request_id=request_id,
        limit=limit,
        offset=offset,
        search=search,
        project_id=project_id,
        status=status_filter,
        status_group=status_group,
        stage=stage,
        urgency=urgency,
        required_from=required_from,
        required_to=required_to,
        sort=sort,
    )
    response.headers["X-Total-Count"] = str(total)
    actions = await service.material_request_actions(requests, current_user)
    context = await service.material_request_context(requests)
    responses = [material_request_list_response(request, current_user) for request in requests]
    for item in responses:
        item.allowed_actions = actions.get(item.id, [])
        labels = context.get(item.id, {})
        item.project_code = labels.get("project_code")
        item.project_name = labels.get("project_name")
        item.urgency = labels.get("urgency")
        item.required_date = labels.get("required_date")
    return responses


@router.post(
    "/requests", response_model=MaterialRequestResponse, status_code=status.HTTP_201_CREATED
)
async def create_material_request(
    payload: MaterialRequestSubmitRequest,
    current_user: CanViewInventory,
    session: DbSession,
) -> MaterialRequestResponse:
    request = await InventoryService(session).create_material_request(payload, current_user)
    return await current_material_request_response(request, current_user, session)


@router.post(
    "/requests/drafts", response_model=MaterialRequestResponse, status_code=status.HTTP_201_CREATED
)
async def create_material_request_draft(
    payload: MaterialRequestDraftCreate,
    current_user: CanViewInventory,
    session: DbSession,
) -> MaterialRequestResponse:
    draft = await InventoryService(session).create_material_draft(payload, current_user)
    return await current_material_request_response(draft, current_user, session)


@router.put("/requests/drafts/{draft_id}", response_model=MaterialRequestResponse)
async def save_material_request_draft(
    draft_id: UUID, payload: MaterialDraftSave, current_user: CanViewInventory, session: DbSession
) -> MaterialRequestResponse:
    draft = await InventoryService(session).save_material_draft(draft_id, payload, current_user)
    return await current_material_request_response(draft, current_user, session)


@router.post(
    "/requests/drafts/{draft_id}/submit-correction", response_model=MaterialRequestResponse
)
async def submit_material_correction_draft(
    draft_id: UUID,
    payload: MaterialRequestResubmitRequest,
    current_user: CanViewInventory,
    session: DbSession,
) -> MaterialRequestResponse:
    request = await InventoryService(session).submit_material_correction_draft(
        draft_id, payload, current_user
    )
    return await current_material_request_response(request, current_user, session)


@router.post("/requests/{request_id}/resubmit", response_model=MaterialRequestResponse)
async def resubmit_material_request(
    request_id: UUID,
    payload: MaterialRequestResubmitRequest,
    current_user: CanViewInventory,
    session: DbSession,
) -> MaterialRequestResponse:
    request = await InventoryService(session).resubmit_material_request(
        request_id, payload, current_user
    )
    return await current_material_request_response(request, current_user, session)


@router.post(
    "/requests/{request_id}/replacement",
    response_model=MaterialRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def replace_material_request_remainder(
    request_id: UUID,
    payload: MaterialRequestReplacementRequest,
    current_user: CanManageInventory,
    session: DbSession,
) -> MaterialRequestResponse:
    replacement = await InventoryService(session).replace_material_remainder(
        request_id, payload, current_user
    )
    return await current_material_request_response(replacement, current_user, session)


@router.get("/requests/{request_id}/submissions", response_model=MaterialSubmissionHistoryResponse)
async def material_submission_history(
    request_id: UUID,
    current_user: CanViewInventory,
    session: DbSession,
) -> MaterialSubmissionHistoryResponse:
    submissions, decisions = await InventoryService(session).material_submission_history(
        request_id, current_user
    )
    serialized_submissions = [MaterialSubmissionResponse.model_validate(row) for row in submissions]
    if not has_permission(current_user, PERMISSION_FINANCIAL_VIEW):
        photo_ids = [
            photo_id
            for item in serialized_submissions
            for photo_id in item.requirements.evidence_file_ids
        ]
        document_ids = [
            document_id
            for item in serialized_submissions
            for document_id in item.requirements.requirements.supporting_document_ids
        ]
        visible_photos = set(await readable_photo_ids(session, photo_ids, current_user))
        visible_documents = set(await readable_document_ids(session, document_ids, current_user))
        serialized_submissions = [
            item.model_copy(
                update={
                    "requirements": item.requirements.model_copy(
                        update={
                            "valuation_complete": None,
                            "valuation_status": None,
                            "evidence_file_ids": [
                                photo_id
                                for photo_id in item.requirements.evidence_file_ids
                                if photo_id in visible_photos
                            ],
                            "requirements": item.requirements.requirements.model_copy(
                                update={
                                    "supporting_document_ids": [
                                        document_id
                                        for document_id
                                        in item.requirements.requirements.supporting_document_ids
                                        if document_id in visible_documents
                                    ]
                                }
                            ),
                        }
                    )
                }
            )
            for item in serialized_submissions
        ]
    return MaterialSubmissionHistoryResponse(
        submissions=serialized_submissions,
        decisions=await ApprovalService(session).describe_approvals(decisions, current_user),
    )


@router.get("/request-projects", response_model=RequestProjectOptions)
async def list_material_request_projects(
    current_user: CanViewInventory,
    session: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RequestProjectOptions:
    projects, total = await InventoryService(session).list_request_projects(
        current_user, search=search, limit=limit, offset=offset
    )
    return RequestProjectOptions(
        items=[RequestProjectOption.model_validate(project) for project in projects], total=total
    )


@router.post("/requests/{request_id}/reserve", response_model=MaterialRequestResponse)
async def reserve_material_request(
    request_id: UUID,
    current_user: CanProcessMaterial,
    session: DbSession,
    command: MaterialQuantityCommand | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> MaterialRequestResponse:
    service = InventoryService(session)
    if command is not None:
        result = await service.fulfill_quantities(
            request_id, current_user, command, action="reserve", key=quantity_key(idempotency_key)
        )
        return material_request_response(result, current_user)
    request = await service.reserve_request(request_id, current_user)
    return await current_material_request_response(request, current_user, session)


@router.post("/requests/{request_id}/issue", response_model=MaterialRequestResponse)
async def issue_material_request(
    request_id: UUID,
    current_user: CanProcessMaterial,
    session: DbSession,
    command: MaterialQuantityCommand | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> MaterialRequestResponse:
    service = InventoryService(session)
    if command is not None:
        result = await service.fulfill_quantities(
            request_id, current_user, command, action="issue", key=quantity_key(idempotency_key)
        )
        return material_request_response(result, current_user)
    request = await service.issue_request(request_id, current_user)
    return await current_material_request_response(request, current_user, session)


def quantity_key(header: str | None) -> str:
    key = validate_key(header)
    if key is None:
        raise AppException(
            "Selected quantities require an Idempotency-Key.",
            status_code=422,
            error_code="REQUEST_IDEMPOTENCY_KEY_REQUIRED",
        )
    return key


@router.post("/requests/{request_id}/cancel", response_model=MaterialRequestResponse)
async def cancel_material_request(
    request_id: UUID,
    current_user: CanManageInventory,
    session: DbSession,
) -> MaterialRequestResponse:
    request = await InventoryService(session).cancel_request(request_id, current_user)
    return await current_material_request_response(request, current_user, session)


@router.get("/registrations", response_model=InventoryRegistrationPageResponse)
async def list_inventory_registrations(
    actor: CanViewInventory,
    session: DbSession,
    registration_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InventoryRegistrationPageResponse:
    rows, total = await InventoryRegistrationService(session).list_registrations(
        actor, limit=limit, offset=offset, registration_id=registration_id
    )
    return InventoryRegistrationPageResponse(
        items=await _registration_responses(rows, session, actor),
        total=total,
    )


@router.get(
    "/registrations/{registration_id}/history", response_model=list[InventoryRegistrationResponse]
)
async def inventory_registration_history(
    registration_id: UUID, actor: CanViewInventory, session: DbSession
) -> list[InventoryRegistrationResponse]:
    rows = await InventoryRegistrationService(session).history(registration_id, actor)
    return await _registration_responses(rows, session, actor)


@router.post(
    "/registrations",
    response_model=InventoryRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_inventory_registration(
    payload: InventoryRegistrationCreateRequest, actor: CanViewInventory, session: DbSession
) -> InventoryRegistrationResponse:
    row = await InventoryRegistrationService(session).create(payload, actor)
    return (await _registration_responses([row], session, actor))[0]


@router.post(
    "/registrations/{registration_id}/submit", response_model=InventoryRegistrationResponse
)
async def submit_inventory_registration(
    registration_id: UUID,
    payload: InventoryRegistrationSubmitRequest,
    actor: CanViewInventory,
    session: DbSession,
) -> InventoryRegistrationResponse:
    row = await InventoryRegistrationService(session).submit(
        registration_id, payload.expected_submission_revision, actor
    )
    return (await _registration_responses([row], session, actor))[0]


@router.post(
    "/registrations/{registration_id}/decision", response_model=InventoryRegistrationResponse
)
async def decide_inventory_registration(
    registration_id: UUID,
    payload: InventoryRegistrationDecisionRequest,
    actor: CanViewInventory,
    session: DbSession,
) -> InventoryRegistrationResponse:
    row = await InventoryRegistrationService(session).decide(registration_id, payload, actor)
    return (await _registration_responses([row], session, actor))[0]


@router.get(
    "/registrations/{registration_id}/correction-assets",
    response_model=RegistrationCorrectionAssets,
)
async def list_registration_correction_assets(
    registration_id: UUID,
    actor: CanViewInventory,
    session: DbSession,
    search: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> RegistrationCorrectionAssets:
    rows, total, quantity = await InventoryRegistrationService(session).list_correction_assets(
        registration_id, actor, search=search, limit=limit, offset=offset
    )
    return RegistrationCorrectionAssets(
        items=[
            RegistrationCorrectionAsset(
                **AssetResponse.model_validate(row).model_dump(),
                location_name=row.current_location.name,
            )
            for row in rows
        ],
        total=total,
        effective_quantity=quantity,
    )


@router.post(
    "/registrations/{registration_id}/correction",
    response_model=InventoryRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def correct_inventory_registration(
    registration_id: UUID,
    payload: InventoryRegistrationCorrectionRequest,
    actor: CanViewInventory,
    session: DbSession,
) -> InventoryRegistrationResponse:
    row = await InventoryRegistrationService(session).correct(registration_id, payload, actor)
    return (await _registration_responses([row], session, actor))[0]


async def _registration_responses(rows, session, actor) -> list[InventoryRegistrationResponse]:
    actions = await InventoryRegistrationService(session).registration_actions(rows, actor)
    responses = [
        InventoryRegistrationResponse.model_validate(row).model_copy(
            update={"allowed_actions": actions.get(row.id, [])}
        )
        for row in rows
    ]
    if has_permission(actor, PERMISSION_FINANCIAL_VIEW):
        return responses
    photo_ids = [photo_id for response in responses for photo_id in response.evidence_ids]
    visible_ids = set(await readable_photo_ids(session, photo_ids, actor))
    return [
        response.model_copy(
            update={
                "evidence_ids": [
                    photo_id for photo_id in response.evidence_ids if photo_id in visible_ids
                ]
            }
        )
        for response in responses
    ]


@router.get("/requests/{request_id}/pdf",
    response_class=Response, responses=PDF_RESPONSES,
)
async def material_request_pdf(
    request_id: UUID, actor: CanViewInventory, session: DbSession,
    disposition: PdfDisposition = "attachment",
) -> Response:
    as_of = utc_now()

    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        rows, _ = await InventoryService(fresh).list_material_requests(
            current, request_id=request_id, limit=1,
        )
        if not rows:
            raise NotFoundException("Material request")
        record = material_request_response(rows[0], current)
        project_name = await fresh.scalar(
            select(Project.name).where(
                Project.id == record.project_id, Project.deleted_at.is_(None),
            )
        )
        if project_name is None:
            raise NotFoundException("Material request")
        history = await material_submission_history(request_id, current, fresh)
        frozen = next((
            item.requirements for item in history.submissions
            if item.submission_revision == record.submission_revision
        ), None)
        frozen_lines = {line.item_id: line for line in frozen.lines} if frozen else {}
        ids = {line.item_id for line in record.lines}
        if record.draft_payload is not None:
            ids.update(line.item_id for line in record.draft_payload.lines if line.item_id)
        items = {
            item.id: item for item in await fresh.scalars(select(InventoryItem).where(
                InventoryItem.id.in_(ids - frozen_lines.keys()), InventoryItem.deleted_at.is_(None),
            ))
        } if ids - frozen_lines.keys() else {}
        blocks: list[PdfTextBlock | PdfTable] = [PdfTextBlock(project_name, "Project")]
        if record.status == "draft" and record.draft_payload is not None:
            blocks.append(PdfTable(("Item", "Draft quantity", "Unit"), tuple((
                items[line.item_id].name if line.item_id in items else "Unspecified item",
                line.quantity, items[line.item_id].unit if line.item_id in items else None,
            ) for line in record.draft_payload.lines), "Draft items"))
        else:
            blocks.append(PdfTable(
                ("Item", "Unit", "Requested", "Reserved", "Issued", "Remaining"),
                tuple((
                    frozen_lines[line.item_id].name if line.item_id in frozen_lines
                    else items[line.item_id].name if line.item_id in items else str(line.item_id),
                    frozen_lines[line.item_id].unit if line.item_id in frozen_lines
                    else items[line.item_id].unit if line.item_id in items else None,
                    frozen_lines[line.item_id].quantity if line.item_id in frozen_lines
                    else line.quantity,
                    line.reserved_quantity, line.issued_quantity,
                    line.quantity - line.issued_quantity,
                ) for line in record.lines),
                "Recorded quantities",
            ))
        if has_permission(current, PERMISSION_FINANCIAL_VIEW):
            blocks.append(PdfTable(
                ("Valuation", "Recorded estimated cost"),
                ((record.valuation_status, record.total_estimated_cost),),
                "Recorded valuation (currency unavailable)",
            ))
        if history.submissions:
            blocks.append(PdfTable(
                ("Submission revision", "Submitted"),
                tuple((item.submission_revision, item.created_at) for item in history.submissions),
                "Submission history",
            ))
        if history.decisions:
            blocks.append(PdfTable(
                ("Submission revision", "Step", "Status", "Decision time"),
                tuple((item.submission_revision, item.step_order, item.status, item.decided_at)
                      for item in history.decisions), "Review history",
            ))
        return PdfDocumentSpec(
            PdfMetadata(
                "MATERIAL REQUEST", "material-request.pdf", reference=record.request_number,
                status=record.status, as_of=as_of, revision=record.submission_revision,
                document_label=(
                    "DRAFT — NOT APPROVED" if record.status == "draft" else "RECORD SUMMARY"
                ),
            ),
            tuple(blocks), wide=True,
        )

    return await render_authorized_pdf(
        session, actor, load=load, entity_id=request_id, entity_type="material_requests",
        disposition=disposition,
    )


@router.get("/movements/{movement_id}/pdf",
    response_class=Response, responses=PDF_RESPONSES,
)
async def inventory_movement_pdf(
    movement_id: UUID, actor: CanViewInventory, session: DbSession,
    disposition: PdfDisposition = "attachment",
) -> Response:
    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        service = InventoryService(fresh)
        rows, _ = await service.list_movements(actor=current, movement_id=movement_id, limit=1)
        if not rows:
            raise NotFoundException("Inventory movement")
        row = MovementResponse.model_validate(rows[0])
        if row.project_id is not None and not await fresh.scalar(select(Project.id).where(
            Project.id == row.project_id, Project.deleted_at.is_(None),
        )):
            raise NotFoundException("Inventory movement")
        item = await fresh.scalar(select(InventoryItem).where(
            InventoryItem.id == row.item_id, InventoryItem.deleted_at.is_(None),
        ))
        location_ids = {value for value in (row.from_location_id, row.to_location_id) if value}
        locations = {
            location.id: location.name for location in await service.list_locations(
                current, location_ids=location_ids,
            )
        }
        handler = (
            await UserRepository(fresh).display_names({row.handled_by})
            if row.handled_by else {}
        )
        title = {
            "issue": "MATERIAL ISSUE VOUCHER", "receive": "GOODS RECEIPT",
        }.get(row.movement_type, "STOCK MOVEMENT RECORD")
        return PdfDocumentSpec(
            PdfMetadata(
                title, "stock-movement.pdf", reference=str(row.id), status=row.movement_type,
                source_date=row.created_at, document_label="RECORDED MOVEMENT",
            ),
            (
                PdfTable(
                    ("Item", "Quantity", "Unit"),
                    ((item.name if item is not None else str(row.item_id), row.quantity,
                      item.unit if item is not None else None),),
                ),
                PdfTable(
                    ("From", "To", "Handled by", "Reference", "Reference type"),
                    ((locations.get(row.from_location_id) if row.from_location_id else None,
                      locations.get(row.to_location_id) if row.to_location_id else None,
                      handler.get(row.handled_by) if row.handled_by else None,
                      str(row.reference_id) if row.reference_id else None, row.reference_type),),
                ),
            ),
        )

    return await render_authorized_pdf(
        session, actor, load=load, entity_id=movement_id, entity_type="inventory_movements",
        disposition=disposition,
    )


@router.get("/registrations/{registration_id}/pdf",
    response_class=Response, responses=PDF_RESPONSES,
)
async def inventory_registration_pdf(
    registration_id: UUID, actor: CanViewInventory, session: DbSession,
    disposition: PdfDisposition = "attachment",
) -> Response:
    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        page = await list_inventory_registrations(current, fresh, registration_id, limit=1)
        if not page.items:
            raise NotFoundException("Inventory registration")
        row = page.items[0]
        item = row.requirements
        blocks: list[PdfTextBlock | PdfTable] = [
            PdfTextBlock(item.name, "Item"),
            PdfTextBlock(item.description, "Description"),
            PdfTable(
                ("Category", "Unit", "Quantity", "Condition", "Serial number"),
                ((item.category, item.unit, item.quantity, item.condition, item.serial_number),),
            ),
            PdfTable(
                ("Submitted", "Decision time", "Previous version"),
                ((row.submitted_at, row.decided_at,
                  str(row.previous_id) if row.previous_id else None),),
            ),
        ]
        if row.previous_id or row.status == "approved":
            history = await inventory_registration_history(registration_id, current, fresh)
            blocks.append(PdfTable(
                ("Revision", "Status", "Quantity", "Decision time"),
                tuple((entry.submission_revision, entry.status, entry.requirements.quantity,
                       entry.decided_at) for entry in history),
                "Registration history",
            ))
        return PdfDocumentSpec(
            PdfMetadata(
                "INVENTORY REGISTRATION", "inventory-registration.pdf", reference=str(row.id),
                source_date=item.received_date, status=row.status, revision=row.submission_revision,
                document_label="CONFIRMED RECORD" if row.status == "approved" else "NOT APPROVED",
            ),
            tuple(blocks),
        )

    return await render_authorized_pdf(
        session, actor, load=load, entity_id=registration_id, entity_type="inventory_registrations",
        disposition=disposition,
    )


@router.get("/stock.pdf",
    response_class=Response, responses=PDF_RESPONSES,
)
async def stock_page_pdf(
    actor: CanViewInventory, session: DbSession, location_id: UUID,
    search: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    disposition: PdfDisposition = "attachment",
) -> Response:
    as_of = utc_now()

    async def load(fresh: AsyncSession, current: User) -> PdfDocumentSpec:
        service = InventoryService(fresh)
        locations = await service.list_locations(current, location_ids={location_id})
        if not locations:
            raise NotFoundException("Storage location")
        location = locations[0]
        if location.project_id is not None and not await fresh.scalar(select(Project.id).where(
            Project.id == location.project_id, Project.deleted_at.is_(None),
        )):
            raise NotFoundException("Storage location")
        items, total = await service.list_item_page(search, limit=limit, offset=offset)
        projections = {item.id: item_response(item, current) for item in items}
        stock = await service.list_stock_for_items([item.id for item in items], current,
                                                   location_id=location_id)
        if len(stock) > MAX_PDF_ROWS:
            raise pdf_limit()
        stock_by_item = {row.item_id: row for row in stock}
        rows = []
        for item in items:
            projection = projections[item.id]
            row = stock_by_item.get(item.id)
            view = stock_response(row) if row is not None else None
            rows.append((
                projection.item_code, projection.name, projection.unit,
                view.on_hand_qty if view else None, view.reserved_qty if view else None,
                view.available_qty if view else None,
            ))
        return PdfDocumentSpec(
            PdfMetadata(
                "STOCK PAGE", "stock-page.pdf", reference=location.code, as_of=as_of,
                document_label="CURRENT CATALOGUE PAGE AT THE SELECTED LOCATION",
            ),
            (
                PdfTextBlock(location.name, "Location"),
                PdfTextBlock(
                    f"Search: {search or 'All items'}. Offset {offset}, page size {limit}, "
                    f"{total} matching catalogue items.", "Filters",
                ),
                PdfTable(("Code", "Item", "Unit", "On hand", "Reserved", "Available"), tuple(rows)),
            ),
            wide=True,
        )

    return await render_authorized_pdf(
        session, actor, load=load, entity_id=location_id, entity_type="inventory_stock",
        disposition=disposition,
    )
