import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.ai.vector_store import ArticleVectorStore


@pytest.fixture
def embedding_service():
    service = Mock()
    service.embed_documents = AsyncMock()
    service.embed_query = AsyncMock(return_value=[0.1] * 768)
    return service


@pytest.fixture
def vector_store(embedding_service):
    return ArticleVectorStore(embedding_service)


@pytest.fixture
def session():
    db = Mock()
    db.execute = AsyncMock()
    db.flush = AsyncMock()
    db.add_all = Mock()
    return db


@pytest.fixture
def article_content():
    return {
        "article_id": uuid.uuid4(),
        "title": "Distributed Systems",
        "content": " ".join(f"distributed systems word{i}" for i in range(300)),
    }


@pytest.mark.asyncio
async def test_index_article_creates_chunks(
    vector_store,
    embedding_service,
    session,
    article_content,
    monkeypatch,
):
    monkeypatch.setattr("app.ai.vector_store.settings.rag_chunk_size", 200)
    monkeypatch.setattr("app.ai.vector_store.settings.rag_chunk_overlap", 30)
    monkeypatch.setattr("app.ai.vector_store.settings.rag_embedding_batch_size", 50)

    async def generate_embeddings(texts):
        return [[0.1] * 768 for _ in texts]

    embedding_service.embed_documents.side_effect = generate_embeddings

    count = await vector_store.index_article(
        session,
        **article_content,
    )

    assert count > 1
    session.execute.assert_awaited_once()
    session.add_all.assert_called_once()
    session.flush.assert_awaited_once()

    records = session.add_all.call_args.args[0]

    assert len(records) == count
    assert all(record.article_id == article_content["article_id"] for record in records)
    assert all(len(record.embedding) == 768 for record in records)
    assert all(record.content_hash for record in records)


@pytest.mark.asyncio
async def test_index_article_generates_embeddings_in_batches(
    vector_store,
    embedding_service,
    session,
    article_content,
    monkeypatch,
):
    monkeypatch.setattr("app.ai.vector_store.settings.rag_chunk_size", 200)
    monkeypatch.setattr("app.ai.vector_store.settings.rag_chunk_overlap", 30)
    monkeypatch.setattr("app.ai.vector_store.settings.rag_embedding_batch_size", 2)

    async def generate_batch(texts):
        return [[0.1] * 768 for _ in texts]

    embedding_service.embed_documents.side_effect = generate_batch

    count = await vector_store.index_article(
        session,
        **article_content,
    )

    assert count > 2
    assert embedding_service.embed_documents.await_count > 1


@pytest.mark.asyncio
async def test_index_article_does_not_delete_existing_chunks_if_embedding_fails(
    vector_store,
    embedding_service,
    session,
    article_content,
):
    embedding_service.embed_documents.side_effect = RuntimeError("Gemini unavailable")

    with pytest.raises(RuntimeError, match="Gemini unavailable"):
        await vector_store.index_article(
            session,
            **article_content,
        )

    session.execute.assert_not_awaited()
    session.add_all.assert_not_called()
    session.flush.assert_not_awaited()


@pytest.mark.asyncio
async def test_index_article_rejects_incomplete_embeddings(
    vector_store,
    embedding_service,
    session,
    article_content,
):
    embedding_service.embed_documents.return_value = []

    with pytest.raises(
        RuntimeError,
        match="Embedding count does not match",
    ):
        await vector_store.index_article(
            session,
            **article_content,
        )

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_article_returns_deleted_count(
    vector_store,
    session,
):
    session.execute.return_value = SimpleNamespace(rowcount=5)

    article_id = uuid.uuid4()

    count = await vector_store.delete_article(
        session,
        article_id=article_id,
    )

    assert count == 5
    session.execute.assert_awaited_once()
    session.flush.assert_awaited_once()


@pytest.mark.asyncio
async def test_search_returns_ranked_chunks(
    vector_store,
    embedding_service,
    session,
):
    article_id = uuid.uuid4()
    chunk_id = uuid.uuid4()

    chunk = SimpleNamespace(
        id=chunk_id,
        article_id=article_id,
        content="Kafka provides distributed event streaming.",
    )

    session.execute.return_value = SimpleNamespace(
        all=lambda: [
            (
                chunk,
                "Understanding Kafka",
                "understanding-kafka",
                0.15,
            )
        ]
    )

    results = await vector_store.search(
        session,
        query="How does Kafka work?",
        limit=5,
    )

    assert len(results) == 1
    assert results[0].chunk_id == chunk_id
    assert results[0].article_id == article_id
    assert results[0].article_title == "Understanding Kafka"
    assert results[0].article_slug == "understanding-kafka"
    assert results[0].similarity == pytest.approx(0.85)

    embedding_service.embed_query.assert_awaited_once_with("How does Kafka work?")


@pytest.mark.asyncio
async def test_search_rejects_empty_query(
    vector_store,
    session,
    embedding_service,
):
    with pytest.raises(ValueError, match="query"):
        await vector_store.search(
            session,
            query=" ",
        )

    embedding_service.embed_query.assert_not_awaited()
    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_search_rejects_invalid_limit(
    vector_store,
    session,
):
    with pytest.raises(ValueError, match="limit"):
        await vector_store.search(
            session,
            query="Kafka",
            limit=0,
        )

    session.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_search_rejects_invalid_embedding_dimensions(
    vector_store,
    embedding_service,
    session,
):
    embedding_service.embed_query.return_value = [0.1] * 384

    with pytest.raises(RuntimeError, match="dimensions"):
        await vector_store.search(
            session,
            query="Kafka",
        )
