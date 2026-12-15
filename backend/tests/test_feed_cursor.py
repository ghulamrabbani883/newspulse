import base64
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.core.feed_cursor import (
    InvalidFeedCursorError,
    decode_feed_cursor,
    encode_feed_cursor,
)


@pytest.fixture
def cursor_values():
    return {
        "as_of": datetime(2026, 12, 14, 10, 0, tzinfo=UTC),
        "score": 0.85,
        "published_at": datetime(2026, 12, 14, 9, 30, tzinfo=UTC),
        "article_id": uuid4(),
    }


def test_feed_cursor_round_trip(cursor_values):
    cursor = encode_feed_cursor(**cursor_values)

    decoded = decode_feed_cursor(cursor)

    assert decoded == (
        cursor_values["as_of"],
        cursor_values["score"],
        cursor_values["published_at"],
        cursor_values["article_id"],
    )


def test_feed_cursor_contains_signature(cursor_values):
    cursor = encode_feed_cursor(**cursor_values)

    assert cursor.count(".") == 1


def test_feed_cursor_rejects_payload_tampering(cursor_values):
    cursor = encode_feed_cursor(**cursor_values)
    payload, signature = cursor.split(".")

    replacement = "A" if payload[0] != "A" else "B"
    tampered_payload = replacement + payload[1:]
    tampered_cursor = f"{tampered_payload}.{signature}"

    with pytest.raises(InvalidFeedCursorError):
        decode_feed_cursor(tampered_cursor)


def test_feed_cursor_rejects_signature_tampering(cursor_values):
    cursor = encode_feed_cursor(**cursor_values)
    payload, signature = cursor.split(".")

    replacement = "A" if signature[0] != "A" else "B"
    tampered_signature = replacement + signature[1:]

    with pytest.raises(InvalidFeedCursorError):
        decode_feed_cursor(f"{payload}.{tampered_signature}")


def test_feed_cursor_rejects_missing_signature(cursor_values):
    cursor = encode_feed_cursor(**cursor_values)
    payload = cursor.split(".")[0]

    with pytest.raises(InvalidFeedCursorError):
        decode_feed_cursor(payload)


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "invalid",
        "not.a.valid.cursor",
        "!!!!.invalid",
        "a." + ("A" * 42),
    ],
)
def test_feed_cursor_rejects_malformed_tokens(cursor):
    with pytest.raises(InvalidFeedCursorError):
        decode_feed_cursor(cursor)


def test_feed_cursor_rejects_legacy_unsigned_cursor(cursor_values):
    payload = {
        "as_of": cursor_values["as_of"].isoformat(),
        "score": cursor_values["score"],
        "published_at": cursor_values["published_at"].isoformat(),
        "article_id": str(cursor_values["article_id"]),
    }

    import json

    encoded = (
        base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode())
        .rstrip(b"=")
        .decode()
    )

    with pytest.raises(InvalidFeedCursorError):
        decode_feed_cursor(encoded)


@pytest.mark.parametrize("score", [-0.1, 1.1, float("inf"), float("nan")])
def test_feed_cursor_rejects_invalid_score(cursor_values, score):
    with pytest.raises(ValueError):
        encode_feed_cursor(
            cursor_values["as_of"],
            score,
            cursor_values["published_at"],
            cursor_values["article_id"],
        )
