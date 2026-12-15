from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.api.dependencies import DatabaseSession, EditorOrAdmin
from app.api.news_dependencies import ArticleCache, FeedCache
from app.models.article import ArticleStatus
from app.schemas.article import (
    ArticleCreate,
    ArticleListResponse,
    ArticleResponse,
    ArticleUpdate,
)
from app.services import articles as article_service
from app.services.cache import invalidate_cache_namespace
from app.services.news_errors import (
    InvalidNewsOperationError,
    ResourceConflictError,
    ResourceNotFoundError,
)

router = APIRouter(prefix="/articles", tags=["Articles"])


def raise_news_http_error(exc: Exception) -> None:
    if isinstance(exc, ResourceNotFoundError):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, ResourceConflictError):
        code = status.HTTP_409_CONFLICT
    elif isinstance(exc, InvalidNewsOperationError):
        code = status.HTTP_422_UNPROCESSABLE_CONTENT
    else:
        raise exc

    raise HTTPException(
        status_code=code,
        detail=str(exc),
    ) from exc


@router.get("", response_model=ArticleListResponse)
async def list_articles(
    db: DatabaseSession,
    cache: ArticleCache,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    publisher_id: UUID | None = None,
    topic_id: UUID | None = None,
    language: Annotated[str | None, Query(max_length=12)] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
):
    return await article_service.get_public_articles(
        db,
        cache,
        limit=limit,
        offset=offset,
        publisher_id=publisher_id,
        topic_id=topic_id,
        language=language,
        search=search,
    )


@router.get("/manage", response_model=ArticleListResponse)
async def list_managed_articles(
    db: DatabaseSession,
    _: EditorOrAdmin,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    article_status: Annotated[ArticleStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
):
    return await article_service.get_managed_articles(
        db,
        limit=limit,
        offset=offset,
        status=article_status,
        search=search,
    )


@router.get("/{slug}", response_model=ArticleResponse)
async def get_article(
    slug: str,
    db: DatabaseSession,
    cache: ArticleCache,
):
    try:
        return await article_service.get_public_article_by_slug(
            db,
            cache,
            slug,
        )
    except ResourceNotFoundError as exc:
        raise_news_http_error(exc)


@router.post(
    "",
    response_model=ArticleResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_article(
    payload: ArticleCreate,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    current_user: EditorOrAdmin,
):
    try:
        article = await article_service.create_article(
            db,
            cache,
            author_id=current_user.id,
            **payload.model_dump(exclude={"topic_ids"}),
            topic_ids=payload.topic_ids,
        )
        await invalidate_cache_namespace(feed_cache)
        return article
    except (
        ResourceNotFoundError,
        ResourceConflictError,
        InvalidNewsOperationError,
    ) as exc:
        raise_news_http_error(exc)


@router.patch("/{article_id}", response_model=ArticleResponse)
async def update_article(
    article_id: UUID,
    payload: ArticleUpdate,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        article = await article_service.update_article(
            db,
            cache,
            article_id,
            payload.model_dump(exclude_unset=True),
        )
        await invalidate_cache_namespace(feed_cache)
        return article
    except (
        ResourceNotFoundError,
        ResourceConflictError,
        InvalidNewsOperationError,
    ) as exc:
        raise_news_http_error(exc)


@router.post("/{article_id}/publish", response_model=ArticleResponse)
async def publish_article(
    article_id: UUID,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        article = await article_service.publish_article(
            db,
            cache,
            article_id,
        )
        await invalidate_cache_namespace(feed_cache)
        return article

    except (
        ResourceNotFoundError,
        InvalidNewsOperationError,
    ) as exc:
        raise_news_http_error(exc)


@router.post("/{article_id}/archive", response_model=ArticleResponse)
async def archive_article(
    article_id: UUID,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        article = await article_service.archive_article(
            db,
            cache,
            article_id,
        )
        await invalidate_cache_namespace(feed_cache)
        return article
    except (
        ResourceNotFoundError,
        InvalidNewsOperationError,
    ) as exc:
        raise_news_http_error(exc)


@router.delete(
    "/{article_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_article(
    article_id: UUID,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        await article_service.delete_article(
            db,
            cache,
            article_id,
        )
        await invalidate_cache_namespace(feed_cache)
    except (
        ResourceNotFoundError,
        InvalidNewsOperationError,
    ) as exc:
        raise_news_http_error(exc)

    return Response(status_code=status.HTTP_204_NO_CONTENT)
