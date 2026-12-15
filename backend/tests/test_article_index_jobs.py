from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.article_index_job import ArticleIndexJob
from app.services.article_index_jobs import (
    queue_article_index_job,
    update_article_index_job,
)


@pytest.mark.asyncio
async def test_queue_article_index_job_creates_queued_record():
    db = MagicMock()
    db.get = AsyncMock(return_value=None)
    db.add = MagicMock()
    db.commit = AsyncMock()
    article_id = uuid4()

    job = await queue_article_index_job(
        db,
        task_id="task-123",
        article_id=article_id,
    )

    assert isinstance(job, ArticleIndexJob)
    assert job.task_id == "task-123"
    assert job.article_id == article_id
    assert job.status == "queued"
    db.add.assert_called_once_with(job)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_requeue_article_index_job_resets_previous_terminal_state():
    job = SimpleNamespace(
        task_id="task-123",
        article_id=uuid4(),
        status="failed",
        message="Previous failure",
        completed_at=datetime.now(UTC),
    )
    db = MagicMock()
    db.get = AsyncMock(return_value=job)
    db.commit = AsyncMock()

    result = await queue_article_index_job(
        db,
        task_id=job.task_id,
        article_id=job.article_id,
    )

    assert result is job
    assert job.status == "queued"
    assert job.completed_at is None
    assert job.message == "Article indexing is queued."
    db.add.assert_not_called()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_article_index_job_tracks_terminal_completion():
    job = SimpleNamespace(
        task_id="task-123",
        article_id=uuid4(),
        status="running",
        message="Article indexing is in progress.",
        updated_at=None,
        completed_at=None,
    )
    db = MagicMock()
    db.get = AsyncMock(return_value=job)
    db.commit = AsyncMock()

    result = await update_article_index_job(
        db,
        task_id=job.task_id,
        status="succeeded",
    )

    assert result is job
    assert job.status == "succeeded"
    assert job.completed_at is not None
    assert job.updated_at == job.completed_at
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_article_index_job_rejects_unknown_status():
    db = MagicMock()

    with pytest.raises(ValueError, match="Unsupported article indexing status"):
        await update_article_index_job(
            db,
            task_id="task-123",
            status="unknown",
        )

    db.get.assert_not_called()
    db.commit.assert_not_called()
