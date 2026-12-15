import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.refresh_session import RefreshSession
from app.models.user import User


class InvalidRefreshTokenError(Exception):
    """Raised when a refresh token is invalid or expired."""


class RefreshTokenReuseError(Exception):
    """Raised when a previously rotated refresh token is reused."""


def hash_refresh_token(token: str) -> str:
    """Return the SHA-256 hash of a refresh token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def create_refresh_session(
    db: AsyncSession,
    user_id: UUID,
    family_id: UUID | None = None,
) -> tuple[str, RefreshSession]:
    """Create a refresh session and return its raw token and DB record."""
    raw_token = secrets.token_urlsafe(64)
    now = datetime.now(UTC)

    session = RefreshSession(
        user_id=user_id,
        family_id=family_id or uuid4(),
        token_hash=hash_refresh_token(raw_token),
        expires_at=now + timedelta(days=settings.jwt_refresh_token_expire_days),
    )

    db.add(session)
    await db.flush()

    return raw_token, session


async def rotate_refresh_token(
    db: AsyncSession,
    raw_token: str,
) -> tuple[str, UUID]:
    """Rotate a refresh token and detect reuse."""
    token_hash = hash_refresh_token(raw_token)

    result = await db.execute(
        select(RefreshSession)
        .where(RefreshSession.token_hash == token_hash)
        .with_for_update()
    )
    current_session = result.scalar_one_or_none()

    if current_session is None:
        raise InvalidRefreshTokenError

    now = datetime.now(UTC)

    if current_session.revoked_at is not None:
        await db.execute(
            update(RefreshSession)
            .where(
                RefreshSession.family_id == current_session.family_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await db.commit()
        raise RefreshTokenReuseError

    if current_session.expires_at <= now:
        current_session.revoked_at = now
        await db.commit()
        raise InvalidRefreshTokenError

    user = await db.get(User, current_session.user_id)

    if user is None or not user.is_active:
        await db.execute(
            update(RefreshSession)
            .where(
                RefreshSession.family_id == current_session.family_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await db.commit()
        raise InvalidRefreshTokenError

    current_session.revoked_at = now

    new_raw_token, new_session = await create_refresh_session(
        db=db,
        user_id=current_session.user_id,
        family_id=current_session.family_id,
    )

    current_session.replaced_by_id = new_session.id

    await db.commit()

    return new_raw_token, current_session.user_id


async def revoke_refresh_session(
    db: AsyncSession,
    raw_token: str,
) -> None:
    """Revoke the session associated with a refresh token."""
    token_hash = hash_refresh_token(raw_token)

    await db.execute(
        update(RefreshSession)
        .where(
            RefreshSession.token_hash == token_hash,
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )

    await db.commit()
