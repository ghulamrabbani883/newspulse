from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.models.article import ArticleStatus
from app.worker import tasks


@pytest.fixture
def article():
    return SimpleNamespace(
        id=uuid4(),
        title="AI Regulation Update",
        content="Governments are introducing new AI regulations.",
        status=ArticleStatus.PUBLISHED.value,
    )


@pytest.fixture
def database_setup(monkeypatch):
    session = MagicMock()
    session.scalar = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()

    session_factory = MagicMock()
    session_factory.return_value.__aenter__ = AsyncMock(return_value=session)
    session_factory.return_value.__aexit__ = AsyncMock(return_value=False)

    engine = MagicMock()
    engine.dispose = AsyncMock()
    monkeypatch.setattr(tasks, "create_async_engine", MagicMock(return_value=engine))
    monkeypatch.setattr(
        tasks, "async_sessionmaker", MagicMock(return_value=session_factory)
    )
    monkeypatch.setattr(tasks, "claim_task", AsyncMock(return_value=True))
    monkeypatch.setattr(tasks, "complete_task", AsyncMock())
    monkeypatch.setattr(tasks, "release_task_claim", AsyncMock())

    return SimpleNamespace(
        session=session, session_factory=session_factory, engine=engine
    )


def make_vector_store(monkeypatch, *, prepared=None, chunk_count=4):
    store = MagicMock()
    store.prepare_article = AsyncMock(
        return_value=prepared or (["chunk-1"], [[0.1] * 768])
    )
    store.persist_prepared_article = AsyncMock(return_value=chunk_count)
    store.delete_article = AsyncMock(return_value=3)
    monkeypatch.setattr(tasks, "ArticleVectorStore", MagicMock(return_value=store))
    monkeypatch.setattr(tasks, "EmbeddingService", MagicMock())
    return store


@pytest.mark.asyncio
async def test_index_article_prepares_embeddings_then_persists_under_lock(
    monkeypatch, database_setup, article
):
    database_setup.session.scalar.side_effect = [article, article]
    store = make_vector_store(monkeypatch)

    result = await tasks._index_article(str(article.id))

    assert result == 4
    store.prepare_article.assert_awaited_once_with(
        title=article.title, content=article.content
    )
    store.persist_prepared_article.assert_awaited_once_with(
        database_setup.session,
        article_id=article.id,
        prepared=store.prepare_article.return_value,
    )
    tasks.complete_task.assert_awaited_once()
    tasks.release_task_claim.assert_not_awaited()
    database_setup.engine.dispose.assert_awaited_once()


@pytest.mark.asyncio
async def test_index_article_skips_missing_article(database_setup):
    database_setup.session.scalar.return_value = None
    assert await tasks._index_article(str(uuid4())) == 0
    tasks.claim_task.assert_not_awaited()
    tasks.complete_task.assert_not_awaited()


@pytest.mark.asyncio
async def test_index_article_skips_duplicate_claim(
    monkeypatch, database_setup, article
):
    database_setup.session.scalar.return_value = article
    monkeypatch.setattr(tasks, "claim_task", AsyncMock(return_value=False))
    store = make_vector_store(monkeypatch)

    assert await tasks._index_article(str(article.id)) == 0
    store.prepare_article.assert_not_awaited()
    store.persist_prepared_article.assert_not_awaited()


@pytest.mark.asyncio
async def test_index_article_discards_embeddings_if_article_changed_during_generation(
    monkeypatch, database_setup, article
):
    changed = SimpleNamespace(
        id=article.id,
        title="Updated title",
        content="Updated content",
        status=ArticleStatus.PUBLISHED.value,
    )
    database_setup.session.scalar.side_effect = [article, changed]
    store = make_vector_store(monkeypatch)

    assert await tasks._index_article(str(article.id)) == 0
    store.prepare_article.assert_awaited_once()
    store.persist_prepared_article.assert_not_awaited()
    database_setup.session.rollback.assert_awaited_once()
    tasks.release_task_claim.assert_awaited_once()
    tasks.complete_task.assert_not_awaited()


@pytest.mark.asyncio
async def test_index_article_removes_vectors_if_archived_during_generation(
    monkeypatch, database_setup, article
):
    archived = SimpleNamespace(
        id=article.id,
        title=article.title,
        content=article.content,
        status=ArticleStatus.ARCHIVED.value,
    )
    database_setup.session.scalar.side_effect = [article, archived]
    store = make_vector_store(monkeypatch)

    assert await tasks._index_article(str(article.id)) == 0
    store.prepare_article.assert_awaited_once()
    store.persist_prepared_article.assert_not_awaited()
    store.delete_article.assert_awaited_once_with(
        database_setup.session, article_id=article.id
    )
    tasks.complete_task.assert_awaited_once()


@pytest.mark.asyncio
async def test_index_article_handles_article_deleted_during_generation(
    monkeypatch, database_setup, article
):
    database_setup.session.scalar.side_effect = [article, None]
    store = make_vector_store(monkeypatch)

    assert await tasks._index_article(str(article.id)) == 0
    store.persist_prepared_article.assert_not_awaited()
    database_setup.session.execute.assert_awaited_once()
    tasks.complete_task.assert_awaited_once()


@pytest.mark.asyncio
async def test_index_article_for_initially_archived_article_cleans_vectors(
    monkeypatch, database_setup, article
):
    article.status = ArticleStatus.ARCHIVED.value
    database_setup.session.scalar.side_effect = [article, article]
    store = make_vector_store(monkeypatch)

    assert await tasks._index_article(str(article.id)) == 0
    store.prepare_article.assert_not_awaited()
    store.delete_article.assert_awaited_once_with(
        database_setup.session, article_id=article.id
    )
    tasks.complete_task.assert_awaited_once()


@pytest.mark.asyncio
async def test_index_article_releases_claim_on_embedding_failure(
    monkeypatch, database_setup, article
):
    database_setup.session.scalar.return_value = article
    store = make_vector_store(monkeypatch)
    store.prepare_article.side_effect = RuntimeError("Embedding generation failed")

    with pytest.raises(RuntimeError, match="Embedding generation failed"):
        await tasks._index_article(str(article.id))

    database_setup.session.rollback.assert_awaited_once()
    tasks.release_task_claim.assert_awaited_once()
    tasks.complete_task.assert_not_awaited()


@pytest.mark.asyncio
async def test_remove_article_vectors_deletes_archived_article_chunks(
    database_setup, article
):
    article.status = ArticleStatus.ARCHIVED.value
    database_setup.session.scalar.return_value = article
    database_setup.session.execute.return_value = SimpleNamespace(rowcount=5)

    result = await tasks._remove_article_vectors(str(article.id), str(uuid4()))

    assert result == 5
    database_setup.session.execute.assert_awaited_once()
    tasks.complete_task.assert_awaited_once()


@pytest.mark.asyncio
async def test_remove_article_vectors_deletes_chunks_if_article_is_missing(
    database_setup,
):
    database_setup.session.scalar.return_value = None
    database_setup.session.execute.return_value = SimpleNamespace(rowcount=2)

    result = await tasks._remove_article_vectors(str(uuid4()), str(uuid4()))

    assert result == 2
    database_setup.session.execute.assert_awaited_once()
    tasks.complete_task.assert_awaited_once()


@pytest.mark.asyncio
async def test_remove_article_vectors_ignores_stale_cleanup_for_republished_article(
    database_setup, article
):
    database_setup.session.scalar.return_value = article

    result = await tasks._remove_article_vectors(str(article.id), str(uuid4()))

    assert result == 0
    database_setup.session.execute.assert_not_awaited()
    tasks.complete_task.assert_awaited_once()


@pytest.mark.asyncio
async def test_remove_article_vectors_skips_duplicate_event(
    monkeypatch, database_setup
):
    monkeypatch_claim = AsyncMock(return_value=False)
    monkeypatch.setattr(tasks, "claim_task", monkeypatch_claim)
    result = await tasks._remove_article_vectors(str(uuid4()), str(uuid4()))
    assert result == 0
    monkeypatch_claim.assert_awaited_once()
    database_setup.session.scalar.assert_not_awaited()
    database_setup.session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_remove_article_vectors_releases_claim_on_failure(database_setup):
    database_setup.session.scalar.return_value = None
    database_setup.session.execute.side_effect = RuntimeError(
        "Database deletion failed"
    )

    with pytest.raises(RuntimeError, match="Database deletion failed"):
        await tasks._remove_article_vectors(str(uuid4()), str(uuid4()))

    database_setup.session.rollback.assert_awaited_once()
    tasks.release_task_claim.assert_awaited_once()
    tasks.complete_task.assert_not_awaited()


def test_article_index_fingerprint_is_deterministic():
    first = tasks._article_index_fingerprint("AI News", "Article content")
    second = tasks._article_index_fingerprint("AI News", "Article content")
    different = tasks._article_index_fingerprint("AI News", "Updated article content")
    assert first == second
    assert first != different
