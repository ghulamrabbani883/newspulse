import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.structs import (
    ConsumerRecord,
    OffsetAndMetadata,
    TopicPartition,
)

from app.core.config import settings
from app.kafka.topics import (
    ARTICLE_EVENTS_DLQ_TOPIC,
    ARTICLE_EVENTS_TOPIC,
)

logger = logging.getLogger(__name__)

EventHandler = Callable[[dict[str, Any]], Awaitable[None]]


async def _commit_record(
    consumer: AIOKafkaConsumer,
    record: ConsumerRecord,
) -> None:
    """Commit only the offset immediately after this record."""

    partition = TopicPartition(record.topic, record.partition)

    await consumer.commit(
        {
            partition: OffsetAndMetadata(
                record.offset + 1,
                "",
            )
        }
    )


async def run_consumer(
    *,
    group_id: str,
    handler: EventHandler,
) -> None:
    """Consume Kafka events with retries and dead-letter handling.

    Guarantees:
    - Automatic offset commits are disabled.
    - Handler failures receive bounded exponential retries.
    - Exhausted events are published to the DLQ.
    - Only the processed record's partition offset is committed.
    - Source offsets are committed only after successful processing
      or acknowledged DLQ publication.
    - Commit failures propagate and are never treated as handler failures.

    Processing is at-least-once. Handlers must be idempotent.
    """

    consumer = AIOKafkaConsumer(
        ARTICLE_EVENTS_TOPIC,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=group_id,
        client_id=f"{settings.kafka_client_id}-{group_id}",
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        value_deserializer=lambda value: json.loads(value.decode("utf-8")),
        max_poll_records=1,
    )

    dlq_producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        client_id=f"{settings.kafka_client_id}-{group_id}-dlq",
        enable_idempotence=True,
        acks="all",
        value_serializer=lambda value: json.dumps(
            value,
            default=str,
            separators=(",", ":"),
        ).encode("utf-8"),
    )

    consumer_started = False
    producer_started = False

    try:
        await consumer.start()
        consumer_started = True

        await dlq_producer.start()
        producer_started = True

        logger.info(
            "Kafka consumer started. group=%s topic=%s",
            group_id,
            ARTICLE_EVENTS_TOPIC,
        )

        while True:
            record: ConsumerRecord = await consumer.getone()

            processing_error: Exception | None = None

            for attempt in range(
                1,
                settings.kafka_consumer_max_retries + 1,
            ):
                try:
                    await handler(record.value)
                    processing_error = None

                    logger.info(
                        "Kafka event processed. group=%s event_id=%s "
                        "partition=%s offset=%s",
                        group_id,
                        record.value.get("event_id"),
                        record.partition,
                        record.offset,
                    )

                    break

                except Exception as exc:
                    processing_error = exc

                    if attempt < settings.kafka_consumer_max_retries:
                        delay = min(
                            settings.kafka_consumer_retry_base_seconds
                            * (2 ** (attempt - 1)),
                            settings.kafka_consumer_retry_max_seconds,
                        )

                        logger.exception(
                            "Kafka event processing failed. "
                            "group=%s event_id=%s attempt=%s/%s "
                            "retry_in=%.1fs",
                            group_id,
                            record.value.get("event_id"),
                            attempt,
                            settings.kafka_consumer_max_retries,
                            delay,
                        )

                        await asyncio.sleep(delay)

            if processing_error is None:
                # Commit only this record's partition and next offset.
                # Commit failures propagate so Kafka can redeliver.
                await _commit_record(consumer, record)
                continue

            dead_letter = {
                "consumer_group": group_id,
                "original_topic": record.topic,
                "partition": record.partition,
                "offset": record.offset,
                "event": record.value,
                "error": str(processing_error)[:2000],
                "failed_attempts": settings.kafka_consumer_max_retries,
            }

            # Do not commit the source record unless the DLQ broker
            # acknowledges the dead-letter publication.
            await dlq_producer.send_and_wait(
                ARTICLE_EVENTS_DLQ_TOPIC,
                key=str(record.value.get("event_id", record.offset)),
                value=dead_letter,
            )

            await _commit_record(consumer, record)

            logger.error(
                "Kafka event moved to DLQ. group=%s event_id=%s partition=%s offset=%s",
                group_id,
                record.value.get("event_id"),
                record.partition,
                record.offset,
            )

    finally:
        if producer_started:
            await dlq_producer.stop()

        if consumer_started:
            await consumer.stop()
