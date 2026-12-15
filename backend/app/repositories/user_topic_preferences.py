import uuid

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.topic import Topic
from app.models.user_topic_preference import UserTopicPreference


async def list_user_topics(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[Topic]:
    result = await db.execute(
        select(Topic)
        .join(
            UserTopicPreference,
            UserTopicPreference.topic_id == Topic.id,
        )
        .where(UserTopicPreference.user_id == user_id)
        .order_by(Topic.name.asc())
    )

    return list(result.scalars().all())


async def follow_topic(
    db: AsyncSession,
    user_id: uuid.UUID,
    topic_id: uuid.UUID,
) -> None:
    statement = (
        insert(UserTopicPreference)
        .values(
            user_id=user_id,
            topic_id=topic_id,
        )
        .on_conflict_do_nothing(
            index_elements=["user_id", "topic_id"],
        )
    )

    await db.execute(statement)


async def unfollow_topic(
    db: AsyncSession,
    user_id: uuid.UUID,
    topic_id: uuid.UUID,
) -> None:
    await db.execute(
        delete(UserTopicPreference).where(
            UserTopicPreference.user_id == user_id,
            UserTopicPreference.topic_id == topic_id,
        )
    )
