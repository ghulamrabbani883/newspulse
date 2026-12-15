from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.kafka import notification_consumer
from app.kafka.analytics_consumer import build_analytics_event_handler


class FakeAsyncSession:
    def __init__(self, *, rowcount=1):
        self.execute = AsyncMock(return_value=SimpleNamespace(rowcount=rowcount))
        self.commit = AsyncMock()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeSessionFactory:
    def __init__(self, *, rowcount=1):
        self.session = FakeAsyncSession(rowcount=rowcount)

    def __call__(self):
        return self.session


def make_article_event():
    return {
        "event_id": "11111111-1111-4111-8111-111111111111",
        "event_type": "article.published",
        "aggregate_id": "22222222-2222-4222-8222-222222222222",
        "occurred_at": datetime.now(UTC).isoformat(),
        "payload": {
            "article_id": "22222222-2222-4222-8222-222222222222",
        },
    }


@pytest.mark.asyncio
async def test_notification_consumer_dispatches_celery_task(monkeypatch):
    apply_async = Mock()
    index_async = Mock()
    record_job = AsyncMock()

    monkeypatch.setattr(
        notification_consumer.notify_article_followers,
        "apply_async",
        apply_async,
    )
    monkeypatch.setattr(
        notification_consumer.index_article,
        "apply_async",
        index_async,
    )
    monkeypatch.setattr(
        notification_consumer,
        "record_article_index_job",
        record_job,
    )

    event = make_article_event()

    await notification_consumer.handle_article_event(event)

    apply_async.assert_called_once_with(
        args=[event["payload"]["article_id"]],
        task_id=f"kafka-notification-{event['event_id']}",
    )
    index_async.assert_called_once_with(
        args=[event["payload"]["article_id"]],
        task_id=f"kafka-index-{event['event_id']}",
    )
    record_job.assert_awaited_once_with(
        f"kafka-index-{event['event_id']}",
        event["payload"]["article_id"],
    )


@pytest.mark.asyncio
async def test_notification_consumer_ignores_unsupported_event(monkeypatch):
    apply_async = AsyncMock()

    monkeypatch.setattr(
        notification_consumer.notify_article_followers,
        "apply_async",
        apply_async,
    )

    await notification_consumer.handle_article_event(
        {
            "event_id": "event-1",
            "event_type": "publisher.updated",
            "payload": {},
        }
    )

    apply_async.assert_not_called()


@pytest.mark.asyncio
async def test_analytics_consumer_persists_event():
    session_factory = FakeSessionFactory(rowcount=1)
    handler = build_analytics_event_handler(session_factory)

    event = make_article_event()

    await handler(event)

    session = session_factory.session

    session.execute.assert_awaited_once()
    session.commit.assert_awaited_once()

    statement = session.execute.await_args.args[0]

    assert statement.table.name == "analytics_events"


@pytest.mark.asyncio
async def test_analytics_consumer_ignores_duplicate_event():
    session_factory = FakeSessionFactory(rowcount=0)
    handler = build_analytics_event_handler(session_factory)

    await handler(make_article_event())

    session = session_factory.session

    session.execute.assert_awaited_once()
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_analytics_consumer_does_not_commit_when_insert_fails():
    session_factory = FakeSessionFactory()
    session_factory.session.execute.side_effect = RuntimeError("Database unavailable")

    handler = build_analytics_event_handler(session_factory)

    with pytest.raises(RuntimeError, match="Database unavailable"):
        await handler(make_article_event())

    session_factory.session.commit.assert_not_awaited()
