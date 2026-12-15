from pydantic import BaseModel, Field


class RAGAnswerDraft(BaseModel):
    """Structured answer generated from retrieved article evidence."""

    answer: str = Field(
        min_length=1,
        max_length=6000,
        description="Answer grounded exclusively in the supplied sources.",
    )
    used_chunk_ids: list[str] = Field(
        default_factory=list,
        description="IDs of retrieved chunks that directly support the answer.",
    )


class RAGSource(BaseModel):
    """A validated source used to support a RAG answer."""

    chunk_id: str
    article_id: str
    article_title: str
    article_slug: str
    excerpt: str
    similarity: float


class RAGResponse(BaseModel):
    """Final answer and its validated evidence."""

    answer: str
    sources: list[RAGSource] = Field(default_factory=list)
    grounded: bool
