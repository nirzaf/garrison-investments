from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies import CurrentUser, DbSession, require_permission
from app.models.user import User
from app.schemas.approvals import (
    ApprovalCreateRequest,
    ApprovalDecisionRequest,
    ApprovalDelegateListResponse,
    ApprovalDelegateResponse,
    ApprovalDelegationRequest,
    ApprovalListResponse,
    ApprovalOverrideRequest,
    ApprovalResponse,
)
from app.services.approval_service import ENTITY_BACKED_REQUEST_TYPES, ApprovalService
from app.utils.exceptions import AppException, PermissionDeniedException
from app.utils.permissions import PERMISSION_REPORTS_APPROVE, ROLE_INVENTORY_CATALOGUE_MANAGER
from app.utils.security import utc_now


def restrict_catalogue_manager_approvals(current_user: CurrentUser) -> None:
    if current_user.role == ROLE_INVENTORY_CATALOGUE_MANAGER:
        raise PermissionDeniedException("approvals:view")


router = APIRouter(
    prefix="/approvals",
    tags=["Approvals"],
    dependencies=[Depends(restrict_catalogue_manager_approvals)],
)
CanUseApprovalInbox = Annotated[User, Depends(require_permission(PERMISSION_REPORTS_APPROVE))]


@router.get("", response_model=ApprovalListResponse)
async def list_approvals(
    current_user: CurrentUser,
    session: DbSession,
    box: Annotated[str, Query(pattern="^(inbox|outbox)$")] = "inbox",
    status_filter: Annotated[str | None, Query(alias="status", max_length=30)] = None,
    status_group: Annotated[str, Query(pattern="^(open|all)$")] = "all",
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    overdue: Annotated[bool, Query(description="Only approvals past their due time.")] = False,
) -> ApprovalListResponse:
    service = ApprovalService(session)
    approvals, total = await service.list_for_user(
        actor=current_user,
        box=box,
        status=status_filter,
        limit=limit,
        offset=offset,
        status_group=status_group,
        due_before=utc_now() if overdue else None,
    )
    return ApprovalListResponse(
        items=await service.describe_approvals(approvals, current_user),
        total=total,
    )


@router.post("", response_model=ApprovalResponse, status_code=status.HTTP_201_CREATED)
async def create_approval(
    payload: ApprovalCreateRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ApprovalResponse:
    # Entity-backed approvals are opened by their owning services with internal=True.
    if payload.request_type in ENTITY_BACKED_REQUEST_TYPES:
        raise AppException(
            "This approval type must be created by its owning workflow.",
            status_code=403,
            error_code="APPROVAL_TYPE_FORBIDDEN",
        )
    service = ApprovalService(session)
    approval = await service.create_approval(payload, current_user)
    return (await service.describe_approvals([approval], current_user))[0]


@router.get("/{approval_id}", response_model=ApprovalResponse)
async def get_approval(
    approval_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
) -> ApprovalResponse:
    service = ApprovalService(session)
    approval = await service.get_for_actor(approval_id, current_user)
    return (await service.describe_approvals([approval], current_user))[0]


@router.post("/{approval_id}/approve", response_model=ApprovalResponse)
async def approve(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ApprovalResponse:
    service = ApprovalService(session)
    approval = await service.approve(
        approval_id, current_user, payload.comments, payload.expected_submission_revision
    )
    return (await service.describe_approvals([approval], current_user))[0]


@router.post("/{approval_id}/reject", response_model=ApprovalResponse)
async def reject(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ApprovalResponse:
    service = ApprovalService(session)
    approval = await service.reject(
        approval_id, current_user, payload.comments, payload.expected_submission_revision
    )
    return (await service.describe_approvals([approval], current_user))[0]


@router.post("/{approval_id}/return", response_model=ApprovalResponse)
async def return_for_correction(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ApprovalResponse:
    service = ApprovalService(session)
    approval = await service.reject(
        approval_id,
        current_user,
        payload.comments,
        payload.expected_submission_revision,
        return_for_correction=True,
    )
    return (await service.describe_approvals([approval], current_user))[0]


@router.get("/{approval_id}/delegates", response_model=ApprovalDelegateListResponse)
async def list_delegation_candidates(
    approval_id: UUID,
    current_user: CanUseApprovalInbox,
    session: DbSession,
    search: Annotated[str | None, Query(max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ApprovalDelegateListResponse:
    candidates, total = await ApprovalService(session).list_delegation_candidates(
        approval_id, current_user, search=search, limit=limit, offset=offset
    )
    return ApprovalDelegateListResponse(
        items=[ApprovalDelegateResponse.model_validate(user) for user in candidates],
        total=total,
    )


@router.post("/{approval_id}/delegate", response_model=ApprovalResponse)
async def delegate(
    approval_id: UUID,
    payload: ApprovalDelegationRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ApprovalResponse:
    service = ApprovalService(session)
    approval = await service.delegate(
        approval_id,
        current_user,
        payload.delegated_to_id,
        payload.reason,
        payload.expected_submission_revision,
    )
    return (await service.describe_approvals([approval], current_user))[0]


@router.post("/{approval_id}/override", response_model=ApprovalResponse)
async def override(
    approval_id: UUID,
    payload: ApprovalOverrideRequest,
    current_user: CurrentUser,
    session: DbSession,
) -> ApprovalResponse:
    service = ApprovalService(session)
    approval = await service.override(
        approval_id,
        current_user,
        payload.decision,
        payload.reason,
    )
    return (await service.describe_approvals([approval], current_user))[0]
