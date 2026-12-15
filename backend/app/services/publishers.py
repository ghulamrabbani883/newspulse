from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import RedisCache
from app.models.publisher import Publisher
from app.repositories import publishers as publisher_repository
from app.services.cache import invalidate_cache_namespace
from app.services.news_errors import (
    ResourceConflictError,
    ResourceNotFoundError,
)


async def create_publisher(
    db: AsyncSession,
    cache: RedisCache,
    feed_cache: RedisCache,
    *,
    name: str,
    slug: str,
    description: str | None = None,
    website_url: str | None = None,
    logo_url: str | None = None,
) -> Publisher:
    try:
        publisher = await publisher_repository.create_publisher(
            db,
            name=name,
            slug=slug,
            description=description,
            website_url=website_url,
            logo_url=logo_url,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ResourceConflictError(
            "A publisher with this name or slug already exists."
        ) from None

    await invalidate_cache_namespace(cache)
    await invalidate_cache_namespace(feed_cache)

    return publisher


async def update_publisher(
    db: AsyncSession,
    cache: RedisCache,
    feed_cache: RedisCache,
    publisher_id,
    values: dict,
) -> Publisher:
    publisher = await publisher_repository.get_publisher(
        db,
        publisher_id,
    )

    if publisher is None:
        raise ResourceNotFoundError("Publisher not found.")

    try:
        publisher = await publisher_repository.update_publisher(
            db,
            publisher,
            values,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ResourceConflictError(
            "A publisher with this name or slug already exists."
        ) from None

    await invalidate_cache_namespace(cache)
    await invalidate_cache_namespace(feed_cache)

    return publisher
