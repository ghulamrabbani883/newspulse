from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis

from app.core.cache import RedisCache
from app.core.redis_dependency import get_redis


def get_article_cache(
    redis: Annotated[Redis, Depends(get_redis)],
) -> RedisCache:
    return RedisCache(redis, namespace="articles")


ArticleCache = Annotated[
    RedisCache,
    Depends(get_article_cache),
]


def get_feed_cache(
    redis: Annotated[Redis, Depends(get_redis)],
) -> RedisCache:
    return RedisCache(redis, namespace="feeds")


FeedCache = Annotated[
    RedisCache,
    Depends(get_feed_cache),
]
