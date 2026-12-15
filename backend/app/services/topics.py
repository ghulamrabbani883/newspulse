from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import RedisCache
from app.models.topic import Topic
from app.repositories import topics as topic_repository
from app.services.cache import invalidate_cache_namespace
from app.services.news_errors import (
    ResourceConflictError,
    ResourceNotFoundError,
)


async def create_topic(
    db: AsyncSession,
    cache: RedisCache,
    feed_cache: RedisCache,
    *,
    name: str,
    slug: str,
    description: str | None = None,
) -> Topic:
    try:
        topic = await topic_repository.create_topic(
            db,
            name=name,
            slug=slug,
            description=description,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ResourceConflictError(
            "A topic with this name or slug already exists."
        ) from None

    await invalidate_cache_namespace(cache)
    await invalidate_cache_namespace(feed_cache)

    return topic


async def update_topic(
    db: AsyncSession,
    cache: RedisCache,
    feed_cache: RedisCache,
    topic_id,
    values: dict,
) -> Topic:
    topic = await topic_repository.get_topic(db, topic_id)

    if topic is None:
        raise ResourceNotFoundError("Topic not found.")

    try:
        topic = await topic_repository.update_topic(
            db,
            topic,
            values,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ResourceConflictError(
            "A topic with this name or slug already exists."
        ) from None

    await invalidate_cache_namespace(cache)
    await invalidate_cache_namespace(feed_cache)

    return topic
