import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.topic import Topic


async def create_topic(
    db: AsyncSession,
    *,
    name: str,
    slug: str,
    description: str | None = None,
) -> Topic:
    topic = Topic(
        name=name,
        slug=slug,
        description=description,
    )

    db.add(topic)
    await db.flush()
    await db.refresh(topic)

    return topic


async def get_topic(
    db: AsyncSession,
    topic_id: uuid.UUID,
) -> Topic | None:
    return await db.get(Topic, topic_id)


async def get_topic_by_slug(
    db: AsyncSession,
    slug: str,
) -> Topic | None:
    result = await db.execute(select(Topic).where(Topic.slug == slug))
    return result.scalar_one_or_none()


async def get_topics_by_ids(
    db: AsyncSession,
    topic_ids: list[uuid.UUID],
) -> list[Topic]:
    if not topic_ids:
        return []

    result = await db.execute(
        select(Topic).where(Topic.id.in_(topic_ids)).order_by(Topic.name.asc())
    )

    return list(result.scalars().all())


async def list_topics(
    db: AsyncSession,
    *,
    limit: int = 50,
    offset: int = 0,
    search: str | None = None,
) -> tuple[list[Topic], int]:
    query = select(Topic)
    count_query = select(func.count()).select_from(Topic)

    normalized_search = search.strip() if search else ""
    if normalized_search:
        escaped_search = (
            normalized_search.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        search_pattern = f"%{escaped_search}%"
        search_filter = or_(
            Topic.name.ilike(search_pattern, escape="\\"),
            Topic.slug.ilike(search_pattern, escape="\\"),
            Topic.description.ilike(search_pattern, escape="\\"),
        )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    result = await db.execute(
        query.order_by(Topic.name.asc()).limit(limit).offset(offset)
    )
    count_result = await db.execute(count_query)

    return list(result.scalars().all()), count_result.scalar_one()


async def update_topic(
    db: AsyncSession,
    topic: Topic,
    values: dict,
) -> Topic:
    for field, value in values.items():
        setattr(topic, field, value)

    await db.flush()
    await db.refresh(topic)

    return topic
