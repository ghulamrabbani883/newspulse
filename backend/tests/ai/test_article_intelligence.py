from unittest.mock import AsyncMock, Mock

import pytest

from app.ai.article_intelligence import ArticleIntelligenceService
from app.ai.schemas import ArticleIntelligence, ExtractedEntity


@pytest.fixture
def intelligence_result():
    return ArticleIntelligence(
        summary="The government announced a new economic policy today.",
        key_points=[
            "The policy was announced today.",
            "It focuses on economic development.",
        ],
        topics=["Economy", "Government"],
        entities=[
            ExtractedEntity(
                name="Government",
                entity_type="ORGANIZATION",
            )
        ],
        language="English",
        sentiment="neutral",
        confidence=0.95,
    )


@pytest.fixture
def service_with_mock(monkeypatch, intelligence_result):
    monkeypatch.setattr(
        "app.ai.article_intelligence.settings.google_api_key",
        "test-api-key",
    )

    chain = Mock()
    chain.ainvoke = AsyncMock(return_value=intelligence_result)
    chain.with_retry.return_value = chain

    model = Mock()
    model.with_structured_output.return_value = chain

    monkeypatch.setattr(
        "app.ai.article_intelligence.ChatGoogleGenerativeAI",
        Mock(return_value=model),
    )

    return ArticleIntelligenceService(), chain


@pytest.mark.asyncio
async def test_analyze_article_returns_structured_output(
    service_with_mock,
    intelligence_result,
):
    service, chain = service_with_mock

    result = await service.analyze_article(
        title="New economic policy announced",
        content="The government announced a new economic policy today.",
    )

    assert result == intelligence_result
    chain.ainvoke.assert_awaited_once()


@pytest.mark.asyncio
async def test_analyze_article_passes_article_content(service_with_mock):
    service, chain = service_with_mock

    await service.analyze_article(
        title="Economic update",
        content="The government announced an economic update.",
    )

    messages = chain.ainvoke.await_args.args[0]

    assert "Economic update" in messages[1].content
    assert "government announced an economic update" in messages[1].content


@pytest.mark.asyncio
async def test_empty_title_is_rejected(service_with_mock):
    service, _ = service_with_mock

    with pytest.raises(ValueError, match="title"):
        await service.analyze_article(
            title=" ",
            content="Valid article content.",
        )


@pytest.mark.asyncio
async def test_empty_content_is_rejected(service_with_mock):
    service, _ = service_with_mock

    with pytest.raises(ValueError, match="content"):
        await service.analyze_article(
            title="Valid title",
            content=" ",
        )


def test_missing_api_key_is_rejected(monkeypatch):
    monkeypatch.setattr(
        "app.ai.article_intelligence.settings.google_api_key",
        "",
    )

    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        ArticleIntelligenceService()


@pytest.mark.asyncio
async def test_unexpected_model_response_is_rejected(
    service_with_mock,
):
    service, chain = service_with_mock
    chain.ainvoke.return_value = {"summary": "unexpected"}

    with pytest.raises(TypeError, match="unexpected response"):
        await service.analyze_article(
            title="Test",
            content="Test article content.",
        )
