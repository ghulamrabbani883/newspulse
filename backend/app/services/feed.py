import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import RedisCache
from app.core.feed_cursor import encode_feed_cursor
from app.repositories.articles import get_personalized_feed
from app.schemas.article import ArticleResponse
from app.schemas.feed import FeedResponse
from app.services.cache import get_or_set


def build_feed_cache_key(
    user_id: uuid.UUID,
    limit: int,
    cursor_token: str | None,
) -> str:
    cursor_fingerprint = hashlib.sha256(
        (cursor_token or "first-page").encode("utf-8")
    ).hexdigest()

    return f"feed:v1:user:{user_id}:limit:{limit}:cursor:{cursor_fingerprint}"


async def get_user_feed(
    db: AsyncSession,
    cache: RedisCache,
    user_id: uuid.UUID,
    *,
    limit: int = 20,
    cursor_as_of: datetime | None = None,
    cursor_score: float | None = None,
    cursor_published_at: datetime | None = None,
    cursor_article_id: uuid.UUID | None = None,
    cursor_token: str | None = None,
) -> FeedResponse:
    cursor_values = (
        cursor_score,
        cursor_published_at,
        cursor_article_id,
    )

    if any(value is None for value in cursor_values) and any(
        value is not None for value in cursor_values
    ):
        raise ValueError(
            "cursor_score, cursor_published_at, and cursor_article_id "
            "must be provided together."
        )

    if cursor_score is not None and cursor_as_of is None:
        raise ValueError("A cursor ranking timestamp is required.")

    as_of = cursor_as_of or datetime.now(UTC)

    cache_key = build_feed_cache_key(
        user_id,
        limit,
        cursor_token,
    )

    async def load_feed() -> dict:
        articles, has_more = await get_personalized_feed(
            db,
            user_id,
            as_of=as_of,
            limit=limit,
            cursor_score=cursor_score,
            cursor_published_at=cursor_published_at,
            cursor_article_id=cursor_article_id,
        )

        next_cursor = None

        if has_more and articles:
            last_article = articles[-1]
            next_cursor = encode_feed_cursor(
                as_of,
                last_article._feed_score,
                last_article.published_at,
                last_article.id,
            )

        return {
            "items": [
                ArticleResponse.model_validate(article).model_dump(mode="json")
                for article in articles
            ],
            "next_cursor": next_cursor,
            "has_more": has_more,
        }

    payload = await get_or_set(
        cache,
        cache_key,
        load_feed,
    )

    return FeedResponse.model_validate(payload)
