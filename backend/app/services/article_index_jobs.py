from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.article_index_job import ArticleIndexJob

STATUS_MESSAGES = {
    "queued": "Article indexing is queued.",
    "running": "Article indexing is in progress.",
    "succeeded": "Article indexing completed.",
    "failed": "Article indexing failed. Retry indexing from the article page.",
}


async def queue_article_index_job(
    db: AsyncSession,
    *,
    task_id: str,
    article_id: UUID,
) -> ArticleIndexJob:
    job = await db.get(ArticleIndexJob, task_id)
    if job is None:
        job = ArticleIndexJob(
            task_id=task_id,
            article_id=article_id,
            status="queued",
            message=STATUS_MESSAGES["queued"],
        )
        db.add(job)
    else:
        job.article_id = article_id
        job.status = "queued"
        job.message = STATUS_MESSAGES["queued"]
        job.updated_at = datetime.now(UTC)
        job.completed_at = None

    await db.commit()
    return job


async def update_article_index_job(
    db: AsyncSession,
    *,
    task_id: str,
    status: str,
) -> ArticleIndexJob:
    if status not in STATUS_MESSAGES:
        raise ValueError(f"Unsupported article indexing status: {status}")

    job = await db.get(ArticleIndexJob, task_id)
    if job is None:
        raise RuntimeError(f"Article indexing job {task_id} was not found.")

    now = datetime.now(UTC)
    job.status = status
    job.message = STATUS_MESSAGES[status]
    job.updated_at = now
    job.completed_at = now if status in {"succeeded", "failed"} else None
    await db.commit()
    return job
