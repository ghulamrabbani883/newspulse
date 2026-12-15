from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import CurrentUser, DatabaseSession
from app.api.news_dependencies import FeedCache
from app.core.feed_cursor import (
    InvalidFeedCursorError,
    decode_feed_cursor,
)
from app.schemas.feed import FeedResponse
from app.services import feed as feed_service

router = APIRouter(prefix="/feed", tags=["Feed"])


@router.get("", response_model=FeedResponse)
async def get_feed(
    db: DatabaseSession,
    cache: FeedCache,
    current_user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=512)] = None,
):
    cursor_as_of = None
    cursor_score = None
    cursor_published_at = None
    cursor_article_id = None

    if cursor is not None:
        try:
            (
                cursor_as_of,
                cursor_score,
                cursor_published_at,
                cursor_article_id,
            ) = decode_feed_cursor(cursor)
        except InvalidFeedCursorError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

    return await feed_service.get_user_feed(
        db,
        cache,
        current_user.id,
        limit=limit,
        cursor_as_of=cursor_as_of,
        cursor_score=cursor_score,
        cursor_published_at=cursor_published_at,
        cursor_article_id=cursor_article_id,
        cursor_token=cursor,
    )
