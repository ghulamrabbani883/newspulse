from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiokafka.structs import OffsetAndMetadata, TopicPartition

from app.kafka import replay

DLQ_TOPIC = "newspulse.article-events.dlq"


def make_record(
    *,
    partition: int = 0,
    offset: int = 10,
    consumer_group: str = "newspulse-notifications",
    event: dict | None = None,
):
    if event is None:
        event = {
            "event_id": f"event-{partition}-{offset}",
            "event_type": "article.published",
            "aggregate_id": f"article-{partition}-{offset}",
            "payload": {
                "article_id": f"article-{partition}-{offset}",
            },
        }

    return SimpleNamespace(
        topic=DLQ_TOPIC,
        partition=partition,
        offset=offset,
        value={
            "consumer_group": consumer_group,
            "event": event,
        },
    )


class FakeReplayConsumer:
    def __init__(self, *args, batches=None, **kwargs):
        self.start = AsyncMock()
        self.stop = AsyncMock()
        self.commit = AsyncMock()
        self.batches = list(batches or [])

    async def getmany(self, **kwargs):
        if self.batches:
            return self.batches.pop(0)

        return {}


class FakeReplayProducer:
    def __init__(self, *args, **kwargs):
        self.start = AsyncMock()
        self.stop = AsyncMock()
        self.send_and_wait = AsyncMock()


def install_fakes(monkeypatch, *, batches):
    fake_consumer = FakeReplayConsumer(batches=batches)
    fake_producer = FakeReplayProducer()

    monkeypatch.setattr(
        replay,
        "AIOKafkaConsumer",
        lambda *args, **kwargs: fake_consumer,
    )
    monkeypatch.setattr(
        replay,
        "AIOKafkaProducer",
        lambda *args, **kwargs: fake_producer,
    )

    return fake_consumer, fake_producer


def expected_commit(partition: int, offset: int):
    return {
        TopicPartition(DLQ_TOPIC, partition): OffsetAndMetadata(
            offset + 1,
            "",
        )
    }


@pytest.mark.asyncio
async def test_replay_preserves_event_identity(monkeypatch):
    record = make_record(
        partition=0,
        offset=10,
    )

    fake_consumer, fake_producer = install_fakes(
        monkeypatch,
        batches=[
            {
                TopicPartition(DLQ_TOPIC, 0): [record],
            }
        ],
    )

    count = await replay.replay_dead_letter_events(
        target_group="newspulse-notifications",
        limit=100,
    )

    assert count == 1

    fake_producer.send_and_wait.assert_awaited_once()

    args = fake_producer.send_and_wait.await_args

    assert args.args[0] == replay.ARTICLE_EVENTS_TOPIC
    assert args.kwargs["key"] == b"article-0-10"
    assert args.kwargs["value"]["event_id"] == "event-0-10"
    assert args.kwargs["value"]["aggregate_id"] == "article-0-10"

    fake_consumer.commit.assert_awaited_once_with(
        expected_commit(partition=0, offset=10)
    )


@pytest.mark.asyncio
async def test_replay_skips_events_for_other_consumer_groups(monkeypatch):
    record = make_record(
        partition=1,
        offset=20,
        consumer_group="newspulse-analytics",
    )

    fake_consumer, fake_producer = install_fakes(
        monkeypatch,
        batches=[
            {
                TopicPartition(DLQ_TOPIC, 1): [record],
            }
        ],
    )

    count = await replay.replay_dead_letter_events(
        target_group="newspulse-notifications",
        limit=100,
    )

    assert count == 0
    fake_producer.send_and_wait.assert_not_awaited()

    fake_consumer.commit.assert_awaited_once_with(
        expected_commit(partition=1, offset=20)
    )


@pytest.mark.asyncio
async def test_replay_skips_malformed_dlq_payload(monkeypatch):
    record = SimpleNamespace(
        topic=DLQ_TOPIC,
        partition=0,
        offset=30,
        value="not-a-dictionary",
    )

    fake_consumer, fake_producer = install_fakes(
        monkeypatch,
        batches=[
            {
                TopicPartition(DLQ_TOPIC, 0): [record],
            }
        ],
    )

    count = await replay.replay_dead_letter_events(
        target_group="newspulse-notifications",
        limit=100,
    )

    assert count == 0
    fake_producer.send_and_wait.assert_not_awaited()

    fake_consumer.commit.assert_awaited_once_with(
        expected_commit(partition=0, offset=30)
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "event",
    [
        {
            "event_type": "article.published",
            "aggregate_id": "article-1",
        },
        {
            "event_id": "event-1",
            "event_type": "article.published",
        },
    ],
)
async def test_replay_skips_events_with_missing_identity(
    monkeypatch,
    event,
):
    record = make_record(
        partition=0,
        offset=40,
        event=event,
    )

    fake_consumer, fake_producer = install_fakes(
        monkeypatch,
        batches=[
            {
                TopicPartition(DLQ_TOPIC, 0): [record],
            }
        ],
    )

    count = await replay.replay_dead_letter_events(
        target_group="newspulse-notifications",
        limit=100,
    )

    assert count == 0
    fake_producer.send_and_wait.assert_not_awaited()

    fake_consumer.commit.assert_awaited_once_with(
        expected_commit(partition=0, offset=40)
    )


@pytest.mark.asyncio
async def test_replay_commits_multiple_partitions_independently(
    monkeypatch,
):
    record_a = make_record(
        partition=0,
        offset=10,
    )
    record_b = make_record(
        partition=2,
        offset=25,
    )

    fake_consumer, _ = install_fakes(
        monkeypatch,
        batches=[
            {
                TopicPartition(DLQ_TOPIC, 0): [record_a],
                TopicPartition(DLQ_TOPIC, 2): [record_b],
            }
        ],
    )

    count = await replay.replay_dead_letter_events(
        target_group="newspulse-notifications",
        limit=100,
    )

    assert count == 2
    committed_partitions = [
        call.args[0] for call in fake_consumer.commit.await_args_list
    ]

    assert len(committed_partitions) == 2
    assert set(committed_partitions[0]) | set(committed_partitions[1]) == {
        TopicPartition(DLQ_TOPIC, 0),
        TopicPartition(DLQ_TOPIC, 2),
    }
    assert committed_partitions[0] != committed_partitions[1]


@pytest.mark.asyncio
async def test_replay_does_not_commit_when_publish_fails(monkeypatch):
    record = make_record(
        partition=0,
        offset=50,
    )

    fake_consumer, fake_producer = install_fakes(
        monkeypatch,
        batches=[
            {
                TopicPartition(DLQ_TOPIC, 0): [record],
            }
        ],
    )

    fake_producer.send_and_wait.side_effect = RuntimeError("Kafka publish failed")

    with pytest.raises(RuntimeError, match="Kafka publish failed"):
        await replay.replay_dead_letter_events(
            target_group="newspulse-notifications",
            limit=100,
        )

    fake_consumer.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_replay_respects_limit(monkeypatch):
    record_a = make_record(
        partition=0,
        offset=60,
    )
    record_b = make_record(
        partition=1,
        offset=70,
    )

    fake_consumer, fake_producer = install_fakes(
        monkeypatch,
        batches=[
            {
                TopicPartition(DLQ_TOPIC, 0): [record_a],
                TopicPartition(DLQ_TOPIC, 1): [record_b],
            }
        ],
    )

    count = await replay.replay_dead_letter_events(
        target_group="newspulse-notifications",
        limit=1,
    )

    assert count == 1
    assert fake_producer.send_and_wait.await_count == 1
    assert fake_consumer.commit.await_count == 1


@pytest.mark.asyncio
async def test_replay_rejects_invalid_limit():
    with pytest.raises(ValueError, match="positive"):
        await replay.replay_dead_letter_events(
            target_group="newspulse-notifications",
            limit=0,
        )


@pytest.mark.asyncio
async def test_replay_rejects_empty_target_group():
    with pytest.raises(ValueError, match="empty"):
        await replay.replay_dead_letter_events(
            target_group=" ",
            limit=100,
        )
