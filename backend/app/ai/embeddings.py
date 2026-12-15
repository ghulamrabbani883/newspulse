from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import settings


class EmbeddingService:
    def __init__(self) -> None:
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY is not configured.")

        self._model = GoogleGenerativeAIEmbeddings(
            model=settings.gemini_embedding_model,
            google_api_key=settings.google_api_key,
            output_dimensionality=settings.gemini_embedding_dimensions,
            max_retries=settings.ai_max_retries,
            request_options={
                "timeout": settings.ai_request_timeout_seconds,
            },
        )

    async def embed_document(self, text: str) -> list[float]:
        self._validate_text(text)

        embedding = await self._model.aembed_query(
            text,
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=settings.gemini_embedding_dimensions,
        )

        self._validate_dimensions(embedding)
        return embedding

    async def embed_query(self, text: str) -> list[float]:
        self._validate_text(text)

        embedding = await self._model.aembed_query(
            text,
            task_type="RETRIEVAL_QUERY",
            output_dimensionality=settings.gemini_embedding_dimensions,
        )

        self._validate_dimensions(embedding)
        return embedding

    async def embed_documents(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        if not texts:
            return []

        for text in texts:
            self._validate_text(text)

        embeddings = await self._model.aembed_documents(
            texts,
            task_type="RETRIEVAL_DOCUMENT",
            output_dimensionality=settings.gemini_embedding_dimensions,
        )

        if len(embeddings) != len(texts):
            raise RuntimeError("Embedding count does not match document count.")

        for embedding in embeddings:
            self._validate_dimensions(embedding)

        return embeddings

    @staticmethod
    def _validate_text(text: str) -> None:
        if not text or not text.strip():
            raise ValueError("Embedding input cannot be empty.")

    @staticmethod
    def _validate_dimensions(embedding: list[float]) -> None:
        expected = settings.gemini_embedding_dimensions

        if len(embedding) != expected:
            raise RuntimeError(
                f"Expected {expected} embedding dimensions, received {len(embedding)}."
            )

        if not all(isinstance(value, (int, float)) for value in embedding):
            raise RuntimeError("Embedding contains non-numeric values.")


_embedding_service: EmbeddingService | None = None


def get_embedding_service() -> EmbeddingService:
    global _embedding_service

    if _embedding_service is None:
        _embedding_service = EmbeddingService()

    return _embedding_service
