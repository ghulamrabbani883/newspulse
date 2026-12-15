import json
from typing import Any

from aiokafka import AIOKafkaProducer

from app.core.config import settings


class KafkaEventProducer:
    def __init__(self) -> None:
        self._producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        if self._producer is not None:
            return

        producer = AIOKafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            client_id=settings.kafka_client_id,
            enable_idempotence=True,
            acks="all",
            compression_type="gzip",
            value_serializer=lambda value: json.dumps(
                value,
                separators=(",", ":"),
            ).encode("utf-8"),
        )

        await producer.start()
        self._producer = producer

    async def publish(
        self,
        *,
        topic: str,
        key: str,
        value: dict[str, Any],
    ) -> None:
        if self._producer is None:
            raise RuntimeError("Kafka producer is not started.")

        await self._producer.send_and_wait(
            topic,
            key=key.encode("utf-8"),
            value=value,
        )

    async def stop(self) -> None:
        if self._producer is not None:
            producer = self._producer
            self._producer = None
            await producer.stop()
