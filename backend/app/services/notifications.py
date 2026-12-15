import uuid

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import Article, ArticleStatus
from app.models.notification import Notification
from app.models.publisher import Publisher
from app.repositories import notifications as notification_repository


async def notify_users_about_article(
    db: AsyncSession,
    *,
    article_id: uuid.UUID,
) -> list[tuple[uuid.UUID, uuid.UUID]]:
    """Create notifications for users following an article's topics."""

    try:
        from sqlalchemy import select

        article_query = (
            select(
                Article.id,
                Article.title,
                Article.summary,
            )
            .join(Publisher, Publisher.id == Article.publisher_id)
            .where(
                Article.id == article_id,
                Article.status == ArticleStatus.PUBLISHED,
                Publisher.is_active.is_(True),
            )
        )

        result = await db.execute(article_query)
        article = result.one_or_none()

        if article is None:
            return []

        message = (
            article.summary
            or "A new article matching your followed topics is available."
        )

        created_notifications = (
            await notification_repository.create_article_notifications(
                db,
                article_id=article.id,
                title=article.title,
                message=message,
            )
        )

        if created_notifications:
            await db.commit()

        return created_notifications

    except SQLAlchemyError:
        await db.rollback()
        raise


async def get_user_notifications(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[Notification], int]:
    return await notification_repository.list_user_notifications(
        db,
        user_id=user_id,
        limit=limit,
        offset=offset,
    )


async def get_unread_count(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> int:
    return await notification_repository.count_unread_notifications(
        db,
        user_id=user_id,
    )


async def mark_as_read(
    db: AsyncSession,
    *,
    notification_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Notification | None:
    try:
        notification = await notification_repository.mark_notification_as_read(
            db,
            notification_id=notification_id,
            user_id=user_id,
        )

        if notification is None:
            await db.rollback()
            return None

        await db.commit()
        await db.refresh(notification)
        return notification

    except SQLAlchemyError:
        await db.rollback()
        raise


async def mark_all_as_read(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> int:
    try:
        updated_count = await notification_repository.mark_all_notifications_as_read(
            db,
            user_id=user_id,
        )

        await db.commit()
        return updated_count

    except SQLAlchemyError:
        await db.rollback()
        raise
