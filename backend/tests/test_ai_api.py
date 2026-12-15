from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.ai.rag_schemas import RAGResponse, RAGSource
from app.ai.schemas import ArticleIntelligence, ExtractedEntity
from app.api import ai as ai_api
from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.main import app
from app.models.article import ArticleStatus
from app.models.article_index_job import ArticleIndexJob


async def make_client(monkeypatch, *, user, article=None):
    db = MagicMock()
    db.get = AsyncMock(return_value=article)
    db.commit = AsyncMock()
    db.add = MagicMock()

    async def override_db():
        yield db

    async def override_user():
        return user

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user

    client = AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    )

    return client, db


@pytest.fixture(autouse=True)
def clear_dependency_overrides():
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def editor():
    return SimpleNamespace(
        id=uuid4(),
        role="editor",
        is_active=True,
    )


@pytest.fixture
def member():
    return SimpleNamespace(
        id=uuid4(),
        role="member",
        is_active=True,
    )


@pytest.fixture
def published_article():
    return SimpleNamespace(
        id=uuid4(),
        title="AI Regulation Update",
        content="Governments are introducing new AI regulations.",
        status=ArticleStatus.PUBLISHED.value,
    )


@pytest.mark.asyncio
async def test_index_article_queues_celery_task(
    monkeypatch,
    editor,
    published_article,
):
    client, db = await make_client(
        monkeypatch,
        user=editor,
        article=published_article,
    )
    db.get = AsyncMock(side_effect=[published_article, None])

    task = SimpleNamespace(id="task-123")
    queue_mock = MagicMock(return_value=task)

    monkeypatch.setattr(
        ai_api.index_article,
        "apply_async",
        queue_mock,
    )

    try:
        response = await client.post(f"/ai/articles/{published_article.id}/index")
    finally:
        await client.aclose()

    assert response.status_code == 202
    task_id = response.json()["task_id"]
    assert response.json()["status"] == "queued"
    assert task_id
    queue_mock.assert_called_once_with(
        args=[str(published_article.id)],
        task_id=task_id,
    )
    db.add.assert_called_once()
    assert isinstance(db.add.call_args.args[0], ArticleIndexJob)
    assert db.add.call_args.args[0].task_id == task_id
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_index_status_returns_persisted_task_state(
    monkeypatch,
    editor,
):
    task_id = uuid4()
    now = datetime.now(UTC)
    job = SimpleNamespace(
        article_id=uuid4(),
        task_id=str(task_id),
        status="succeeded",
        message="Article indexing completed.",
        created_at=now,
        updated_at=now,
        completed_at=now,
    )
    client, db = await make_client(monkeypatch, user=editor)
    db.get = AsyncMock(return_value=job)

    try:
        response = await client.get(f"/ai/tasks/{task_id}")
    finally:
        await client.aclose()

    assert response.status_code == 200
    assert response.json()["task_id"] == str(task_id)
    assert response.json()["status"] == "succeeded"
    db.get.assert_awaited_once_with(ArticleIndexJob, str(task_id))


@pytest.mark.asyncio
async def test_index_status_hides_unknown_task(
    monkeypatch,
    editor,
):
    task_id = uuid4()
    client, db = await make_client(monkeypatch, user=editor)
    db.get = AsyncMock(return_value=None)

    try:
        response = await client.get(f"/ai/tasks/{task_id}")
    finally:
        await client.aclose()

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_member_cannot_read_index_status(
    monkeypatch,
    member,
):
    client, _ = await make_client(monkeypatch, user=member)

    try:
        response = await client.get(f"/ai/tasks/{uuid4()}")
    finally:
        await client.aclose()

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_index_article_rejects_unpublished_article(
    monkeypatch,
    editor,
):
    article = SimpleNamespace(
        id=uuid4(),
        status=ArticleStatus.DRAFT.value,
    )

    client, _ = await make_client(
        monkeypatch,
        user=editor,
        article=article,
    )

    try:
        response = await client.post(f"/ai/articles/{article.id}/index")
    finally:
        await client.aclose()

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_member_cannot_index_article(
    monkeypatch,
    member,
    published_article,
):
    client, _ = await make_client(
        monkeypatch,
        user=member,
        article=published_article,
    )

    try:
        response = await client.post(f"/ai/articles/{published_article.id}/index")
    finally:
        await client.aclose()

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_article_intelligence_returns_structured_result(
    monkeypatch,
    member,
    published_article,
):
    intelligence = ArticleIntelligence(
        summary="Governments are introducing new AI regulations.",
        key_points=[
            "Governments are developing AI regulations.",
            "Regulatory frameworks are evolving.",
        ],
        topics=["Artificial Intelligence", "Regulation"],
        entities=[
            ExtractedEntity(
                name="Governments",
                entity_type="ORGANIZATION",
            )
        ],
        language="English",
        sentiment="neutral",
        confidence=0.95,
    )

    service = MagicMock()
    service.analyze_article = AsyncMock(
        return_value=intelligence,
    )

    monkeypatch.setattr(
        ai_api,
        "ArticleIntelligenceService",
        MagicMock(return_value=service),
    )

    client, _ = await make_client(
        monkeypatch,
        user=member,
        article=published_article,
    )

    try:
        response = await client.post(
            f"/ai/articles/{published_article.id}/intelligence"
        )
    finally:
        await client.aclose()

    assert response.status_code == 200
    assert response.json()["article_id"] == str(published_article.id)
    assert response.json()["summary"] == intelligence.summary
    service.analyze_article.assert_awaited_once()


@pytest.mark.asyncio
async def test_semantic_search_returns_article_chunks(
    monkeypatch,
    member,
):
    chunk = SimpleNamespace(
        chunk_id=uuid4(),
        article_id=uuid4(),
        article_title="AI Regulation Update",
        article_slug="ai-regulation-update",
        content="Governments are introducing new AI regulations.",
        similarity=0.91,
    )

    vector_store = MagicMock()
    vector_store.search = AsyncMock(return_value=[chunk])

    monkeypatch.setattr(
        ai_api,
        "get_vector_store",
        lambda: vector_store,
    )

    client, _ = await make_client(
        monkeypatch,
        user=member,
    )

    try:
        response = await client.post(
            "/ai/search",
            json={
                "query": "AI regulations",
                "limit": 5,
            },
        )
    finally:
        await client.aclose()

    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["results"][0]["similarity"] == 0.91


@pytest.mark.asyncio
async def test_rag_endpoint_returns_grounded_answer(
    monkeypatch,
    member,
):
    rag_response = RAGResponse(
        answer="The articles report evolving AI regulations.",
        grounded=True,
        sources=[
            RAGSource(
                chunk_id=str(uuid4()),
                article_id=str(uuid4()),
                article_title="AI Regulation Update",
                article_slug="ai-regulation-update",
                excerpt="Governments are introducing new AI regulations.",
                similarity=0.92,
            )
        ],
    )

    vector_store = MagicMock()
    service = MagicMock()
    service.answer_question = AsyncMock(
        return_value=rag_response,
    )

    monkeypatch.setattr(
        ai_api,
        "get_vector_store",
        lambda: vector_store,
    )
    monkeypatch.setattr(
        ai_api,
        "RAGService",
        MagicMock(return_value=service),
    )

    client, _ = await make_client(
        monkeypatch,
        user=member,
    )

    try:
        response = await client.post(
            "/ai/ask",
            json={"question": "What do the articles say about AI regulation?"},
        )
    finally:
        await client.aclose()

    assert response.status_code == 200
    assert response.json()["grounded"] is True
    assert len(response.json()["sources"]) == 1
    service.answer_question.assert_awaited_once()
