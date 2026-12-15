from datetime import timedelta

from sqlalchemy import func, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task_execution import TaskExecution

TASK_LEASE_SECONDS = 300


async def claim_task(
    db: AsyncSession,
    *,
    task_name: str,
    idempotency_key: str,
) -> bool:
    """Atomically claim a new or expired task execution."""

    lease_expiry = func.now() + timedelta(seconds=TASK_LEASE_SECONDS)

    statement = (
        insert(TaskExecution)
        .values(
            task_name=task_name,
            idempotency_key=idempotency_key,
            status="processing",
            lease_until=lease_expiry,
        )
        .on_conflict_do_update(
            index_elements=["idempotency_key"],
            set_={
                "status": "processing",
                "lease_until": lease_expiry,
                "completed_at": None,
                "task_name": task_name,
            },
            where=or_(
                TaskExecution.status == "failed",
                (
                    (TaskExecution.status == "processing")
                    & (TaskExecution.lease_until <= func.now())
                ),
            ),
        )
        .returning(TaskExecution.id)
    )

    result = await db.execute(statement)
    claimed = result.scalar_one_or_none() is not None

    await db.commit()
    return claimed


async def complete_task(
    db: AsyncSession,
    *,
    idempotency_key: str,
) -> None:
    """Mark a claimed task as completed."""

    from sqlalchemy import update

    statement = (
        update(TaskExecution)
        .where(
            TaskExecution.idempotency_key == idempotency_key,
            TaskExecution.status == "processing",
        )
        .values(
            status="completed",
            completed_at=func.now(),
            lease_until=None,
        )
    )

    result = await db.execute(statement)

    if result.rowcount != 1:
        await db.rollback()
        raise RuntimeError("Task execution claim was lost.")

    await db.commit()


async def release_task_claim(
    db: AsyncSession,
    *,
    idempotency_key: str,
) -> None:
    """Release a failed task claim so a retry can acquire it."""

    from sqlalchemy import delete

    statement = delete(TaskExecution).where(
        TaskExecution.idempotency_key == idempotency_key,
        TaskExecution.status == "processing",
    )

    await db.execute(statement)
    await db.commit()
