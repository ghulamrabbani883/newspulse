from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.kafka import notification_consumer


@pytest.fixture
def celery_tasks(monkeypatch):
    notify = MagicMock()
    index = MagicMock()
    cleanup = MagicMock()
    record_job = AsyncMock()
    mark_failed = AsyncMock()

    monkeypatch.setattr(
        notification_consumer,
        "notify_article_followers",
        notify,
    )
    monkeypatch.setattr(
        notification_consumer,
        "index_article",
        index,
    )
    monkeypatch.setattr(
        notification_consumer,
        "remove_article_vectors",
        cleanup,
    )
    monkeypatch.setattr(
        notification_consumer,
        "record_article_index_job",
        record_job,
    )
    monkeypatch.setattr(
        notification_consumer,
        "mark_article_index_job_failed",
        mark_failed,
    )

    return {
        "notify": notify,
        "index": index,
        "cleanup": cleanup,
        "record_job": record_job,
        "mark_failed": mark_failed,
    }


@pytest.fixture
def article_event():
    return {
        "event_id": str(uuid4()),
        "event_type": "article.published",
        "aggregate_id": str(uuid4()),
        "payload": {
            "article_id": str(uuid4()),
        },
    }


@pytest.mark.asyncio
async def test_published_event_queues_notification_and_indexing(
    celery_tasks,
    article_event,
):
    await notification_consumer.handle_article_event(article_event)

    event_id = article_event["event_id"]
    article_id = article_event["payload"]["article_id"]

    celery_tasks["notify"].apply_async.assert_called_once_with(
        args=[article_id],
        task_id=f"kafka-notification-{event_id}",
    )

    celery_tasks["index"].apply_async.assert_called_once_with(
        args=[article_id],
        task_id=f"kafka-index-{event_id}",
    )
    celery_tasks["record_job"].assert_awaited_once_with(
        f"kafka-index-{event_id}",
        article_id,
    )

    celery_tasks["cleanup"].apply_async.assert_not_called()


@pytest.mark.asyncio
async def test_updated_event_queues_reindexing(
    celery_tasks,
    article_event,
):
    article_event["event_type"] = "article.updated"

    await notification_consumer.handle_article_event(article_event)

    event_id = article_event["event_id"]
    article_id = article_event["payload"]["article_id"]

    celery_tasks["index"].apply_async.assert_called_once_with(
        args=[article_id],
        task_id=f"kafka-index-{event_id}",
    )
    celery_tasks["record_job"].assert_awaited_once_with(
        f"kafka-index-{event_id}",
        article_id,
    )

    celery_tasks["notify"].apply_async.assert_not_called()
    celery_tasks["cleanup"].apply_async.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "event_type",
    [
        "article.archived",
        "article.deleted",
    ],
)
async def test_archive_and_delete_queue_vector_cleanup(
    celery_tasks,
    article_event,
    event_type,
):
    article_event["event_type"] = event_type

    await notification_consumer.handle_article_event(article_event)

    event_id = article_event["event_id"]
    article_id = article_event["payload"]["article_id"]

    celery_tasks["cleanup"].apply_async.assert_called_once_with(
        args=[article_id, event_id],
        task_id=f"kafka-vector-cleanup-{event_id}",
    )

    celery_tasks["notify"].apply_async.assert_not_called()
    celery_tasks["index"].apply_async.assert_not_called()


@pytest.mark.asyncio
async def test_unsupported_event_is_ignored(
    celery_tasks,
    article_event,
):
    article_event["event_type"] = "article.something_else"

    await notification_consumer.handle_article_event(article_event)

    celery_tasks["notify"].apply_async.assert_not_called()
    celery_tasks["index"].apply_async.assert_not_called()
    celery_tasks["cleanup"].apply_async.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("missing_field", "expected_exception"),
    [
        ("event_id", ValueError),
        ("payload", TypeError),
    ],
)
async def test_malformed_event_is_rejected(
    celery_tasks,
    article_event,
    missing_field,
    expected_exception,
):
    article_event.pop(missing_field)

    with pytest.raises(expected_exception):
        await notification_consumer.handle_article_event(article_event)


@pytest.mark.asyncio
async def test_event_without_article_id_is_rejected(
    celery_tasks,
    article_event,
):
    article_event["payload"] = {}

    with pytest.raises(ValueError, match="article_id"):
        await notification_consumer.handle_article_event(article_event)


@pytest.mark.asyncio
async def test_unsupported_event_does_not_require_article_metadata(
    celery_tasks,
):
    await notification_consumer.handle_article_event(
        {"event_type": "publisher.updated"}
    )

    celery_tasks["notify"].apply_async.assert_not_called()
    celery_tasks["index"].apply_async.assert_not_called()
    celery_tasks["cleanup"].apply_async.assert_not_called()
