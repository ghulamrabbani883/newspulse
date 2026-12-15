from app.core.config import settings


def split_text(
    text: str,
    *,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[str]:
    if not text or not text.strip():
        return []

    size = settings.rag_chunk_size if chunk_size is None else chunk_size

    overlap_size = settings.rag_chunk_overlap if overlap is None else overlap

    if size <= 0:
        raise ValueError("Chunk size must be positive.")

    if not 0 <= overlap_size < size:
        raise ValueError("Overlap must be smaller than chunk size.")

    normalized = " ".join(text.split())

    if len(normalized) <= size:
        return [normalized]

    chunks: list[str] = []
    start = 0
    text_length = len(normalized)

    while start < text_length:
        end = min(start + size, text_length)

        if end < text_length:
            boundary = normalized.rfind(" ", start + size // 2, end)

            if boundary > start:
                end = boundary

        chunk = normalized[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        next_start = max(start + 1, end - overlap_size)

        while next_start < end and normalized[next_start].isspace():
            next_start += 1

        start = next_start

    return chunks


def chunk_article(
    *,
    title: str,
    content: str,
) -> list[str]:
    if not title.strip():
        raise ValueError("Article title cannot be empty.")

    if not content.strip():
        raise ValueError("Article content cannot be empty.")

    article_text = f"{title.strip()}\n\n{content.strip()}"

    return split_text(article_text)
