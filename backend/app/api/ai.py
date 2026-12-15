import logging
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, status

from app.ai.article_intelligence import ArticleIntelligenceService
from app.ai.embeddings import EmbeddingService
from app.ai.rag import RAGService
from app.ai.vector_store import ArticleVectorStore
from app.api.dependencies import CurrentUser, DatabaseSession, EditorOrAdmin
from app.models.article import Article, ArticleStatus
from app.models.article_index_job import ArticleIndexJob
from app.schemas.ai import (
    AIIndexResponse,
    AIIndexStatusResponse,
    ArticleIntelligenceResponse,
    RAGQuestionRequest,
    RAGQuestionResponse,
    SemanticSearchRequest,
    SemanticSearchResponse,
    SemanticSearchResult,
)
from app.services.article_index_jobs import (
    STATUS_MESSAGES,
    queue_article_index_job,
    update_article_index_job,
)
from app.worker.tasks import index_article

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["AI"])


def get_vector_store() -> ArticleVectorStore:
    """Create a vector store using the configured embedding provider."""
    return ArticleVectorStore(EmbeddingService())


def raise_ai_unavailable(
    exc: TimeoutError | OSError,
) -> None:
    logger.exception("NewsPulse AI provider request failed")
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="The AI service could not complete the request.",
    ) from exc


@router.post(
    "/articles/{article_id}/index",
    response_model=AIIndexResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def queue_article_indexing(
    article_id: UUID,
    db: DatabaseSession,
    _: EditorOrAdmin,
):
    article = await db.get(Article, article_id)

    if article is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found.",
        )

    if article.status != ArticleStatus.PUBLISHED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only published articles can be indexed.",
        )

    task_id = str(uuid4())
    await queue_article_index_job(
        db,
        task_id=task_id,
        article_id=article_id,
    )

    try:
        index_article.apply_async(
            args=[str(article_id)],
            task_id=task_id,
        )
    except Exception as exc:
        logger.exception(
            "Could not queue article indexing. article_id=%s",
            article_id,
        )
        await update_article_index_job(
            db,
            task_id=task_id,
            status="failed",
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Article indexing is temporarily unavailable.",
        ) from exc

    return AIIndexResponse(
        article_id=article_id,
        task_id=task_id,
        status="queued",
        message=STATUS_MESSAGES["queued"],
    )


@router.get(
    "/tasks/{task_id}",
    response_model=AIIndexStatusResponse,
)
async def get_article_indexing_status(
    task_id: UUID,
    db: DatabaseSession,
    _: EditorOrAdmin,
):
    job = await db.get(ArticleIndexJob, str(task_id))
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article indexing task not found.",
        )

    return job


@router.post(
    "/articles/{article_id}/intelligence",
    response_model=ArticleIntelligenceResponse,
)
async def analyze_article(
    article_id: UUID,
    db: DatabaseSession,
    current_user: CurrentUser,
):
    article = await db.get(Article, article_id)

    if article is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found.",
        )

    # Members can analyze published news only.
    # Editors and admins may also analyze drafts and archived articles.
    if article.status != ArticleStatus.PUBLISHED.value and current_user.role not in {
        "editor",
        "admin",
    }:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Article not found.",
        )

    try:
        service = ArticleIntelligenceService()
        intelligence = await service.analyze_article(
            title=article.title,
            content=article.content,
        )
    except RuntimeError as exc:
        logger.exception("Article intelligence is not configured.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Article intelligence is not currently available.",
        ) from exc
    except (TimeoutError, OSError) as exc:
        raise_ai_unavailable(exc)

    return ArticleIntelligenceResponse(
        article_id=article.id,
        article_title=article.title,
        **intelligence.model_dump(),
    )


@router.post(
    "/search",
    response_model=SemanticSearchResponse,
)
async def semantic_search(
    payload: SemanticSearchRequest,
    db: DatabaseSession,
    _: CurrentUser,
):
    try:
        vector_store = get_vector_store()
        chunks = await vector_store.search(
            db,
            query=payload.query,
            limit=payload.limit,
        )
    except RuntimeError as exc:
        logger.exception("Semantic search is not configured.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Semantic search is not currently available.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except (TimeoutError, OSError) as exc:
        raise_ai_unavailable(exc)

    results = [
        SemanticSearchResult(
            chunk_id=chunk.chunk_id,
            article_id=chunk.article_id,
            article_title=chunk.article_title,
            article_slug=chunk.article_slug,
            excerpt=chunk.content,
            similarity=chunk.similarity,
        )
        for chunk in chunks
    ]

    return SemanticSearchResponse(
        query=payload.query,
        results=results,
        count=len(results),
    )


@router.post(
    "/ask",
    response_model=RAGQuestionResponse,
)
async def ask_newspulse(
    payload: RAGQuestionRequest,
    db: DatabaseSession,
    _: CurrentUser,
):
    try:
        vector_store = get_vector_store()
        service = RAGService(vector_store)

        response = await service.answer_question(
            db,
            payload.question,
        )
    except RuntimeError as exc:
        logger.exception("RAG service is not configured.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="NewsPulse AI research is not currently available.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except (TimeoutError, OSError) as exc:
        raise_ai_unavailable(exc)

    return response
