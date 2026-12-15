import asyncio
import logging
from collections.abc import Awaitable, Callable
from time import monotonic
from typing import TypeVar
from uuid import uuid4

from redis.exceptions import RedisError

from app.core.cache import RedisCache

logger = logging.getLogger(__name__)

T = TypeVar("T")

LOCK_TTL_MS = 30_000
LOCK_WAIT_TIMEOUT_SECONDS = 5.0
LOCK_POLL_INTERVAL_SECONDS = 0.05


async def get_or_set(
    cache: RedisCache,
    key: str,
    loader: Callable[[], Awaitable[T]],
    *,
    ttl: int | None = None,
) -> T:
    try:
        generation = await cache.get_generation()
        cached_value = await cache.get_at_generation(key, generation)

        if cached_value is not None:
            return cached_value

    except RedisError:
        logger.warning(
            "Redis cache read failed for key %s; falling back to source.",
            key,
            exc_info=True,
        )
        return await loader()

    lock_token = uuid4().hex
    deadline = monotonic() + LOCK_WAIT_TIMEOUT_SECONDS

    # Try to acquire the distributed lock.
    while True:
        try:
            acquired = await cache.acquire_lock(
                key,
                lock_token,
                ttl_ms=LOCK_TTL_MS,
            )
        except RedisError:
            logger.warning(
                "Redis lock acquisition failed for key %s; falling back to source.",
                key,
                exc_info=True,
            )
            return await loader()

        if acquired:
            break

        # Another request owns the lock. Wait and check whether
        # it has populated the cache.
        if monotonic() >= deadline:
            logger.warning(
                "Timed out waiting for cache lock for key %s; falling back to source.",
                key,
            )
            return await loader()

        await asyncio.sleep(LOCK_POLL_INTERVAL_SECONDS)

        try:
            generation = await cache.get_generation()
            cached_value = await cache.get_at_generation(key, generation)

            if cached_value is not None:
                return cached_value

        except RedisError:
            logger.warning(
                "Redis cache recheck failed for key %s; falling back to source.",
                key,
                exc_info=True,
            )
            return await loader()

    try:
        # Double-check after acquiring the lock. Another request
        # may have populated the cache just before we acquired it.
        try:
            generation = await cache.get_generation()
            cached_value = await cache.get_at_generation(key, generation)

        except RedisError:
            logger.warning(
                "Redis cache recheck failed for key %s; falling back to source.",
                key,
                exc_info=True,
            )
            return await loader()

        if cached_value is not None:
            return cached_value

        # Only the lock owner loads the source under normal conditions.
        value = await loader()

        try:
            await cache.set_if_generation(
                key,
                value,
                generation,
                ttl=ttl,
            )
        except RedisError:
            logger.warning(
                "Redis cache write failed for key %s; returning source result.",
                key,
                exc_info=True,
            )

        return value

    finally:
        try:
            await cache.release_lock(key, lock_token)
        except RedisError:
            logger.warning(
                "Redis lock release failed for key %s.",
                key,
                exc_info=True,
            )


async def invalidate_cached_key(
    cache: RedisCache,
    key: str,
) -> bool:
    try:
        return await cache.delete(key)
    except RedisError:
        logger.exception(
            "Redis cache invalidation failed for key %s.",
            key,
        )
        return False


async def invalidate_cache_namespace(cache: RedisCache) -> int:
    try:
        return await cache.invalidate_namespace()
    except RedisError:
        logger.exception(
            "Redis cache namespace invalidation failed: %s.",
            cache.namespace,
        )
        return 0
