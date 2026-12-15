import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.refresh_session import RefreshSession
from app.models.user import User, UserRole


class AdminUserNotFoundError(Exception):
    pass


class LastActiveAdminError(Exception):
    pass


class SelfModificationError(Exception):
    pass


async def list_users(
    db: AsyncSession,
    *,
    limit: int,
    offset: int,
    role: UserRole | None = None,
) -> tuple[list[User], int]:
    """Return a paginated user list, optionally filtered by role."""
    filters = []

    if role is not None:
        filters.append(User.role == role.value)

    count_statement = select(func.count()).select_from(User).where(*filters)

    total = await db.scalar(count_statement)

    statement = (
        select(User)
        .where(*filters)
        .order_by(User.created_at.desc(), User.id.desc())
        .offset(offset)
        .limit(limit)
    )

    result = await db.execute(statement)

    return list(result.scalars().all()), total or 0


async def update_user_role(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    target_user_id: uuid.UUID,
    new_role: UserRole,
) -> User:
    """Update a user's role without allowing the last admin to be removed."""
    active_admins_result = await db.execute(
        select(User)
        .where(
            User.role == UserRole.ADMIN.value,
            User.is_active.is_(True),
        )
        .with_for_update()
    )
    active_admins = list(active_admins_result.scalars().all())

    target_result = await db.execute(
        select(User).where(User.id == target_user_id).with_for_update()
    )
    target_user = target_result.scalar_one_or_none()

    if target_user is None:
        raise AdminUserNotFoundError

    if actor_id == target_user_id and (
        target_user.role == UserRole.ADMIN.value and new_role != UserRole.ADMIN
    ):
        raise SelfModificationError

    is_removing_active_admin = (
        target_user.is_active
        and target_user.role == UserRole.ADMIN.value
        and new_role != UserRole.ADMIN
    )

    if is_removing_active_admin and len(active_admins) <= 1:
        raise LastActiveAdminError

    target_user.role = new_role.value

    await db.commit()
    await db.refresh(target_user)

    return target_user


async def update_user_status(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    target_user_id: uuid.UUID,
    is_active: bool,
) -> User:
    """Activate/deactivate a user and revoke sessions on deactivation."""
    active_admins_result = await db.execute(
        select(User)
        .where(
            User.role == UserRole.ADMIN.value,
            User.is_active.is_(True),
        )
        .with_for_update()
    )
    active_admins = list(active_admins_result.scalars().all())

    target_result = await db.execute(
        select(User).where(User.id == target_user_id).with_for_update()
    )
    target_user = target_result.scalar_one_or_none()

    if target_user is None:
        raise AdminUserNotFoundError

    if actor_id == target_user_id and not is_active:
        raise SelfModificationError

    is_deactivating_active_admin = (
        target_user.is_active
        and not is_active
        and target_user.role == UserRole.ADMIN.value
    )

    if is_deactivating_active_admin and len(active_admins) <= 1:
        raise LastActiveAdminError

    target_user.is_active = is_active

    if not is_active:
        await db.execute(
            update(RefreshSession)
            .where(
                RefreshSession.user_id == target_user_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )

    await db.commit()
    await db.refresh(target_user)

    return target_user
