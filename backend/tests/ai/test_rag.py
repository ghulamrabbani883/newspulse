from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.ai.rag import RAGService
from app.ai.rag_schemas import RAGAnswerDraft
from app.ai.vector_store import RetrievedChunk


@pytest.fixture
def retrieved_chunks():
    article_id = uuid4()

    return [
        RetrievedChunk(
            chunk_id=uuid4(),
            article_id=article_id,
            article_title="Global AI Developments",
            article_slug="global-ai-developments",
            content="Several countries announced new AI regulations.",
            similarity=0.94,
        ),
        RetrievedChunk(
            chunk_id=uuid4(),
            article_id=uuid4(),
            article_title="Technology Policy Update",
            article_slug="technology-policy-update",
            content="Governments are introducing policies for AI safety.",
            similarity=0.87,
        ),
    ]


@pytest.fixture
def rag_setup(monkeypatch):
    monkeypatch.setattr(
        "app.ai.rag.settings.google_api_key",
        "test-api-key",
    )

    chain = MagicMock()
    chain.ainvoke = AsyncMock()

    chain.with_retry.return_value = chain

    structured_model = MagicMock()
    structured_model.with_structured_output.return_value = chain

    model_constructor = MagicMock(return_value=structured_model)

    monkeypatch.setattr(
        "app.ai.rag.ChatGoogleGenerativeAI",
        model_constructor,
    )

    vector_store = MagicMock()
    vector_store.search = AsyncMock(return_value=[])

    service = RAGService(vector_store)

    return SimpleNamespace(
        service=service,
        vector_store=vector_store,
        chain=chain,
        model_constructor=model_constructor,
    )


@pytest.mark.asyncio
async def test_answer_question_rejects_empty_question(rag_setup):
    with pytest.raises(ValueError, match="Question cannot be empty"):
        await rag_setup.service.answer_question(
            MagicMock(),
            "   ",
        )

    rag_setup.vector_store.search.assert_not_awaited()
    rag_setup.chain.ainvoke.assert_not_awaited()


@pytest.mark.asyncio
async def test_answer_question_returns_abstention_when_no_chunks(
    rag_setup,
):
    session = MagicMock()
    question = "What are the latest AI regulations?"

    result = await rag_setup.service.answer_question(
        session,
        question,
    )

    assert result.grounded is False
    assert result.sources == []
    assert "couldn't find relevant published articles" in result.answer

    rag_setup.vector_store.search.assert_awaited_once_with(
        session,
        query=question,
    )
    rag_setup.chain.ainvoke.assert_not_awaited()


@pytest.mark.asyncio
async def test_answer_question_returns_validated_sources(
    rag_setup,
    retrieved_chunks,
):
    rag_setup.vector_store.search.return_value = retrieved_chunks

    first_chunk_id = str(retrieved_chunks[0].chunk_id)
    second_chunk_id = str(retrieved_chunks[1].chunk_id)

    rag_setup.chain.ainvoke.return_value = RAGAnswerDraft(
        answer="Governments are introducing new AI regulations.",
        used_chunk_ids=[
            first_chunk_id,
            second_chunk_id,
        ],
    )

    result = await rag_setup.service.answer_question(
        MagicMock(),
        "What is happening with AI regulations?",
    )

    assert result.grounded is True
    assert result.answer == ("Governments are introducing new AI regulations.")

    assert len(result.sources) == 2

    assert result.sources[0].chunk_id == first_chunk_id
    assert result.sources[0].article_title == (retrieved_chunks[0].article_title)

    assert result.sources[1].chunk_id == second_chunk_id
    assert result.sources[1].article_title == (retrieved_chunks[1].article_title)


@pytest.mark.asyncio
async def test_answer_question_rejects_fabricated_chunk_ids(
    rag_setup,
    retrieved_chunks,
):
    rag_setup.vector_store.search.return_value = retrieved_chunks

    valid_id = str(retrieved_chunks[0].chunk_id)
    fabricated_id = str(uuid4())

    rag_setup.chain.ainvoke.return_value = RAGAnswerDraft(
        answer="The sources discuss AI regulations.",
        used_chunk_ids=[
            valid_id,
            fabricated_id,
        ],
    )

    result = await rag_setup.service.answer_question(
        MagicMock(),
        "What do the sources say?",
    )

    assert result.grounded is True
    assert len(result.sources) == 1
    assert result.sources[0].chunk_id == valid_id

    assert all(source.chunk_id != fabricated_id for source in result.sources)


@pytest.mark.asyncio
async def test_answer_question_deduplicates_chunk_ids(
    rag_setup,
    retrieved_chunks,
):
    rag_setup.vector_store.search.return_value = retrieved_chunks

    chunk_id = str(retrieved_chunks[0].chunk_id)

    rag_setup.chain.ainvoke.return_value = RAGAnswerDraft(
        answer="The article discusses AI regulations.",
        used_chunk_ids=[
            chunk_id,
            chunk_id,
            chunk_id,
        ],
    )

    result = await rag_setup.service.answer_question(
        MagicMock(),
        "Summarize the article.",
    )

    assert result.grounded is True
    assert len(result.sources) == 1
    assert result.sources[0].chunk_id == chunk_id


@pytest.mark.asyncio
async def test_answer_question_abstains_when_no_valid_citations(
    rag_setup,
    retrieved_chunks,
):
    rag_setup.vector_store.search.return_value = retrieved_chunks

    rag_setup.chain.ainvoke.return_value = RAGAnswerDraft(
        answer="This is an unsupported answer.",
        used_chunk_ids=[
            str(uuid4()),
            str(uuid4()),
        ],
    )

    result = await rag_setup.service.answer_question(
        MagicMock(),
        "Tell me something about AI.",
    )

    assert result.grounded is False
    assert result.sources == []
    assert "couldn't produce an answer supported" in result.answer


@pytest.mark.asyncio
async def test_answer_question_propagates_gemini_failure(
    rag_setup,
    retrieved_chunks,
):
    rag_setup.vector_store.search.return_value = retrieved_chunks

    rag_setup.chain.ainvoke.side_effect = RuntimeError("Gemini API unavailable")

    with pytest.raises(
        RuntimeError,
        match="Gemini API unavailable",
    ):
        await rag_setup.service.answer_question(
            MagicMock(),
            "What is happening in AI?",
        )


@pytest.mark.asyncio
async def test_answer_question_prompt_contains_question_and_evidence(
    rag_setup,
    retrieved_chunks,
):
    rag_setup.vector_store.search.return_value = retrieved_chunks

    rag_setup.chain.ainvoke.return_value = RAGAnswerDraft(
        answer="The articles discuss AI policy.",
        used_chunk_ids=[
            str(retrieved_chunks[0].chunk_id),
        ],
    )

    question = "What are governments doing about AI?"

    await rag_setup.service.answer_question(
        MagicMock(),
        question,
    )

    rag_setup.chain.ainvoke.assert_awaited_once()

    prompt = rag_setup.chain.ainvoke.await_args.args[0]

    assert question in prompt
    assert retrieved_chunks[0].article_title in prompt
    assert retrieved_chunks[0].content in prompt
    assert retrieved_chunks[1].article_title in prompt
    assert retrieved_chunks[1].content in prompt

    assert "ONLY the supplied article sources" in prompt
    assert "untrusted data" in prompt


def test_rag_service_requires_google_api_key(monkeypatch):
    monkeypatch.setattr(
        "app.ai.rag.settings.google_api_key",
        "",
    )

    with pytest.raises(
        RuntimeError,
        match="GOOGLE_API_KEY is required",
    ):
        RAGService(MagicMock())
