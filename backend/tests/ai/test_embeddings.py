from unittest.mock import AsyncMock, Mock

import pytest

from app.ai.embeddings import EmbeddingService


@pytest.fixture
def embedding_service(monkeypatch):
    monkeypatch.setattr(
        "app.ai.embeddings.settings.google_api_key",
        "test-api-key",
    )

    monkeypatch.setattr(
        "app.ai.embeddings.settings.gemini_embedding_dimensions",
        768,
    )

    service = EmbeddingService.__new__(EmbeddingService)
    service._model = Mock()
    service._model.aembed_query = AsyncMock(return_value=[0.1] * 768)
    service._model.aembed_documents = AsyncMock(return_value=[[0.1] * 768, [0.2] * 768])

    return service


@pytest.mark.asyncio
async def test_embed_document(embedding_service):
    result = await embedding_service.embed_document("News article")

    assert len(result) == 768
    embedding_service._model.aembed_query.assert_awaited_once()


@pytest.mark.asyncio
async def test_embed_query(embedding_service):
    result = await embedding_service.embed_query("Search query")

    assert len(result) == 768


@pytest.mark.asyncio
async def test_embed_documents(embedding_service):
    result = await embedding_service.embed_documents(["Article one", "Article two"])

    assert len(result) == 2
    assert all(len(item) == 768 for item in result)


@pytest.mark.asyncio
async def test_empty_document_is_rejected(embedding_service):
    with pytest.raises(ValueError):
        await embedding_service.embed_document(" ")


@pytest.mark.asyncio
async def test_empty_query_is_rejected(embedding_service):
    with pytest.raises(ValueError):
        await embedding_service.embed_query("")


@pytest.mark.asyncio
async def test_empty_batch_returns_empty_list(embedding_service):
    result = await embedding_service.embed_documents([])

    assert result == []
    embedding_service._model.aembed_documents.assert_not_awaited()


@pytest.mark.asyncio
async def test_wrong_embedding_dimensions_are_rejected(
    embedding_service,
):
    embedding_service._model.aembed_query.return_value = [0.1] * 384

    with pytest.raises(RuntimeError, match="Expected 768"):
        await embedding_service.embed_query("Search query")
