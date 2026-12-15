import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import CurrentUser, DatabaseSession
from app.api.news_dependencies import FeedCache
from app.schemas.topic import TopicResponse
from app.services import user_topic_preferences as preference_service
from app.services.cache import invalidate_cache_namespace
from app.services.news_errors import ResourceNotFoundError

router = APIRouter(
    prefix="/account/topics",
    tags=["Topic Preferences"],
)


@router.get(
    "",
    response_model=list[TopicResponse],
)
async def get_topic_preferences(
    db: DatabaseSession,
    current_user: CurrentUser,
):
    """List topics followed by the authenticated user."""
    return await preference_service.get_user_topics(
        db,
        current_user.id,
    )


@router.put(
    "/{topic_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def follow_topic(
    topic_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    feed_cache: FeedCache,
) -> None:
    """Follow a topic and invalidate cached feeds."""
    try:
        await preference_service.follow_user_topic(
            db,
            current_user.id,
            topic_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    await invalidate_cache_namespace(feed_cache)


@router.delete(
    "/{topic_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unfollow_topic(
    topic_id: uuid.UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
    feed_cache: FeedCache,
) -> None:
    """Unfollow a topic and invalidate cached feeds."""
    try:
        await preference_service.unfollow_user_topic(
            db,
            current_user.id,
            topic_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    await invalidate_cache_namespace(feed_cache)
