import hashlib
import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chunking import chunk_article
from app.ai.embeddings import EmbeddingService
from app.core.config import settings
from app.models.article import Article, ArticleStatus
from app.models.article_chunk import ArticleChunk

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    article_id: uuid.UUID
    article_title: str
    article_slug: str
    content: str
    similarity: float


class ArticleVectorStore:
    def __init__(
        self,
        embedding_service: EmbeddingService,
    ) -> None:
        self._embeddings = embedding_service

    async def prepare_article(
        self,
        *,
        title: str,
        content: str,
    ) -> tuple[list[str], list[list[float]]]:
        """Generate chunks and embeddings without holding a DB transaction."""

        chunks = chunk_article(title=title, content=content)
        if not chunks:
            raise ValueError("Article produced no chunks.")

        vectors: list[list[float]] = []
        batch_size = settings.rag_embedding_batch_size

        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            batch_vectors = await self._embeddings.embed_documents(batch)
            if len(batch_vectors) != len(batch):
                raise RuntimeError("Embedding count does not match chunk count.")
            vectors.extend(batch_vectors)

        if len(vectors) != len(chunks):
            raise RuntimeError("Incomplete article embeddings.")

        expected_dimensions = settings.gemini_embedding_dimensions
        if any(len(vector) != expected_dimensions for vector in vectors):
            raise ValueError("Article embedding dimensions do not match vector column.")

        return chunks, vectors

    async def persist_prepared_article(
        self,
        session: AsyncSession,
        *,
        article_id: uuid.UUID,
        prepared: tuple[list[str], list[list[float]]],
    ) -> int:
        """Atomically replace an article's chunks using precomputed vectors."""

        chunks, vectors = prepared
        if not chunks or len(chunks) != len(vectors):
            raise ValueError("Prepared chunks and embeddings are inconsistent.")

        await session.execute(
            delete(ArticleChunk).where(ArticleChunk.article_id == article_id)
        )

        records = [
            ArticleChunk(
                article_id=article_id,
                chunk_index=index,
                content=chunk,
                content_hash=hashlib.sha256(chunk.encode("utf-8")).hexdigest(),
                embedding=vector,
            )
            for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
        ]
        session.add_all(records)
        await session.flush()

        logger.info("Indexed article %s with %s chunks", article_id, len(records))
        return len(records)

    async def index_article(
        self,
        session: AsyncSession,
        *,
        article_id: uuid.UUID,
        title: str,
        content: str,
    ) -> int:
        """Convenience method; callers needing concurrency safety should lock first."""

        prepared = await self.prepare_article(title=title, content=content)
        return await self.persist_prepared_article(
            session,
            article_id=article_id,
            prepared=prepared,
        )

    async def delete_article(
        self,
        session: AsyncSession,
        *,
        article_id: uuid.UUID,
    ) -> int:
        result = await session.execute(
            delete(ArticleChunk).where(ArticleChunk.article_id == article_id)
        )

        await session.flush()

        return result.rowcount or 0

    async def search(
        self,
        session: AsyncSession,
        *,
        query: str,
        limit: int | None = None,
    ) -> list[RetrievedChunk]:
        if not query.strip():
            raise ValueError("Search query cannot be empty.")

        top_k = settings.rag_retrieval_top_k if limit is None else limit

        if top_k <= 0:
            raise ValueError("Retrieval limit must be positive.")

        query_embedding = await self._embeddings.embed_query(query)

        if len(query_embedding) != settings.gemini_embedding_dimensions:
            raise RuntimeError(
                "Query embedding dimensions do not match the vector column."
            )

        distance = ArticleChunk.embedding.cosine_distance(query_embedding).label(
            "distance"
        )

        statement = (
            select(
                ArticleChunk,
                Article.title,
                Article.slug,
                distance,
            )
            .join(
                Article,
                Article.id == ArticleChunk.article_id,
            )
            .where(
                Article.status == ArticleStatus.PUBLISHED.value,
            )
            .order_by(distance.asc())
            .limit(top_k)
        )

        result = await session.execute(statement)

        return [
            RetrievedChunk(
                chunk_id=chunk.id,
                article_id=chunk.article_id,
                article_title=title,
                article_slug=slug,
                content=chunk.content,
                similarity=max(0.0, min(1.0, 1.0 - float(score))),
            )
            for chunk, title, slug, score in result.all()
        ]
