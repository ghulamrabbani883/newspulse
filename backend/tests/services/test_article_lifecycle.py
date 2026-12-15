
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.article import ArticleStatus
from app.models.outbox_event import OutboxEvent
from app.services import articles as article_service


@pytest.fixture
def db():
    session = MagicMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.refresh = AsyncMock()
    return session


@pytest.fixture
def article():
    return SimpleNamespace(
        id=uuid4(),
        publisher_id=uuid4(),
        title="Original title",
        content="Original article content",
        status=ArticleStatus.PUBLISHED.value,
        published_at=None,
    )


@pytest.fixture
def cache():
    return MagicMock()


@pytest.fixture
def cache_invalidation(monkeypatch):
    invalidate = AsyncMock()
    monkeypatch.setattr(
        article_service,
        "invalidate_cache_namespace",
        invalidate,
    )
    return invalidate


def get_added_event(db):
    events = [
        call.args[0]
        for call in db.add.call_args_list
        if isinstance(call.args[0], OutboxEvent)
    ]
    assert len(events) == 1
    return events[0]


@pytest.mark.asyncio
async def test_publish_article_creates_outbox_event(
    monkeypatch,
    db,
    cache,
    article,
    cache_invalidation,
):
    article.status = ArticleStatus.DRAFT.value

    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )
    monkeypatch.setattr(
        article_service,
        "_resolve_publisher",
        AsyncMock(),
    )

    result = await article_service.publish_article(
        db,
        cache,
        article.id,
    )

    event = get_added_event(db)

    assert result is article
    assert article.status == ArticleStatus.PUBLISHED.value
    assert event.event_type == "article.published"
    assert event.aggregate_id == article.id
    assert event.payload == {"article_id": str(article.id)}

    db.commit.assert_awaited_once()
    db.refresh.assert_awaited_once_with(article)
    cache_invalidation.assert_awaited_once_with(cache)


@pytest.mark.asyncio
async def test_update_published_article_creates_event_when_content_changes(
    monkeypatch,
    db,
    cache,
    article,
    cache_invalidation,
):
    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )

    async def update_article(*args, **kwargs):
        article.title = args[2]["title"]
        return article

    monkeypatch.setattr(
        article_service.article_repository,
        "update_article",
        AsyncMock(side_effect=update_article),
    )

    result = await article_service.update_article(
        db,
        cache,
        article.id,
        {"title": "Updated title"},
    )

    event = get_added_event(db)

    assert result.title == "Updated title"
    assert event.event_type == "article.updated"
    assert event.aggregate_id == article.id
    assert event.payload == {"article_id": str(article.id)}

    db.commit.assert_awaited_once()
    cache_invalidation.assert_awaited_once_with(cache)


@pytest.mark.asyncio
async def test_update_draft_article_does_not_create_event(
    monkeypatch,
    db,
    cache,
    article,
    cache_invalidation,
):
    article.status = ArticleStatus.DRAFT.value

    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )

    async def update_article(*args, **kwargs):
        article.title = args[2]["title"]
        return article

    monkeypatch.setattr(
        article_service.article_repository,
        "update_article",
        AsyncMock(side_effect=update_article),
    )

    await article_service.update_article(
        db,
        cache,
        article.id,
        {"title": "Updated draft"},
    )

    db.add.assert_not_called()
    db.commit.assert_awaited_once()
    cache_invalidation.assert_awaited_once_with(cache)


@pytest.mark.asyncio
async def test_update_published_article_without_content_change_does_not_create_event(
    monkeypatch,
    db,
    cache,
    article,
    cache_invalidation,
):
    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )
    monkeypatch.setattr(
        article_service.article_repository,
        "update_article",
        AsyncMock(return_value=article),
    )

    await article_service.update_article(
        db,
        cache,
        article.id,
        {"summary": "Updated summary"},
    )

    db.add.assert_not_called()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_archive_article_creates_outbox_event(
    monkeypatch,
    db,
    cache,
    article,
    cache_invalidation,
):
    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )

    result = await article_service.archive_article(
        db,
        cache,
        article.id,
    )

    event = get_added_event(db)

    assert result is article
    assert article.status == ArticleStatus.ARCHIVED.value
    assert event.event_type == "article.archived"
    assert event.aggregate_id == article.id
    assert event.payload == {"article_id": str(article.id)}

    db.commit.assert_awaited_once()
    db.refresh.assert_awaited_once_with(article)
    cache_invalidation.assert_awaited_once_with(cache)


@pytest.mark.asyncio
async def test_delete_article_creates_outbox_event(
    monkeypatch,
    db,
    cache,
    article,
    cache_invalidation,
):
    article.status = ArticleStatus.ARCHIVED.value

    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )

    delete_mock = AsyncMock()
    monkeypatch.setattr(
        article_service.article_repository,
        "delete_article",
        delete_mock,
    )

    result = await article_service.delete_article(
        db,
        cache,
        article.id,
    )

    event = get_added_event(db)

    assert result is None
    assert event.event_type == "article.deleted"
    assert event.aggregate_id == article.id
    assert event.payload == {"article_id": str(article.id)}

    delete_mock.assert_awaited_once_with(db, article)
    db.commit.assert_awaited_once()
    cache_invalidation.assert_awaited_once_with(cache)


@pytest.mark.asyncio
async def test_publish_rolls_back_when_commit_fails(
    monkeypatch,
    db,
    cache,
    article,
):
    article.status = ArticleStatus.DRAFT.value
    db.commit.side_effect = RuntimeError("Commit failed")

    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )
    monkeypatch.setattr(
        article_service,
        "_resolve_publisher",
        AsyncMock(),
    )

    with pytest.raises(RuntimeError, match="Commit failed"):
        await article_service.publish_article(
            db,
            cache,
            article.id,
        )

    db.rollback.assert_awaited_once()
    db.refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_rolls_back_when_commit_fails(
    monkeypatch,
    db,
    cache,
    article,
):
    db.commit.side_effect = RuntimeError("Commit failed")

    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )
    monkeypatch.setattr(
        article_service.article_repository,
        "update_article",
        AsyncMock(return_value=article),
    )

    with pytest.raises(RuntimeError, match="Commit failed"):
        await article_service.update_article(
            db,
            cache,
            article.id,
            {"title": "Updated title"},
        )

    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_archive_rolls_back_when_commit_fails(
    monkeypatch,
    db,
    cache,
    article,
):
    db.commit.side_effect = RuntimeError("Commit failed")

    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )

    with pytest.raises(RuntimeError, match="Commit failed"):
        await article_service.archive_article(
            db,
            cache,
            article.id,
        )

    db.rollback.assert_awaited_once()
    db.refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_rolls_back_when_commit_fails(
    monkeypatch,
    db,
    cache,
    article,
):
    article.status = ArticleStatus.ARCHIVED.value
    db.commit.side_effect = RuntimeError("Commit failed")

    monkeypatch.setattr(
        article_service.article_repository,
        "get_article",
        AsyncMock(return_value=article),
    )
    monkeypatch.setattr(
        article_service.article_repository,
        "delete_article",
        AsyncMock(),
    )

    with pytest.raises(RuntimeError, match="Commit failed"):
        await article_service.delete_article(
            db,
            cache,
            article.id,
        )

    db.rollback.assert_awaited_once()
