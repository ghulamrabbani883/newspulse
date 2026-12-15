import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article import Article, ArticleStatus
from app.models.publisher import Publisher
from app.models.user_article_bookmark import UserArticleBookmark
from app.models.user_article_read import UserArticleRead
from app.models.user_topic_preference import UserTopicPreference
from app.repositories.articles import article_detail_query


async def public_article_exists(
    db: AsyncSession,
    article_id: uuid.UUID,
) -> bool:
    result = await db.execute(
        select(Article.id).where(
            Article.id == article_id,
            Article.status == ArticleStatus.PUBLISHED.value,
            Article.publisher.has(Publisher.is_active.is_(True)),
        )
    )
    return result.scalar_one_or_none() is not None


async def record_article_read(
    db: AsyncSession,
    user_id: uuid.UUID,
    article_id: uuid.UUID,
) -> bool:
    if not await public_article_exists(db, article_id):
        return False

    now = datetime.now(UTC)
    statement = (
        insert(UserArticleRead)
        .values(
            user_id=user_id,
            article_id=article_id,
            first_read_at=now,
            last_read_at=now,
        )
        .on_conflict_do_update(
            index_elements=["user_id", "article_id"],
            set_={"last_read_at": now},
        )
    )
    await db.execute(statement)
    await db.commit()
    return True


async def add_bookmark(
    db: AsyncSession,
    user_id: uuid.UUID,
    article_id: uuid.UUID,
) -> bool:
    if not await public_article_exists(db, article_id):
        return False

    statement = (
        insert(UserArticleBookmark)
        .values(user_id=user_id, article_id=article_id)
        .on_conflict_do_nothing(
            index_elements=["user_id", "article_id"],
        )
    )
    await db.execute(statement)
    await db.commit()
    return True


async def remove_bookmark(
    db: AsyncSession,
    user_id: uuid.UUID,
    article_id: uuid.UUID,
) -> None:
    await db.execute(
        delete(UserArticleBookmark).where(
            UserArticleBookmark.user_id == user_id,
            UserArticleBookmark.article_id == article_id,
        )
    )
    await db.commit()


async def is_bookmarked(
    db: AsyncSession,
    user_id: uuid.UUID,
    article_id: uuid.UUID,
) -> bool | None:
    if not await public_article_exists(db, article_id):
        return None

    result = await db.execute(
        select(UserArticleBookmark.article_id).where(
            UserArticleBookmark.user_id == user_id,
            UserArticleBookmark.article_id == article_id,
        )
    )
    return result.scalar_one_or_none() is not None


async def list_bookmarked_articles(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[Article]:
    result = await db.execute(
        article_detail_query()
        .join(
            UserArticleBookmark,
            UserArticleBookmark.article_id == Article.id,
        )
        .where(
            UserArticleBookmark.user_id == user_id,
            Article.status == ArticleStatus.PUBLISHED.value,
            Article.publisher.has(Publisher.is_active.is_(True)),
        )
        .order_by(
            UserArticleBookmark.created_at.desc(),
            Article.id.desc(),
        )
    )
    return list(result.scalars().all())


async def get_user_activity_counts(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> tuple[int, int, int]:
    articles_read = await db.scalar(
        select(func.count())
        .select_from(UserArticleRead)
        .where(UserArticleRead.user_id == user_id)
    )
    topics_followed = await db.scalar(
        select(func.count())
        .select_from(UserTopicPreference)
        .where(UserTopicPreference.user_id == user_id)
    )
    saved_stories = await db.scalar(
        select(func.count())
        .select_from(UserArticleBookmark)
        .join(Article, Article.id == UserArticleBookmark.article_id)
        .where(
            UserArticleBookmark.user_id == user_id,
            Article.status == ArticleStatus.PUBLISHED.value,
            Article.publisher.has(Publisher.is_active.is_(True)),
        )
    )

    return (
        int(articles_read or 0),
        int(topics_followed or 0),
        int(saved_stories or 0),
    )
