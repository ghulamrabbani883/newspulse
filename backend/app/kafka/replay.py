import argparse
import asyncio
import json
import logging

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.structs import OffsetAndMetadata, TopicPartition

from app.core.config import settings
from app.kafka.topics import (
    ARTICLE_EVENTS_DLQ_TOPIC,
    ARTICLE_EVENTS_TOPIC,
)

logger = logging.getLogger(__name__)


async def _commit_record(consumer, record) -> None:
    """Commit only the DLQ record's partition and next offset."""

    partition = TopicPartition(record.topic, record.partition)

    await consumer.commit(
        {
            partition: OffsetAndMetadata(
                record.offset + 1,
                "",
            )
        }
    )


async def replay_dead_letter_events(
    *,
    target_group: str,
    limit: int = 100,
) -> int:
    """Replay DLQ events belonging to a specific consumer group.

    Replayed events are published back to the original events topic.
    The original event_id is preserved.

    Each DLQ record is committed independently, and only after:
    - Successful replay publication, or
    - Explicitly skipping a record that is malformed or belongs
      to another consumer group.
    """

    if not target_group.strip():
        raise ValueError("Target consumer group must not be empty.")

    if limit < 1:
        raise ValueError("Replay limit must be positive.")

    replay_group = f"newspulse-dlq-replay-{target_group}"

    consumer = AIOKafkaConsumer(
        ARTICLE_EVENTS_DLQ_TOPIC,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=replay_group,
        client_id=f"{settings.kafka_client_id}-replay",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        value_deserializer=lambda value: json.loads(value.decode("utf-8")),
        max_poll_records=1,
    )

    producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        client_id=f"{settings.kafka_client_id}-replay-producer",
        enable_idempotence=True,
        acks="all",
        value_serializer=lambda value: json.dumps(
            value,
            separators=(",", ":"),
        ).encode("utf-8"),
    )

    replayed = 0
    consumer_started = False
    producer_started = False

    try:
        await consumer.start()
        consumer_started = True

        await producer.start()
        producer_started = True

        while replayed < limit:
            records = await consumer.getmany(
                timeout_ms=3000,
                max_records=1,
            )

            if not records:
                break

            for partition_records in records.values():
                for record in partition_records:
                    dead_letter = record.value

                    if not isinstance(dead_letter, dict):
                        logger.error(
                            "Skipping malformed DLQ payload. partition=%s offset=%s",
                            record.partition,
                            record.offset,
                        )
                        await _commit_record(consumer, record)
                        continue

                    if dead_letter.get("consumer_group") != target_group:
                        await _commit_record(consumer, record)
                        continue

                    event = dead_letter.get("event")

                    if not isinstance(event, dict):
                        logger.error(
                            "Skipping DLQ record with invalid event. "
                            "partition=%s offset=%s",
                            record.partition,
                            record.offset,
                        )
                        await _commit_record(consumer, record)
                        continue

                    event_id = event.get("event_id")
                    aggregate_id = event.get("aggregate_id")

                    if not event_id or not aggregate_id:
                        logger.error(
                            "Skipping DLQ record with missing event identity. "
                            "partition=%s offset=%s",
                            record.partition,
                            record.offset,
                        )
                        await _commit_record(consumer, record)
                        continue

                    # Publish first. If this fails, leave the DLQ
                    # offset uncommitted so the record can be retried.
                    await producer.send_and_wait(
                        ARTICLE_EVENTS_TOPIC,
                        key=str(aggregate_id).encode("utf-8"),
                        value=event,
                    )

                    # Commit only after the original topic acknowledges.
                    await _commit_record(consumer, record)

                    replayed += 1

                    logger.info(
                        "Replayed Kafka event. event_id=%s "
                        "target_group=%s partition=%s offset=%s",
                        event_id,
                        target_group,
                        record.partition,
                        record.offset,
                    )

                    if replayed >= limit:
                        break

                if replayed >= limit:
                    break

        return replayed

    finally:
        if producer_started:
            await producer.stop()

        if consumer_started:
            await consumer.stop()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Replay NewsPulse Kafka dead-letter events."
    )
    parser.add_argument(
        "--target-group",
        required=True,
        help="Original consumer group that failed processing.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
    )

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    replayed = asyncio.run(
        replay_dead_letter_events(
            target_group=args.target_group,
            limit=args.limit,
        )
    )

    print(f"Replayed {replayed} Kafka events.")


if __name__ == "__main__":
    main()
