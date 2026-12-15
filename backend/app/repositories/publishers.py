import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.publisher import Publisher


async def create_publisher(
    db: AsyncSession,
    *,
    name: str,
    slug: str,
    description: str | None = None,
    website_url: str | None = None,
    logo_url: str | None = None,
) -> Publisher:
    publisher = Publisher(
        name=name,
        slug=slug,
        description=description,
        website_url=website_url,
        logo_url=logo_url,
    )

    db.add(publisher)
    await db.flush()
    await db.refresh(publisher)

    return publisher


async def get_publisher(
    db: AsyncSession,
    publisher_id: uuid.UUID,
) -> Publisher | None:
    return await db.get(Publisher, publisher_id)


async def get_publisher_by_slug(
    db: AsyncSession,
    slug: str,
) -> Publisher | None:
    result = await db.execute(select(Publisher).where(Publisher.slug == slug))
    return result.scalar_one_or_none()


async def list_publishers(
    db: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    active_only: bool = False,
) -> tuple[list[Publisher], int]:
    query = select(Publisher)

    count_query = select(func.count()).select_from(Publisher)

    if active_only:
        query = query.where(Publisher.is_active.is_(True))
        count_query = count_query.where(Publisher.is_active.is_(True))

    query = query.order_by(Publisher.name.asc()).limit(limit).offset(offset)

    result = await db.execute(query)
    count_result = await db.execute(count_query)

    return list(result.scalars().all()), count_result.scalar_one()


async def update_publisher(
    db: AsyncSession,
    publisher: Publisher,
    values: dict,
) -> Publisher:
    for field, value in values.items():
        setattr(publisher, field, value)

    await db.flush()
    await db.refresh(publisher)

    return publisher
