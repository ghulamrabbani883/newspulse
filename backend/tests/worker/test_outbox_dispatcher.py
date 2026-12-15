import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.worker import tasks


class FakeSessionContext:
    async def __aenter__(self):
        return SimpleNamespace()

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeEngine:
    dispose = AsyncMock()


class FakeProducer:
    def __init__(self):
        self.start = AsyncMock()
        self.stop = AsyncMock()
        self.publish = AsyncMock()


def setup_dispatcher(monkeypatch, events, producer):
    engine = FakeEngine()

    monkeypatch.setattr(
        tasks,
        "create_async_engine",
        lambda *args, **kwargs: engine,
    )
    monkeypatch.setattr(
        tasks,
        "async_sessionmaker",
        lambda **kwargs: lambda: FakeSessionContext(),
    )
    monkeypatch.setattr(
        tasks,
        "KafkaEventProducer",
        lambda: producer,
    )
    monkeypatch.setattr(
        tasks,
        "claim_pending_events",
        AsyncMock(return_value=events),
    )

    return engine


def make_event():
    return SimpleNamespace(
        id=uuid.uuid4(),
        event_type="article.published",
        aggregate_id=uuid.uuid4(),
        created_at=datetime.now(UTC),
        payload={"article_id": str(uuid.uuid4())},
        attempts=1,
        lease_token=uuid.uuid4(),
    )


@pytest.mark.asyncio
async def test_dispatcher_publishes_and_marks_event(monkeypatch):
    event = make_event()
    producer = FakeProducer()
    setup_dispatcher(monkeypatch, [event], producer)

    mark_published = AsyncMock(return_value=True)
    reschedule = AsyncMock()

    monkeypatch.setattr(tasks, "mark_event_published", mark_published)
    monkeypatch.setattr(tasks, "reschedule_event", reschedule)

    result = await tasks._dispatch_outbox_events()

    assert result == 1
    producer.start.assert_awaited_once()
    producer.publish.assert_awaited_once()
    producer.stop.assert_awaited_once()

    publish_kwargs = producer.publish.await_args.kwargs
    assert publish_kwargs["key"] == str(event.aggregate_id)
    assert publish_kwargs["value"]["event_id"] == str(event.id)

    mark_published.assert_awaited_once()
    assert mark_published.await_args.kwargs["lease_token"] == event.lease_token
    reschedule.assert_not_awaited()


@pytest.mark.asyncio
async def test_dispatcher_reschedules_when_kafka_publish_fails(monkeypatch):
    event = make_event()
    producer = FakeProducer()
    producer.publish.side_effect = RuntimeError("Kafka unavailable")

    setup_dispatcher(monkeypatch, [event], producer)

    mark_published = AsyncMock()
    reschedule = AsyncMock(return_value=True)

    monkeypatch.setattr(tasks, "mark_event_published", mark_published)
    monkeypatch.setattr(tasks, "reschedule_event", reschedule)

    result = await tasks._dispatch_outbox_events()

    assert result == 0
    mark_published.assert_not_awaited()
    reschedule.assert_awaited_once()

    assert reschedule.await_args.kwargs["event_id"] == event.id
    assert reschedule.await_args.kwargs["lease_token"] == event.lease_token
    assert reschedule.await_args.kwargs["attempts"] == event.attempts
    assert "Kafka unavailable" in reschedule.await_args.kwargs["error"]

    producer.stop.assert_awaited_once()


@pytest.mark.asyncio
async def test_dispatcher_does_not_count_event_when_lease_is_lost(
    monkeypatch,
):
    event = make_event()
    producer = FakeProducer()
    setup_dispatcher(monkeypatch, [event], producer)

    mark_published = AsyncMock(return_value=False)
    reschedule = AsyncMock()

    monkeypatch.setattr(tasks, "mark_event_published", mark_published)
    monkeypatch.setattr(tasks, "reschedule_event", reschedule)

    result = await tasks._dispatch_outbox_events()

    assert result == 0
    producer.publish.assert_awaited_once()
    mark_published.assert_awaited_once()
    reschedule.assert_not_awaited()
    producer.stop.assert_awaited_once()
