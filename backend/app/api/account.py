import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Header, HTTPException, Response, status
from sqlalchemy import select, update

from app.api.auth import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    validate_csrf,
)
from app.api.dependencies import CurrentUser, DatabaseSession
from app.core.security import PasswordHash, verify_password
from app.models.refresh_session import RefreshSession
from app.models.user import User
from app.repositories import user_engagement
from app.schemas.account import (
    AccountSessionResponse,
    AccountStatsResponse,
    BookmarkStatusResponse,
    PasswordChangeRequest,
)
from app.schemas.article import ArticleResponse
from app.services.sessions import hash_refresh_token

router = APIRouter(prefix="/account", tags=["Account"])


@router.get(
    "/sessions",
    response_model=list[AccountSessionResponse],
)
async def get_account_sessions(
    db: DatabaseSession,
    current_user: CurrentUser,
    refresh_token: str | None = Cookie(
        default=None,
        alias=REFRESH_COOKIE_NAME,
    ),
):
    """List this user's active, unexpired refresh sessions."""
    now = datetime.now(UTC)
    current_hash = (
        hash_refresh_token(refresh_token) if refresh_token is not None else None
    )

    result = await db.execute(
        select(RefreshSession)
        .where(
            RefreshSession.user_id == current_user.id,
            RefreshSession.revoked_at.is_(None),
            RefreshSession.expires_at > now,
        )
        .order_by(RefreshSession.created_at.desc())
    )

    return [
        AccountSessionResponse(
            id=session.id,
            created_at=session.created_at,
            expires_at=session.expires_at,
            is_current=session.token_hash == current_hash,
        )
        for session in result.scalars().all()
    ]


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_account_session(
    session_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    response: Response,
    refresh_token: str | None = Cookie(
        default=None,
        alias=REFRESH_COOKIE_NAME,
    ),
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
) -> None:
    """Revoke one session belonging to the authenticated user."""
    validate_csrf(csrf_cookie, csrf_header)

    result = await db.execute(
        select(RefreshSession)
        .where(
            RefreshSession.id == session_id,
            RefreshSession.user_id == current_user.id,
        )
        .with_for_update()
    )
    session = result.scalar_one_or_none()

    if session is None or session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active session not found.",
        )

    is_current = refresh_token is not None and session.token_hash == hash_refresh_token(
        refresh_token
    )

    session.revoked_at = datetime.now(UTC)
    await db.commit()

    if is_current:
        clear_auth_cookies(response)


@router.delete(
    "/sessions",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_all_account_sessions(
    db: DatabaseSession,
    current_user: CurrentUser,
    response: Response,
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
) -> None:
    """Revoke all refresh sessions for the current user."""
    validate_csrf(csrf_cookie, csrf_header)

    await db.execute(
        update(RefreshSession)
        .where(
            RefreshSession.user_id == current_user.id,
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )
    await db.execute(
        update(User)
        .where(User.id == current_user.id)
        .values(token_version=User.token_version + 1)
    )
    await db.commit()
    clear_auth_cookies(response)


@router.get("/stats", response_model=AccountStatsResponse)
async def get_account_stats(
    db: DatabaseSession,
    current_user: CurrentUser,
) -> AccountStatsResponse:
    articles_read, topics_followed, saved_stories = (
        await user_engagement.get_user_activity_counts(db, current_user.id)
    )
    return AccountStatsResponse(
        articles_read=articles_read,
        topics_followed=topics_followed,
        saved_stories=saved_stories,
    )


@router.get("/bookmarks", response_model=list[ArticleResponse])
async def get_account_bookmarks(
    db: DatabaseSession,
    current_user: CurrentUser,
):
    return await user_engagement.list_bookmarked_articles(db, current_user.id)


@router.get(
    "/bookmarks/{article_id}",
    response_model=BookmarkStatusResponse,
)
async def get_article_bookmark_status(
    article_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
) -> BookmarkStatusResponse:
    is_bookmarked = await user_engagement.is_bookmarked(
        db,
        current_user.id,
        article_id,
    )

    if is_bookmarked is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published article not found.",
        )

    return BookmarkStatusResponse(is_bookmarked=is_bookmarked)


@router.put(
    "/bookmarks/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def add_account_bookmark(
    article_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
) -> None:
    validate_csrf(csrf_cookie, csrf_header)

    if not await user_engagement.add_bookmark(
        db,
        current_user.id,
        article_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published article not found.",
        )


@router.delete(
    "/bookmarks/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_account_bookmark(
    article_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
) -> None:
    validate_csrf(csrf_cookie, csrf_header)
    await user_engagement.remove_bookmark(db, current_user.id, article_id)


@router.post(
    "/articles/{article_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def record_account_article_read(
    article_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
) -> None:
    validate_csrf(csrf_cookie, csrf_header)

    if not await user_engagement.record_article_read(
        db,
        current_user.id,
        article_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published article not found.",
        )


@router.post(
    "/password",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def change_password(
    payload: PasswordChangeRequest,
    db: DatabaseSession,
    current_user: CurrentUser,
    response: Response,
    csrf_cookie: str | None = Cookie(
        default=None,
        alias=CSRF_COOKIE_NAME,
    ),
    csrf_header: str | None = Header(
        default=None,
        alias=CSRF_HEADER_NAME,
    ),
) -> None:
    """Change the password and invalidate all refresh sessions."""
    validate_csrf(csrf_cookie, csrf_header)

    if not verify_password(
        payload.current_password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from the current password.",
        )

    user_result = await db.execute(
        select(User).where(User.id == current_user.id).with_for_update()
    )
    user = user_result.scalar_one()

    user.password_hash = PasswordHash.recommended().hash(payload.new_password)
    user.token_version += 1
    await db.execute(
        update(RefreshSession)
        .where(
            RefreshSession.user_id == user.id,
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(UTC))
    )

    await db.commit()
    clear_auth_cookies(response)
