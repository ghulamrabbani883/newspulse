from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.ai.rag_schemas import RAGResponse
from app.ai.schemas import ArticleIntelligence


class AIIndexResponse(BaseModel):
    article_id: UUID
    task_id: str
    status: Literal["queued", "running", "succeeded", "failed"] = "queued"
    message: str = "Article indexing has been queued."


class AIIndexStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    article_id: UUID
    task_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    message: str
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None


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
