import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.worker.outbox import (
    claim_pending_events,
    mark_event_published,
    reschedule_event,
)


def make_event(*, status="pending", attempts=0):
    return SimpleNamespace(
        id=uuid.uuid4(),
        status=status,
        attempts=attempts,
        locked_until=None,
        lease_token=None,
        created_at=None,
        aggregate_id=uuid.uuid4(),
        event_type="article.published",
        payload={"article_id": str(uuid.uuid4())},
    )


def make_db(*, events=None, rowcount=1):
    result = SimpleNamespace(
        scalars=lambda: SimpleNamespace(all=lambda: events or []),
        rowcount=rowcount,
    )

    db = SimpleNamespace(
        execute=AsyncMock(return_value=result),
        commit=AsyncMock(),
    )
    return db


@pytest.mark.asyncio
async def test_claim_assigns_unique_lease_tokens_and_increments_attempts():
    first = make_event(attempts=0)
    second = make_event(attempts=2)
    db = make_db(events=[first, second])

    claimed = await claim_pending_events(db)

    assert claimed == [first, second]
    assert first.status == "processing"
    assert second.status == "processing"
    assert first.lease_token is not None
    assert second.lease_token is not None
    assert first.lease_token != second.lease_token
    assert first.attempts == 1
    assert second.attempts == 3
    assert first.locked_until is not None
    assert second.locked_until is not None
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_reclaimed_event_receives_new_lease_token():
    event = make_event(status="processing", attempts=1)
    old_token = uuid.uuid4()
    event.lease_token = old_token

    db = make_db(events=[event])

    claimed = await claim_pending_events(db)

    assert claimed == [event]
    assert event.lease_token is not None
    assert event.lease_token != old_token
    assert event.attempts == 2
    assert event.status == "processing"


@pytest.mark.asyncio
async def test_current_lease_owner_can_mark_event_published():
    event_id = uuid.uuid4()
    lease_token = uuid.uuid4()
    db = make_db(rowcount=1)

    result = await mark_event_published(
        db,
        event_id=event_id,
        lease_token=lease_token,
    )

    assert result is True
    db.execute.assert_awaited_once()
    db.commit.assert_awaited_once()

    statement = db.execute.await_args.args[0]
    assert "lease_token" in str(statement)


@pytest.mark.asyncio
async def test_stale_lease_owner_cannot_mark_event_published():
    db = make_db(rowcount=0)

    result = await mark_event_published(
        db,
        event_id=uuid.uuid4(),
        lease_token=uuid.uuid4(),
    )

    assert result is False
    db.execute.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_current_lease_owner_can_reschedule_event():
    db = make_db(rowcount=1)

    result = await reschedule_event(
        db,
        event_id=uuid.uuid4(),
        lease_token=uuid.uuid4(),
        error="Kafka unavailable",
        attempts=2,
    )

    assert result is True
    db.execute.assert_awaited_once()
    db.commit.assert_awaited_once()

    statement = db.execute.await_args.args[0]
    assert "lease_token" in str(statement)


@pytest.mark.asyncio
async def test_stale_lease_owner_cannot_reschedule_event():
    db = make_db(rowcount=0)

    result = await reschedule_event(
        db,
        event_id=uuid.uuid4(),
        lease_token=uuid.uuid4(),
        error="Kafka unavailable",
        attempts=2,
    )

    assert result is False
    db.execute.assert_awaited_once()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_reschedule_truncates_error_message():
    db = make_db(rowcount=1)
    error = "x" * 3000

    await reschedule_event(
        db,
        event_id=uuid.uuid4(),
        lease_token=uuid.uuid4(),
        error=error,
        attempts=1,
    )

    statement = db.execute.await_args.args[0]
    values = statement.compile().params

    assert any(
        value == "x" * 2000 for value in values.values() if isinstance(value, str)
    )
