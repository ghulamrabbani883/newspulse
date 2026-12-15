import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from redis.exceptions import RedisError

from app.core.cache import RedisCache
from app.main import app
from app.services.cache import (
    get_or_set,
    invalidate_cache_namespace,
    invalidate_cached_key,
)


@pytest.mark.asyncio
async def test_cache_stores_and_retrieves_json():
    namespace = f"test-{uuid4().hex}"
    cache = RedisCache(app.state.redis, namespace=namespace)

    value = {
        "id": "article-123",
        "title": "Distributed Systems",
        "tags": ["AI", "engineering"],
    }

    await cache.set("article-123", value)

    assert await cache.get("article-123") == value

    await cache.invalidate_namespace()


@pytest.mark.asyncio
async def test_cache_delete_removes_entry():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    await cache.set("entry", {"value": 42})

    assert await cache.delete("entry") is True
    assert await cache.delete("entry") is False
    assert await cache.get("entry") is None


@pytest.mark.asyncio
async def test_cache_invalidation_is_namespace_scoped():
    redis = app.state.redis

    first = RedisCache(
        redis,
        namespace=f"test-{uuid4().hex}",
    )
    second = RedisCache(
        redis,
        namespace=f"test-{uuid4().hex}",
    )

    await first.set("one", {"value": 1})
    await first.set("two", {"value": 2})
    await second.set("one", {"value": 3})

    new_generation = await first.invalidate_namespace()

    assert new_generation == 1
    assert await first.get("one") is None
    assert await first.get("two") is None
    assert await second.get("one") == {"value": 3}

    await second.invalidate_namespace()


@pytest.mark.asyncio
async def test_cache_rejects_invalid_namespace():
    with pytest.raises(ValueError):
        RedisCache(
            app.state.redis,
            namespace="invalid namespace!",
        )


@pytest.mark.asyncio
async def test_cache_rejects_non_positive_ttl():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    with pytest.raises(ValueError):
        await cache.set("entry", {"value": 1}, ttl=0)


@pytest.mark.asyncio
async def test_get_or_set_loads_and_caches_on_miss():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    loader = AsyncMock(return_value={"title": "NewsPulse"})

    result = await get_or_set(cache, "article", loader)

    assert result == {"title": "NewsPulse"}
    loader.assert_awaited_once()
    assert await cache.get("article") == result

    await cache.invalidate_namespace()


@pytest.mark.asyncio
async def test_get_or_set_returns_cached_value_without_loading():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    await cache.set("article", {"title": "Cached article"})

    loader = AsyncMock(return_value={"title": "Database article"})

    result = await get_or_set(cache, "article", loader)

    assert result == {"title": "Cached article"}
    loader.assert_not_awaited()

    await cache.invalidate_namespace()


@pytest.mark.asyncio
async def test_get_or_set_falls_back_when_redis_read_fails(monkeypatch):
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    monkeypatch.setattr(
        cache,
        "get",
        AsyncMock(side_effect=RedisError("Redis unavailable")),
    )

    loader = AsyncMock(return_value={"title": "Database article"})

    result = await get_or_set(cache, "article", loader)

    assert result == {"title": "Database article"}
    loader.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_or_set_returns_source_when_redis_write_fails(monkeypatch):
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    monkeypatch.setattr(
        cache,
        "get",
        AsyncMock(return_value=None),
    )
    monkeypatch.setattr(
        cache,
        "set",
        AsyncMock(side_effect=RedisError("Redis unavailable")),
    )

    loader = AsyncMock(return_value={"title": "Database article"})

    result = await get_or_set(cache, "article", loader)

    assert result == {"title": "Database article"}
    loader.assert_awaited_once()


@pytest.mark.asyncio
async def test_invalidate_cached_key():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    await cache.set("article", {"title": "Old article"})

    assert await invalidate_cached_key(cache, "article") is True
    assert await cache.get("article") is None

    await cache.invalidate_namespace()


@pytest.mark.asyncio
async def test_invalidate_cache_namespace():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    await cache.set("one", {"value": 1})
    await cache.set("two", {"value": 2})

    new_generation = await invalidate_cache_namespace(cache)

    assert new_generation == 1
    assert await cache.get("one") is None
    assert await cache.get("two") is None


@pytest.mark.asyncio
async def test_old_generation_write_is_rejected_after_invalidation():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    generation = await cache.get_generation()

    await cache.invalidate_namespace()

    written = await cache.set_if_generation(
        "article",
        {"title": "Stale article"},
        generation,
    )

    assert written is False
    assert await cache.get("article") is None


@pytest.mark.asyncio
async def test_get_or_set_does_not_cache_stale_loader_result():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    loader_started = asyncio.Event()
    allow_loader_to_finish = asyncio.Event()

    async def loader():
        loader_started.set()
        await allow_loader_to_finish.wait()
        return {"title": "Old database result"}

    task = asyncio.create_task(get_or_set(cache, "article", loader))

    # Ensure get_or_set captured the generation and started loading.
    await asyncio.wait_for(loader_started.wait(), timeout=2)

    # Invalidate while the database loader is still running.
    await cache.invalidate_namespace()

    # Let the old database result return.
    allow_loader_to_finish.set()

    result = await task

    assert result == {"title": "Old database result"}

    # The stale result must not be written into the new generation.
    assert await cache.get("article") is None


@pytest.mark.asyncio
async def test_get_or_set_prevents_concurrent_cache_stampede():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    loader_started = asyncio.Event()
    allow_loader_to_finish = asyncio.Event()
    loader_call_count = 0

    async def loader():
        nonlocal loader_call_count
        loader_call_count += 1
        loader_started.set()

        await allow_loader_to_finish.wait()

        return {"title": "Shared result"}

    tasks = [
        asyncio.create_task(get_or_set(cache, "popular-feed", loader)) for _ in range(5)
    ]

    await asyncio.wait_for(loader_started.wait(), timeout=2)

    # Give the remaining requests time to encounter the lock.
    await asyncio.sleep(0.15)

    allow_loader_to_finish.set()

    results = await asyncio.gather(*tasks)

    assert loader_call_count == 1
    assert all(result == {"title": "Shared result"} for result in results)


@pytest.mark.asyncio
async def test_old_lock_owner_cannot_release_new_lock():
    cache = RedisCache(
        app.state.redis,
        namespace=f"test-{uuid4().hex}",
    )

    assert await cache.acquire_lock("article", "owner-1")

    # Simulate the first lock expiring and another owner acquiring it.
    await cache.redis.delete(cache._build_lock_key("article"))

    assert await cache.acquire_lock("article", "owner-2")

    released = await cache.release_lock("article", "owner-1")

    assert released is False

    # The second owner's lock must still exist.
    assert await cache.redis.get(cache._build_lock_key("article")) == "owner-2"

    assert await cache.release_lock("article", "owner-2")
