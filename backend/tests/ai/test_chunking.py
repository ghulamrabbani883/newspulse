import pytest

from app.ai.chunking import chunk_article, split_text


def test_empty_text_returns_empty_list():
    assert split_text("") == []
    assert split_text("   ") == []


def test_short_text_returns_single_chunk():
    result = split_text("NewsPulse is a news platform.")

    assert len(result) == 1
    assert result[0] == "NewsPulse is a news platform."


def test_long_text_is_split():
    text = " ".join(["distributed systems"] * 100)

    chunks = split_text(
        text,
        chunk_size=200,
        overlap=30,
    )

    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)


def test_chunks_preserve_all_content():
    text = " ".join(f"word{i}" for i in range(100))

    chunks = split_text(
        text,
        chunk_size=100,
        overlap=20,
    )

    combined = " ".join(chunks)

    for word in text.split():
        assert word in combined


def test_overlap_preserves_context():
    text = " ".join(f"word{i}" for i in range(50))

    chunks = split_text(
        text,
        chunk_size=100,
        overlap=30,
    )

    assert len(chunks) > 1

    first_words = set(chunks[0].split())
    second_words = set(chunks[1].split())

    assert first_words.intersection(second_words)


@pytest.mark.parametrize(
    ("chunk_size", "overlap"),
    [
        (0, 0),
        (100, 100),
        (100, 150),
        (-1, 0),
    ],
)
def test_invalid_chunk_configuration(chunk_size, overlap):
    with pytest.raises(ValueError):
        split_text(
            "Some article content.",
            chunk_size=chunk_size,
            overlap=overlap,
        )


def test_chunk_article_includes_title():
    chunks = chunk_article(
        title="Distributed systems",
        content="Kafka and RabbitMQ serve different purposes.",
    )

    assert len(chunks) == 1
    assert "Distributed systems" in chunks[0]
    assert "Kafka" in chunks[0]


@pytest.mark.parametrize(
    ("title", "content"),
    [
        ("", "Some content"),
        ("   ", "Some content"),
        ("Valid title", ""),
        ("Valid title", "   "),
    ],
)
def test_chunk_article_rejects_empty_input(title, content):
    with pytest.raises(ValueError):
        chunk_article(title=title, content=content)
