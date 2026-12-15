import hashlib
import json
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import RedisCache
from app.models.article import Article, ArticleStatus
from app.models.outbox_event import OutboxEvent
from app.repositories import articles as article_repository
from app.repositories import publishers as publisher_repository
from app.repositories import topics as topic_repository
from app.schemas.article import ArticleListResponse, ArticleResponse
from app.services.cache import get_or_set, invalidate_cache_namespace
from app.services.news_errors import (
    InvalidNewsOperationError,
    ResourceConflictError,
    ResourceNotFoundError,
)

logger = logging.getLogger(__name__)


async def _resolve_publisher(
    db: AsyncSession,
    publisher_id: uuid.UUID,
):
    publisher = await publisher_repository.get_publisher(
        db,
        publisher_id,
    )

    if publisher is None:
        raise ResourceNotFoundError("Publisher not found.")

    if not publisher.is_active:
        raise InvalidNewsOperationError(
            "Articles cannot be created or moved to an inactive publisher."
        )

    return publisher


async def _resolve_topics(
    db: AsyncSession,
    topic_ids: list[uuid.UUID],
):
    topics = await topic_repository.get_topics_by_ids(db, topic_ids)

    if len(topics) != len(topic_ids):
        raise ResourceNotFoundError("One or more selected topics do not exist.")

    return topics


def _create_article_outbox_event(
    article: Article,
    event_type: str,
) -> OutboxEvent:
    """Create an article lifecycle event in the current transaction."""

    return OutboxEvent(
        event_type=event_type,
        aggregate_id=article.id,
        payload={"article_id": str(article.id)},
    )


async def create_article(
    db: AsyncSession,
    cache: RedisCache,
    *,
    author_id: uuid.UUID,
    publisher_id: uuid.UUID,
    title: str,
    slug: str,
    content: str,
    summary: str | None = None,
    source_url: str | None = None,
    image_url: str | None = None,
    language: str = "en",
    topic_ids: list[uuid.UUID] | None = None,
) -> Article:
    await _resolve_publisher(db, publisher_id)

    topics = await _resolve_topics(db, topic_ids or [])

    try:
        article = await article_repository.create_article(
            db,
            publisher_id=publisher_id,
            author_id=author_id,
            title=title,
            slug=slug,
            content=content,
            summary=summary,
            source_url=source_url,
            image_url=image_url,
            language=language,
            topics=topics,
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ResourceConflictError(
            "An article with this slug already exists or a referenced "
            "resource conflicts with the article."
        ) from None

    await invalidate_cache_namespace(cache)
    return article


async def update_article(
    db: AsyncSession,
    cache: RedisCache,
    article_id: uuid.UUID,
    values: dict,
) -> Article:
    article = await article_repository.get_article(db, article_id)

    if article is None:
        raise ResourceNotFoundError("Article not found.")

    if article.status == ArticleStatus.ARCHIVED.value:
        raise InvalidNewsOperationError(
            "Archived articles cannot be edited. Publish the article "
            "again before editing."
        )

    was_published = article.status == ArticleStatus.PUBLISHED.value
    previous_title = article.title
    previous_content = article.content

    values = values.copy()

    if "publisher_id" in values:
        publisher_id = values.pop("publisher_id")

        if publisher_id is None:
            raise InvalidNewsOperationError("Article publisher cannot be null.")

        await _resolve_publisher(db, publisher_id)
        values["publisher_id"] = publisher_id

    topics = None

    if "topic_ids" in values:
        topic_ids = values.pop("topic_ids")

        if topic_ids is None:
            raise InvalidNewsOperationError(
                "Topic IDs cannot be null. Use an empty list to remove all topics."
            )

        topics = await _resolve_topics(db, topic_ids)

    try:
        article = await article_repository.update_article(
            db,
            article,
            values,
            topics=topics,
        )
        if was_published and (
            article.title != previous_title or article.content != previous_content
        ):
            db.add(
                _create_article_outbox_event(
                    article,
                    "article.updated",
                )
            )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ResourceConflictError(
            "An article with this slug already exists or a referenced "
            "resource conflicts with the article."
        ) from None
    except Exception:
            await db.rollback()
            raise
    

    await invalidate_cache_namespace(cache)
    return article


async def publish_article(
    db: AsyncSession,
    cache: RedisCache,
    article_id: uuid.UUID,
) -> Article:
    article = await article_repository.get_article(db, article_id)

    if article is None:
        raise ResourceNotFoundError("Article not found.")

    if article.status == ArticleStatus.PUBLISHED.value:
        raise InvalidNewsOperationError("Article is already published.")

    await _resolve_publisher(db, article.publisher_id)

    article.status = ArticleStatus.PUBLISHED.value
    article.published_at = datetime.now(UTC)

    db.add(
        _create_article_outbox_event(
            article,
            "article.published",
        )
    )

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    await db.refresh(article)
    await invalidate_cache_namespace(cache)

    return article


async def archive_article(
    db: AsyncSession,
    cache: RedisCache,
    article_id: uuid.UUID,
) -> Article:
    article = await article_repository.get_article(db, article_id)

    if article is None:
        raise ResourceNotFoundError("Article not found.")

    if article.status != ArticleStatus.PUBLISHED.value:
        raise InvalidNewsOperationError("Only published articles can be archived.")

    article.status = ArticleStatus.ARCHIVED.value

    db.add(
        _create_article_outbox_event(
            article,
            "article.archived",
        )
    )

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    await db.refresh(article)

    await invalidate_cache_namespace(cache)

    return article


async def delete_article(
    db: AsyncSession,
    cache: RedisCache,
    article_id: uuid.UUID,
) -> None:
    article = await article_repository.get_article(db, article_id)

    if article is None:
        raise ResourceNotFoundError("Article not found.")

    if article.status == ArticleStatus.PUBLISHED.value:
        raise InvalidNewsOperationError(
            "Published articles must be archived before deletion."
        )
    db.add(
        _create_article_outbox_event(
            article,
            "article.deleted",
        )
    )
    try:
        await article_repository.delete_article(db, article)
        await db.commit()
    except Exception:
        await db.rollback()
        raise

    await invalidate_cache_namespace(cache)


async def get_public_articles(
    db: AsyncSession,
    cache: RedisCache,
    *,
    limit: int = 20,
    offset: int = 0,
    publisher_id: uuid.UUID | None = None,
    topic_id: uuid.UUID | None = None,
    language: str | None = None,
    search: str | None = None,
) -> ArticleListResponse:
    cache_parameters = {
        "limit": limit,
        "offset": offset,
        "publisher_id": str(publisher_id) if publisher_id else None,
        "topic_id": str(topic_id) if topic_id else None,
        "language": language,
        "search": search,
    }

    fingerprint = hashlib.sha256(
        json.dumps(
            cache_parameters,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()

    async def load_articles() -> dict:
        articles, total = await article_repository.list_articles(
            db,
            limit=limit,
            offset=offset,
            published_only=True,
            publisher_id=publisher_id,
            topic_id=topic_id,
            language=language,
            search=search,
        )

        response = ArticleListResponse(
            items=[ArticleResponse.model_validate(article) for article in articles],
            total=total,
            limit=limit,
            offset=offset,
        )

        return response.model_dump(mode="json")

    cached_data = await get_or_set(
        cache,
        f"list:{fingerprint}",
        load_articles,
    )

    return ArticleListResponse.model_validate(cached_data)


async def get_managed_articles(
    db: AsyncSession,
    *,
    limit: int = 20,
    offset: int = 0,
    status: ArticleStatus | None = None,
    search: str | None = None,
) -> ArticleListResponse:
    articles, total = await article_repository.list_articles(
        db,
        limit=limit,
        offset=offset,
        published_only=False,
        status=status,
        search=search,
    )

    return ArticleListResponse(
        items=[ArticleResponse.model_validate(article) for article in articles],
        total=total,
        limit=limit,
        offset=offset,
    )


async def get_public_article_by_slug(
    db: AsyncSession,
    cache: RedisCache,
    slug: str,
) -> ArticleResponse:
    async def load_article() -> dict:
        article = await article_repository.get_article_by_slug(
            db,
            slug,
            published_only=True,
        )

        if article is None:
            raise ResourceNotFoundError("Article not found.")

        return ArticleResponse.model_validate(article).model_dump(mode="json")

    cached_data = await get_or_set(
        cache,
        f"detail:{slug}",
        load_article,
    )

    return ArticleResponse.model_validate(cached_data)
