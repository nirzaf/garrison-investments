from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.notifications import (
    NotificationListResponse,
    NotificationResponse,
    UnreadCountResponse,
)
from app.services.notification_service import NotificationService
from app.utils.exceptions import PermissionDeniedException
from app.utils.permissions import ROLE_INVENTORY_CATALOGUE_MANAGER


def restrict_catalogue_manager_notifications(current_user: CurrentUser) -> None:
    if current_user.role == ROLE_INVENTORY_CATALOGUE_MANAGER:
        raise PermissionDeniedException("notifications:view")


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
    dependencies=[Depends(restrict_catalogue_manager_notifications)],
)


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    current_user: CurrentUser,
    session: DbSession,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    unread: bool = Query(default=False, description="Only notifications not yet read."),
    category: Literal["approval", "report", "inventory", "hr", "other"] | None = Query(
        default=None,
        description="Approvals, reports, inventory, HR (every hr type), or everything else.",
    ),
) -> NotificationListResponse:
    service = NotificationService(session)
    notifications, total = await service.list_for_user(
        current_user, limit=limit, offset=offset, unread_only=unread, category=category
    )
    actionability = await service.actionability_for_user(notifications, current_user)
    return NotificationListResponse(
        items=[
            NotificationResponse.model_validate(item).model_copy(
                update={"is_actionable": actionability[item.id]}
            )
            if item.id in actionability
            else NotificationResponse.model_validate(item)
            for item in notifications
        ],
        total=total,
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
async def unread_count(current_user: CurrentUser, session: DbSession) -> UnreadCountResponse:
    return UnreadCountResponse(
        unread_count=await NotificationService(session).unread_count(current_user)
    )


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
async def mark_read(
    notification_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
) -> NotificationResponse:
    notification = await NotificationService(session).mark_read(notification_id, current_user)
    return NotificationResponse.model_validate(notification)


@router.patch("/{notification_id}/mute", response_model=NotificationResponse)
async def mute_notification(
    notification_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
) -> NotificationResponse:
    notification = await NotificationService(session).set_muted(
        notification_id,
        current_user,
        muted=True,
    )
    return NotificationResponse.model_validate(notification)


@router.patch("/{notification_id}/unmute", response_model=NotificationResponse)
async def unmute_notification(
    notification_id: UUID,
    current_user: CurrentUser,
    session: DbSession,
) -> NotificationResponse:
    notification = await NotificationService(session).set_muted(
        notification_id,
        current_user,
        muted=False,
    )
    return NotificationResponse.model_validate(notification)


@router.post("/mark-all-read")
async def mark_all_read(current_user: CurrentUser, session: DbSession) -> dict[str, int]:
    return {"updated": await NotificationService(session).mark_all_read(current_user)}
