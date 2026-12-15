import pytest_asyncio

from app.core.database import engine
from app.core.redis import close_redis_client, create_redis_client
from app.main import app

RATE_LIMIT_KEY_PATTERN = "newspulse:ratelimit:v1:*"


async def clear_test_rate_limits(redis_client) -> None:
    """Delete only NewsPulse rate-limit keys, never the entire Redis database."""
    keys = [
        key
        async for key in redis_client.scan_iter(
            match=RATE_LIMIT_KEY_PATTERN,
            count=100,
        )
    ]

    if keys:
        await redis_client.delete(*keys)


@pytest_asyncio.fixture(autouse=True)
async def setup_test_services():
    redis_client = create_redis_client()
    app.state.redis = redis_client

    try:
        await redis_client.ping()

        # Start every test with clean rate-limit counters.
        await clear_test_rate_limits(redis_client)

        yield

    finally:
        try:
            # Clean up only NewsPulse rate-limit keys.
            await clear_test_rate_limits(redis_client)
        finally:
            try:
                await close_redis_client(redis_client)
            finally:
                if getattr(app.state, "redis", None) is redis_client:
                    del app.state.redis

                # Prevent asyncpg connections from being reused
                # across different pytest event loops.
                await engine.dispose()
