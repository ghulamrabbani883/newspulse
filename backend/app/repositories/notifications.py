import uuid

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import article_topics
from app.models.notification import Notification
from app.models.user import User
from app.models.user_topic_preference import UserTopicPreference


async def create_article_notifications(
    db: AsyncSession,
    *,
    article_id: uuid.UUID,
    title: str,
    message: str,
) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """Create notifications for active users following the article's topics."""

    recipient_query = (
        select(UserTopicPreference.user_id)
        .join(
            article_topics,
            article_topics.c.topic_id == UserTopicPreference.topic_id,
        )
        .join(User, User.id == UserTopicPreference.user_id)
        .where(
            article_topics.c.article_id == article_id,
            User.is_active.is_(True),
        )
        .distinct()
    )

    recipient_result = await db.execute(recipient_query)
    recipient_ids = recipient_result.scalars().all()

    if not recipient_ids:
        return []

    notification_values = [
        {
            "id": uuid.uuid4(),
            "user_id": user_id,
            "article_id": article_id,
            "title": title,
            "message": message,
        }
        for user_id in recipient_ids
    ]

    statement = (
        insert(Notification)
        .values(notification_values)
        .on_conflict_do_nothing(
            index_elements=["user_id", "article_id"],
        )
        .returning(Notification.id, Notification.user_id)
    )

    result = await db.execute(statement)

    return [(row.id, row.user_id) for row in result.all()]


async def list_user_notifications(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[Notification], int]:
    """Return one user's notifications and total count."""

    query = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(
            Notification.created_at.desc(),
            Notification.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )

    count_query = (
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user_id)
    )

    result = await db.execute(query)
    count_result = await db.execute(count_query)

    return list(result.scalars().all()), count_result.scalar_one()


async def count_unread_notifications(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> int:
    """Count unread notifications belonging to a user."""

    query = (
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    )

    result = await db.execute(query)
    return result.scalar_one()


async def mark_notification_as_read(
    db: AsyncSession,
    *,
    notification_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Notification | None:
    """Mark one owned notification as read, idempotently."""

    statement = (
        update(Notification)
        .where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .values(
            is_read=True,
            read_at=func.now(),
        )
        .returning(Notification.id)
    )

    result = await db.execute(statement)
    updated_id = result.scalar_one_or_none()

    if updated_id is not None:
        return await db.get(Notification, updated_id)

    # Either it was already read or it does not belong to this user.
    existing_query = select(Notification).where(
        Notification.id == notification_id,
        Notification.user_id == user_id,
    )

    existing_result = await db.execute(existing_query)
    return existing_result.scalar_one_or_none()


async def mark_all_notifications_as_read(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> int:
    """Mark all unread notifications belonging to a user as read."""

    statement = (
        update(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
        .values(
            is_read=True,
            read_at=func.now(),
        )
        .returning(Notification.id)
    )

    result = await db.execute(statement)
    return len(result.scalars().all())
