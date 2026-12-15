import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.topic import Topic
from app.repositories import topics as topic_repository
from app.repositories import user_topic_preferences as preference_repository
from app.services.news_errors import ResourceNotFoundError


async def get_user_topics(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[Topic]:
    return await preference_repository.list_user_topics(db, user_id)


async def follow_user_topic(
    db: AsyncSession,
    user_id: uuid.UUID,
    topic_id: uuid.UUID,
) -> None:
    topic = await topic_repository.get_topic(db, topic_id)

    if topic is None:
        raise ResourceNotFoundError("Topic not found.")

    await preference_repository.follow_topic(
        db,
        user_id,
        topic_id,
    )
    await db.commit()


async def unfollow_user_topic(
    db: AsyncSession,
    user_id: uuid.UUID,
    topic_id: uuid.UUID,
) -> None:
    topic = await topic_repository.get_topic(db, topic_id)

    if topic is None:
        raise ResourceNotFoundError("Topic not found.")

    await preference_repository.unfollow_topic(
        db,
        user_id,
        topic_id,
    )
    await db.commit()
