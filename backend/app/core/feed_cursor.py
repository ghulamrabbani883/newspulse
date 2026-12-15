import base64
import binascii
import hashlib
import hmac
import json
import math
import re
import uuid
from datetime import datetime

from app.core.config import settings

_CURSOR_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,512}\.[A-Za-z0-9_-]{43}$")

_SIGNING_KEY = hmac.new(
    settings.jwt_secret_key.encode("utf-8"),
    b"newspulse:feed-cursor:v1",
    hashlib.sha256,
).digest()


class InvalidFeedCursorError(ValueError):
    """Raised when a feed cursor is malformed or invalid."""


def _validate_timestamp(value: datetime) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Cursor timestamps must be timezone-aware.")


def _encode_base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode_base64url(value: str) -> bytes:
    padded_value = value + "=" * (-len(value) % 4)
    return base64.b64decode(
        padded_value,
        altchars=b"-_",
        validate=True,
    )


def _sign_payload(encoded_payload: str) -> str:
    signature = hmac.new(
        _SIGNING_KEY,
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()

    return _encode_base64url(signature)


def encode_feed_cursor(
    as_of: datetime,
    score: float,
    published_at: datetime,
    article_id: uuid.UUID,
) -> str:
    _validate_timestamp(as_of)
    _validate_timestamp(published_at)

    if not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Cursor score must be between 0 and 1.")

    payload = {
        "as_of": as_of.isoformat(),
        "score": score,
        "published_at": published_at.isoformat(),
        "article_id": str(article_id),
    }

    encoded_payload = _encode_base64url(
        json.dumps(payload, separators=(",", ":")).encode("utf-8")
    )
    signature = _sign_payload(encoded_payload)

    return f"{encoded_payload}.{signature}"


def decode_feed_cursor(
    cursor: str,
) -> tuple[datetime, float, datetime, uuid.UUID]:
    if not isinstance(cursor, str) or not _CURSOR_PATTERN.fullmatch(cursor):
        raise InvalidFeedCursorError("Invalid feed cursor.")

    try:
        encoded_payload, provided_signature = cursor.split(".", maxsplit=1)

        expected_signature = _sign_payload(encoded_payload)

        if not hmac.compare_digest(provided_signature, expected_signature):
            raise InvalidFeedCursorError("Invalid feed cursor signature.")

        decoded = _decode_base64url(encoded_payload)
        payload = json.loads(decoded)

        expected_keys = {
            "as_of",
            "score",
            "published_at",
            "article_id",
        }

        if not isinstance(payload, dict) or set(payload) != expected_keys:
            raise ValueError("Invalid cursor payload.")

        if isinstance(payload["score"], bool) or not isinstance(
            payload["score"], (int, float)
        ):
            raise TypeError("Invalid cursor score.")

        as_of = datetime.fromisoformat(payload["as_of"])
        score = float(payload["score"])
        published_at = datetime.fromisoformat(payload["published_at"])
        article_id = uuid.UUID(payload["article_id"])

        _validate_timestamp(as_of)
        _validate_timestamp(published_at)

        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Invalid cursor score.")

        return as_of, score, published_at, article_id

    except InvalidFeedCursorError:
        raise
    except (
        ValueError,
        TypeError,
        KeyError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        binascii.Error,
    ) as exc:
        raise InvalidFeedCursorError("Invalid feed cursor.") from exc
