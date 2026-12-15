import asyncio
import logging
import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.kafka.consumer import run_consumer
from app.models.analytics_event import AnalyticsEvent

logger = logging.getLogger(__name__)


def build_analytics_event_handler(
    session_factory: Callable[[], Any],
):
    """Build an idempotent analytics event persistence handler."""

    async def handle_article_event(event: dict) -> None:
        event_id = uuid.UUID(event["event_id"])
        aggregate_id = uuid.UUID(event["aggregate_id"])
        occurred_at = datetime.fromisoformat(event["occurred_at"])

        async with session_factory() as db:
            statement = (
                insert(AnalyticsEvent)
                .values(
                    event_id=event_id,
                    event_type=event["event_type"],
                    aggregate_id=aggregate_id,
                    payload=event["payload"],
                    occurred_at=occurred_at,
                )
                .on_conflict_do_nothing(
                    index_elements=["event_id"],
                )
            )

            result = await db.execute(statement)
            await db.commit()

            if result.rowcount:
                logger.info(
                    "Analytics event persisted. event_id=%s",
                    event_id,
                )
            else:
                logger.info(
                    "Duplicate analytics event ignored. event_id=%s",
                    event_id,
                )

    return handle_article_event


async def main() -> None:
    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
    )

    try:
        handler = build_analytics_event_handler(session_factory)

        await run_consumer(
            group_id=settings.kafka_analytics_group,
            handler=handler,
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
