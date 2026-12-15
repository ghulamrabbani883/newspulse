import hashlib
import logging
from collections.abc import Callable
from typing import TypeVar

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T")

IDEMPOTENCY_TTL_SECONDS = 7 * 24 * 60 * 60


def build_idempotency_key(
    task_name: str,
    business_key: str,
) -> str:
    digest = hashlib.sha256(f"{task_name}:{business_key}".encode()).hexdigest()

    return f"newspulse:idempotency:v1:{digest}"


def execute_idempotently(
    *,
    task_name: str,
    business_key: str,
    operation: Callable[[], T],
) -> T | None:
    """Execute an operation once using Redis as a completion marker."""

    redis_client = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
    )

    key = build_idempotency_key(task_name, business_key)

    try:
        if redis_client.exists(key):
            logger.info(
                "Skipping duplicate task. task=%s key=%s",
                task_name,
                key,
            )
            return None

        result = operation()

        redis_client.set(
            key,
            "completed",
            ex=IDEMPOTENCY_TTL_SECONDS,
        )

        return result

    except RedisError:
        logger.exception(
            "Idempotency storage unavailable. task=%s",
            task_name,
        )
        raise
    finally:
        redis_client.close()
