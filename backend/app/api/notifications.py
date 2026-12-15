from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import CurrentUser, DatabaseSession
from app.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
    UnreadCountResponse,
)
from app.services import notifications as notification_service

router = APIRouter(
    prefix="/account/notifications",
    tags=["Notifications"],
)


@router.get("", response_model=NotificationListResponse)
async def list_notifications(
    db: DatabaseSession,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = await notification_service.get_user_notifications(
        db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )

    return NotificationListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/unread-count",
    response_model=UnreadCountResponse,
)
async def get_unread_count(
    db: DatabaseSession,
    current_user: CurrentUser,
):
    count = await notification_service.get_unread_count(
        db,
        user_id=current_user.id,
    )

    return UnreadCountResponse(unread_count=count)


@router.patch(
    "/read-all",
    status_code=status.HTTP_200_OK,
)
async def mark_all_as_read(
    db: DatabaseSession,
    current_user: CurrentUser,
):
    updated_count = await notification_service.mark_all_as_read(
        db,
        user_id=current_user.id,
    )

    return {"updated_count": updated_count}


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
)
async def mark_notification_as_read(
    notification_id: UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    notification = await notification_service.mark_as_read(
        db,
        notification_id=notification_id,
        user_id=current_user.id,
    )

    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )

    return notification
