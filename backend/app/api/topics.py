from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import DatabaseSession, EditorOrAdmin
from app.api.news_dependencies import ArticleCache, FeedCache
from app.repositories import topics as topic_repository
from app.schemas.topic import TopicCreate, TopicResponse, TopicUpdate
from app.services import topics as topic_service
from app.services.news_errors import (
    ResourceConflictError,
    ResourceNotFoundError,
)

router = APIRouter(prefix="/topics", tags=["Topics"])


@router.get("", response_model=list[TopicResponse])
async def list_topics(
    db: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    search: Annotated[str | None, Query(min_length=1, max_length=100)] = None,
):
    topics, _ = await topic_repository.list_topics(
        db,
        limit=limit,
        offset=offset,
        search=search,
    )
    return topics


@router.post(
    "",
    response_model=TopicResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_topic(
    payload: TopicCreate,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        return await topic_service.create_topic(
            db,
            cache,
            feed_cache,
            **payload.model_dump(),
        )
    except ResourceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch("/{topic_id}", response_model=TopicResponse)
async def update_topic(
    topic_id: UUID,
    payload: TopicUpdate,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        return await topic_service.update_topic(
            db,
            cache,
            feed_cache,
            topic_id,
            payload.model_dump(exclude_unset=True),
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ResourceConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
