import hashlib
import math

from redis.asyncio import Redis

RATE_LIMIT_SCRIPT = """
local current = redis.call("INCR", KEYS[1])

if current == 1 then
    redis.call("PEXPIRE", KEYS[1], ARGV[1])
end

local ttl = redis.call("PTTL", KEYS[1])

return {current, ttl}
"""


async def check_rate_limit(
    redis: Redis,
    *,
    client_ip: str,
    policy_name: str,
    limit: int,
    window_seconds: int,
) -> tuple[bool, int, int]:
    """
    Atomically increment a shared Redis counter.

    Returns:
        allowed: Whether the request is permitted.
        remaining: Remaining requests in this window.
        reset_after: Seconds until the window expires.
    """
    ip_hash = hashlib.sha256(client_ip.encode()).hexdigest()

    key = f"newspulse:ratelimit:v1:{policy_name}:{ip_hash}"

    result = await redis.eval(
        RATE_LIMIT_SCRIPT,
        1,
        key,
        window_seconds * 1000,
    )

    current_count = int(result[0])
    ttl_ms = max(int(result[1]), 0)

    reset_after = max(1, math.ceil(ttl_ms / 1000))
    remaining = max(0, limit - current_count)
    allowed = current_count <= limit

    return allowed, remaining, reset_after
