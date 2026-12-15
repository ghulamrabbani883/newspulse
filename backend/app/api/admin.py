import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import AdminUser, DatabaseSession
from app.models.user import UserRole
from app.schemas.admin import (
    AdminUserListResponse,
    AdminUserResponse,
    UpdateUserRoleRequest,
    UpdateUserStatusRequest,
)
from app.services.admin import (
    AdminUserNotFoundError,
    LastActiveAdminError,
    SelfModificationError,
    list_users,
    update_user_role,
    update_user_status,
)

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
)


@router.get(
    "/users",
    response_model=AdminUserListResponse,
)
async def get_users(
    db: DatabaseSession,
    _: AdminUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    role: UserRole | None = None,
):
    users, total = await list_users(
        db,
        limit=limit,
        offset=offset,
        role=role,
    )

    return AdminUserListResponse(
        items=users,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/users/{user_id}/role",
    response_model=AdminUserResponse,
)
async def change_user_role(
    user_id: uuid.UUID,
    payload: UpdateUserRoleRequest,
    db: DatabaseSession,
    admin: AdminUser,
):
    try:
        return await update_user_role(
            db,
            actor_id=admin.id,
            target_user_id=user_id,
            new_role=payload.role,
        )
    except AdminUserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        ) from None
    except LastActiveAdminError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot remove the last active administrator.",
        ) from None
    except SelfModificationError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot remove your own administrator role.",
        ) from None


@router.patch(
    "/users/{user_id}/status",
    response_model=AdminUserResponse,
)
async def change_user_status(
    user_id: uuid.UUID,
    payload: UpdateUserStatusRequest,
    db: DatabaseSession,
    admin: AdminUser,
):
    try:
        return await update_user_status(
            db,
            actor_id=admin.id,
            target_user_id=user_id,
            is_active=payload.is_active,
        )
    except AdminUserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        ) from None
    except LastActiveAdminError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot deactivate the last active administrator.",
        ) from None
    except SelfModificationError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You cannot deactivate your own account.",
        ) from None
