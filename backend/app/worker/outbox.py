import uuid
from datetime import timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outbox_event import OutboxEvent

OUTBOX_BATCH_SIZE = 50
OUTBOX_LEASE_SECONDS = 60


async def claim_pending_events(
    db: AsyncSession,
) -> list[OutboxEvent]:
    """Atomically claim pending or expired outbox events."""

    events_result = await db.execute(
        select(OutboxEvent)
        .where(
            OutboxEvent.available_at <= func.now(),
            or_(
                OutboxEvent.status == "pending",
                (
                    (OutboxEvent.status == "processing")
                    & (OutboxEvent.locked_until <= func.now())
                ),
            ),
        )
        .order_by(OutboxEvent.created_at, OutboxEvent.id)
        .limit(OUTBOX_BATCH_SIZE)
        .with_for_update(skip_locked=True)
    )

    events = list(events_result.scalars().all())

    for event in events:
        event.status = "processing"
        event.locked_until = func.now() + timedelta(seconds=OUTBOX_LEASE_SECONDS)
        event.lease_token = uuid.uuid4()
        event.attempts += 1

    await db.commit()

    return events


async def mark_event_published(
    db: AsyncSession,
    *,
    event_id: uuid.UUID,
    lease_token: uuid.UUID,
) -> bool:
    """Mark an event published only if this worker still owns its lease."""

    result = await db.execute(
        update(OutboxEvent)
        .where(
            OutboxEvent.id == event_id,
            OutboxEvent.status == "processing",
            OutboxEvent.lease_token == lease_token,
        )
        .values(
            status="published",
            published_at=func.now(),
            locked_until=None,
            lease_token=None,
            last_error=None,
        )
    )

    await db.commit()
    return result.rowcount == 1


async def reschedule_event(
    db: AsyncSession,
    *,
    event_id: uuid.UUID,
    lease_token: uuid.UUID,
    error: str,
    attempts: int,
) -> bool:
    """Reschedule only if this worker still owns the event lease."""

    delay_seconds = min(2 ** min(attempts, 8), 300)

    result = await db.execute(
        update(OutboxEvent)
        .where(
            OutboxEvent.id == event_id,
            OutboxEvent.status == "processing",
            OutboxEvent.lease_token == lease_token,
        )
        .values(
            status="pending",
            available_at=(func.now() + timedelta(seconds=delay_seconds)),
            locked_until=None,
            lease_token=None,
            last_error=error[:2000],
        )
    )

    await db.commit()
    return result.rowcount == 1
