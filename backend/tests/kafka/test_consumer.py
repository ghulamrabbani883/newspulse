import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.kafka import consumer as consumer_module
from app.kafka.consumer import run_consumer
from app.kafka.topics import (
    ARTICLE_EVENTS_DLQ_TOPIC,
    ARTICLE_EVENTS_TOPIC,
)


def make_record():
    return SimpleNamespace(
        topic=ARTICLE_EVENTS_TOPIC,
        partition=0,
        offset=12,
        value={
            "event_id": "event-123",
            "event_type": "article.published",
            "aggregate_id": "article-456",
            "payload": {"article_id": "article-456"},
        },
    )


class FakeConsumer:
    def __init__(self, *args, **kwargs):
        self.record = make_record()
        self.commit = AsyncMock()
        self.start = AsyncMock()
        self.stop = AsyncMock()
        self.getone = AsyncMock(
            side_effect=[
                self.record,
                asyncio.CancelledError(),
            ]
        )


class FakeProducer:
    def __init__(self, *args, **kwargs):
        self.start = AsyncMock()
        self.stop = AsyncMock()
        self.send_and_wait = AsyncMock()


@pytest.fixture
def kafka_mocks(monkeypatch):
    fake_consumer = FakeConsumer()
    fake_producer = FakeProducer()

    monkeypatch.setattr(
        consumer_module,
        "AIOKafkaConsumer",
        lambda *args, **kwargs: fake_consumer,
    )
    monkeypatch.setattr(
        consumer_module,
        "AIOKafkaProducer",
        lambda *args, **kwargs: fake_producer,
    )

    monkeypatch.setattr(
        settings,
        "kafka_consumer_max_retries",
        3,
    )
    monkeypatch.setattr(
        settings,
        "kafka_consumer_retry_base_seconds",
        0,
    )
    monkeypatch.setattr(
        settings,
        "kafka_consumer_retry_max_seconds",
        0,
    )

    return fake_consumer, fake_producer


@pytest.mark.asyncio
async def test_successful_event_processing_commits_offset(kafka_mocks):
    fake_consumer, fake_producer = kafka_mocks
    handler = AsyncMock()

    with pytest.raises(asyncio.CancelledError):
        await run_consumer(
            group_id="test-group",
            handler=handler,
        )

    handler.assert_awaited_once_with(fake_consumer.record.value)
    fake_consumer.commit.assert_awaited_once()
    fake_producer.send_and_wait.assert_not_awaited()
    fake_consumer.start.assert_awaited_once()
    fake_consumer.stop.assert_awaited_once()
    fake_producer.start.assert_awaited_once()
    fake_producer.stop.assert_awaited_once()


@pytest.mark.asyncio
async def test_handler_retries_then_succeeds(kafka_mocks):
    fake_consumer, fake_producer = kafka_mocks
    handler = AsyncMock(
        side_effect=[
            RuntimeError("temporary failure"),
            RuntimeError("temporary failure"),
            None,
        ]
    )

    with pytest.raises(asyncio.CancelledError):
        await run_consumer(
            group_id="test-group",
            handler=handler,
        )

    assert handler.await_count == 3
    fake_consumer.commit.assert_awaited_once()
    fake_producer.send_and_wait.assert_not_awaited()


@pytest.mark.asyncio
async def test_exhausted_retries_publish_to_dlq_then_commit(kafka_mocks):
    fake_consumer, fake_producer = kafka_mocks
    handler = AsyncMock(side_effect=RuntimeError("permanent failure"))

    with pytest.raises(asyncio.CancelledError):
        await run_consumer(
            group_id="test-group",
            handler=handler,
        )

    assert handler.await_count == 3
    fake_producer.send_and_wait.assert_awaited_once()

    args = fake_producer.send_and_wait.await_args
    assert args.args[0] == ARTICLE_EVENTS_DLQ_TOPIC

    dead_letter = args.kwargs["value"]
    assert dead_letter["consumer_group"] == "test-group"
    assert dead_letter["original_topic"] == ARTICLE_EVENTS_TOPIC
    assert dead_letter["offset"] == 12
    assert dead_letter["event"]["event_id"] == "event-123"
    assert dead_letter["failed_attempts"] == 3
    assert dead_letter["error"] == "permanent failure"

    fake_consumer.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_dlq_publish_failure_does_not_commit_offset(kafka_mocks):
    fake_consumer, fake_producer = kafka_mocks
    handler = AsyncMock(side_effect=RuntimeError("handler failure"))
    fake_producer.send_and_wait.side_effect = RuntimeError("Kafka DLQ unavailable")

    with pytest.raises(RuntimeError, match="Kafka DLQ unavailable"):
        await run_consumer(
            group_id="test-group",
            handler=handler,
        )

    assert handler.await_count == 3
    fake_producer.send_and_wait.assert_awaited_once()
    fake_consumer.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_offset_commit_failure_is_not_retried_as_handler_failure(
    kafka_mocks,
):
    fake_consumer, fake_producer = kafka_mocks
    handler = AsyncMock()
    fake_consumer.commit.side_effect = RuntimeError("offset commit failed")

    with pytest.raises(RuntimeError, match="offset commit failed"):
        await run_consumer(
            group_id="test-group",
            handler=handler,
        )

    handler.assert_awaited_once()
    fake_consumer.commit.assert_awaited_once()
    fake_producer.send_and_wait.assert_not_awaited()
