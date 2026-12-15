from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import DatabaseSession, EditorOrAdmin
from app.api.news_dependencies import ArticleCache, FeedCache
from app.repositories import publishers as publisher_repository
from app.schemas.publisher import (
    PublisherCreate,
    PublisherListResponse,
    PublisherResponse,
    PublisherUpdate,
)
from app.services import publishers as publisher_service
from app.services.news_errors import (
    ResourceConflictError,
    ResourceNotFoundError,
)

router = APIRouter(prefix="/publishers", tags=["Publishers"])


@router.get("", response_model=list[PublisherResponse])
async def list_publishers(
    db: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    publishers, _ = await publisher_repository.list_publishers(
        db,
        limit=limit,
        offset=offset,
        active_only=True,
    )
    return publishers


@router.get("/manage", response_model=PublisherListResponse)
async def list_managed_publishers(
    db: DatabaseSession,
    _: EditorOrAdmin,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    publishers, total = await publisher_repository.list_publishers(
        db,
        limit=limit,
        offset=offset,
    )
    return PublisherListResponse(
        items=publishers,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=PublisherResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_publisher(
    payload: PublisherCreate,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        return await publisher_service.create_publisher(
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


@router.patch("/{publisher_id}", response_model=PublisherResponse)
async def update_publisher(
    publisher_id: UUID,
    payload: PublisherUpdate,
    db: DatabaseSession,
    cache: ArticleCache,
    feed_cache: FeedCache,
    _: EditorOrAdmin,
):
    try:
        return await publisher_service.update_publisher(
            db,
            cache,
            feed_cache,
            publisher_id,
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
