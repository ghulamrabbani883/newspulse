import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.feed_ranking import (
    build_feed_score_components,
    build_feed_score_expression,
)
from app.models.article import Article, ArticleStatus
from app.models.publisher import Publisher
from app.models.topic import Topic
from app.models.user_topic_preference import UserTopicPreference


def article_detail_query():
    """Load relationships required by ArticleResponse without N+1 queries."""
    return select(Article).options(
        selectinload(Article.publisher),
        selectinload(Article.topics),
    )


async def create_article(
    db: AsyncSession,
    *,
    publisher_id: uuid.UUID,
    author_id: uuid.UUID | None,
    title: str,
    slug: str,
    content: str,
    summary: str | None = None,
    source_url: str | None = None,
    image_url: str | None = None,
    language: str = "en",
    topics: list[Topic] | None = None,
) -> Article:
    article = Article(
        publisher_id=publisher_id,
        author_id=author_id,
        title=title,
        slug=slug,
        content=content,
        summary=summary,
        source_url=source_url,
        image_url=image_url,
        language=language,
        topics=topics or [],
    )

    db.add(article)
    await db.flush()

    result = await db.execute(article_detail_query().where(Article.id == article.id))

    return result.scalar_one()


async def get_article(
    db: AsyncSession,
    article_id: uuid.UUID,
) -> Article | None:
    result = await db.execute(article_detail_query().where(Article.id == article_id))

    return result.scalar_one_or_none()


async def get_article_by_slug(
    db: AsyncSession,
    slug: str,
    *,
    published_only: bool = True,
) -> Article | None:
    query = article_detail_query().where(Article.slug == slug)

    if published_only:
        query = query.where(
            Article.status == ArticleStatus.PUBLISHED.value,
            Article.publisher.has(Publisher.is_active.is_(True)),
        )

    result = await db.execute(query)

    return result.scalar_one_or_none()


async def list_articles(
    db: AsyncSession,
    *,
    limit: int = 20,
    offset: int = 0,
    published_only: bool = True,
    status: ArticleStatus | None = None,
    publisher_id: uuid.UUID | None = None,
    topic_id: uuid.UUID | None = None,
    language: str | None = None,
    search: str | None = None,
) -> tuple[list[Article], int]:
    filters = []

    if published_only:
        filters.extend(
            [
                Article.status == ArticleStatus.PUBLISHED.value,
                Article.publisher.has(Publisher.is_active.is_(True)),
            ]
        )
    elif status is not None:
        filters.append(Article.status == status.value)

    if publisher_id is not None:
        filters.append(Article.publisher_id == publisher_id)

    if topic_id is not None:
        filters.append(Article.topics.any(Topic.id == topic_id))

    if language is not None:
        filters.append(Article.language == language)

    if search:
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                Article.title.ilike(search_term),
                Article.summary.ilike(search_term),
            )
        )

    query = article_detail_query().where(*filters)

    if published_only:
        query = query.order_by(
            Article.published_at.desc(),
            Article.id.desc(),
        )
    else:
        query = query.order_by(
            Article.created_at.desc(),
            Article.id.desc(),
        )

    query = query.limit(limit).offset(offset)

    count_query = select(func.count(Article.id)).select_from(Article).where(*filters)

    result = await db.execute(query)
    count_result = await db.execute(count_query)

    return list(result.scalars().all()), count_result.scalar_one()


async def update_article(
    db: AsyncSession,
    article: Article,
    values: dict,
    *,
    topics: list[Topic] | None = None,
) -> Article:
    for field, value in values.items():
        setattr(article, field, value)

    if topics is not None:
        article.topics = topics

    await db.flush()

    result = await db.execute(article_detail_query().where(Article.id == article.id))

    return result.scalar_one()


async def delete_article(
    db: AsyncSession,
    article: Article,
) -> None:
    await db.delete(article)
    await db.flush()


async def get_personalized_feed(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    as_of: datetime | None = None,
    limit: int = 20,
    cursor_score: float | None = None,
    cursor_published_at: datetime | None = None,
    cursor_article_id: uuid.UUID | None = None,
) -> tuple[list[Article], bool]:
    """Get a personalized feed using recency, topic relevance, and topic diversity.

    Users with followed topics receive articles ranked by recency, topic
    relevance, and topic diversity. Users without followed topics receive
    a chronological feed based on recency.
    """
    if limit < 1:
        raise ValueError("Feed limit must be positive.")

    if (cursor_published_at is None) != (cursor_article_id is None):
        raise ValueError(
            "Both cursor_published_at and cursor_article_id must be provided together."
        )

    if cursor_score is not None and cursor_published_at is None:
        raise ValueError(
            "cursor_score requires both cursor_published_at and cursor_article_id."
        )

    as_of = as_of or datetime.now(UTC)

    (
        recency_expression,
        topic_relevance_expression,
        topic_diversity_expression,
        has_preferences,
    ) = build_feed_score_components(
        user_id,
        as_of=as_of,
    )

    score_expression = build_feed_score_expression(
        user_id,
        as_of=as_of,
    )

    followed_topic_ids = select(UserTopicPreference.topic_id).where(
        UserTopicPreference.user_id == user_id
    )

    matches_followed_topic = Article.topics.any(Topic.id.in_(followed_topic_ids))

    query = (
        article_detail_query()
        .add_columns(
            score_expression.label("ranking_score"),
            recency_expression.label("recency_score"),
            topic_relevance_expression.label("topic_relevance_score"),
            topic_diversity_expression.label("topic_diversity_score"),
        )
        .where(
            Article.status == ArticleStatus.PUBLISHED.value,
            Article.published_at.is_not(None),
            Article.published_at <= as_of,
            Article.publisher.has(Publisher.is_active.is_(True)),
            or_(
                ~has_preferences,
                matches_followed_topic,
            ),
        )
    )

    if cursor_score is not None:
        # Ranked pagination: score DESC, published_at DESC, id DESC.
        query = query.where(
            or_(
                score_expression < cursor_score,
                and_(
                    score_expression == cursor_score,
                    Article.published_at < cursor_published_at,
                ),
                and_(
                    score_expression == cursor_score,
                    Article.published_at == cursor_published_at,
                    Article.id < cursor_article_id,
                ),
            )
        )

        query = query.order_by(
            score_expression.desc(),
            Article.published_at.desc(),
            Article.id.desc(),
        )

    else:
        if cursor_published_at is not None:
            # Backward-compatible chronological cursor.
            query = query.where(
                or_(
                    Article.published_at < cursor_published_at,
                    and_(
                        Article.published_at == cursor_published_at,
                        Article.id < cursor_article_id,
                    ),
                )
            )

            query = query.order_by(
                Article.published_at.desc(),
                Article.id.desc(),
            )
        else:
            # First page: rank by score.
            query = query.order_by(
                score_expression.desc(),
                Article.published_at.desc(),
                Article.id.desc(),
            )

    query = query.limit(limit + 1)

    result = await db.execute(query)
    rows = result.all()

    has_more = len(rows) > limit
    articles = []

    for (
        article,
        ranking_score,
        recency_score,
        topic_relevance_score,
        topic_diversity_score,
    ) in rows[:limit]:
        article._feed_score = float(ranking_score)
        article._feed_ranking_explanation = {
            "final_score": float(ranking_score),
            "recency_score": float(recency_score),
            "topic_relevance_score": float(topic_relevance_score),
            "topic_diversity_score": float(topic_diversity_score),
            "recency_weight": settings.feed_recency_weight,
            "topic_relevance_weight": settings.feed_topic_relevance_weight,
            "topic_diversity_weight": settings.feed_topic_diversity_weight,
        }
        articles.append(article)

    return articles, has_more
