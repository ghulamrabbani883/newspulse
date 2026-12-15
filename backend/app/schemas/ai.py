from uuid import UUID

from pydantic import BaseModel, Field

from app.ai.rag_schemas import RAGResponse
from app.ai.schemas import ArticleIntelligence


class AIIndexResponse(BaseModel):
    article_id: UUID
    task_id: str
    status: str = "queued"
    message: str = "Article indexing has been queued."


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    limit: int = Field(default=5, ge=1, le=20)


class SemanticSearchResult(BaseModel):
    chunk_id: UUID
    article_id: UUID
    article_title: str
    article_slug: str
    excerpt: str
    similarity: float = Field(ge=0.0, le=1.0)


class SemanticSearchResponse(BaseModel):
    query: str
    results: list[SemanticSearchResult]
    count: int


class RAGQuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class RAGQuestionResponse(RAGResponse):
    pass


class ArticleIntelligenceResponse(ArticleIntelligence):
    article_id: UUID
    article_title: str
