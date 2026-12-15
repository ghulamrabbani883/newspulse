import asyncio
import logging

from app.core.config import settings
from app.kafka.consumer import run_consumer
from app.worker.tasks import (
    index_article,
    notify_article_followers,
    remove_article_vectors,
)

logger = logging.getLogger(__name__)

SUPPORTED_EVENTS = {
    "article.published",
    "article.updated",
    "article.archived",
    "article.deleted",
}


async def handle_article_event(event: dict) -> None:
    """Dispatch article lifecycle events to independent Celery tasks."""

    event_type = event.get("event_type")

    # Ignore unrelated events before validating article-specific metadata.
    if event_type not in SUPPORTED_EVENTS:
        logger.warning(
            "Ignoring unsupported article event. event_type=%s",
            event_type,
        )
        return

    event_id = event.get("event_id")
    payload = event.get("payload")

    if not isinstance(payload, dict):
        raise TypeError("Article event payload must be an object.")

    article_id = payload.get("article_id")

    if not event_id or not article_id:
        raise ValueError("Article event must contain event_id and payload.article_id.")

    if event_type == "article.published":
        notify_article_followers.apply_async(
            args=[article_id],
            task_id=f"kafka-notification-{event_id}",
        )

        index_article.apply_async(
            args=[article_id],
            task_id=f"kafka-index-{event_id}",
        )

        logger.info(
            "Article publication tasks queued. event_id=%s article_id=%s",
            event_id,
            article_id,
        )

    elif event_type == "article.updated":
        index_article.apply_async(
            args=[article_id],
            task_id=f"kafka-index-{event_id}",
        )

        logger.info(
            "Article reindexing task queued. event_id=%s article_id=%s",
            event_id,
            article_id,
        )

    elif event_type in {
        "article.archived",
        "article.deleted",
    }:
        remove_article_vectors.apply_async(
            args=[article_id, event_id],
            task_id=f"kafka-vector-cleanup-{event_id}",
        )

        logger.info(
            "Article vector cleanup queued. event_type=%s event_id=%s article_id=%s",
            event_type,
            event_id,
            article_id,
        )


async def main() -> None:
    await run_consumer(
        group_id=settings.kafka_notification_group,
        handler=handle_article_event,
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
