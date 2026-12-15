import hashlib
import json
import re
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

_NAMESPACE_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")

_CONDITIONAL_SET_SCRIPT = """
local current_generation = redis.call("GET", KEYS[1])
if not current_generation then
    current_generation = "0"
end

if current_generation ~= ARGV[1] then
    return 0
end

redis.call("SET", KEYS[2], ARGV[2], "EX", ARGV[3])
return 1
"""

_RELEASE_LOCK_SCRIPT = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end

return 0
"""


class RedisCache:
    """Generation-based shared Redis cache with JSON serialization."""

    def __init__(
        self,
        redis: Redis,
        *,
        namespace: str,
        default_ttl: int | None = None,
    ) -> None:
        if not _NAMESPACE_PATTERN.fullmatch(namespace):
            raise ValueError(
                "Cache namespace may contain only letters, numbers, "
                "underscores, and hyphens."
            )

        resolved_ttl = (
            settings.cache_default_ttl if default_ttl is None else default_ttl
        )

        if (
            isinstance(resolved_ttl, bool)
            or not isinstance(resolved_ttl, int)
            or resolved_ttl <= 0
        ):
            raise ValueError("Cache TTL must be a positive integer.")

        self.redis = redis
        self.namespace = namespace
        self.default_ttl = resolved_ttl
        self.prefix = f"newspulse:cache:v2:{namespace}"
        self.generation_key = f"{self.prefix}:generation"

    def _build_key(self, key: str, generation: int) -> str:
        if not key or not key.strip():
            raise ValueError("Cache key cannot be empty.")

        return f"{self.prefix}:g:{generation}:{key}"

    async def get_generation(self) -> int:
        """Return the current namespace generation."""
        generation = await self.redis.get(self.generation_key)
        return int(generation) if generation is not None else 0

    async def get_at_generation(
        self,
        key: str,
        generation: int,
    ) -> Any | None:
        cached_value = await self.redis.get(self._build_key(key, generation))

        if cached_value is None:
            return None

        return json.loads(cached_value)

    async def get(self, key: str) -> Any | None:
        generation = await self.get_generation()
        return await self.get_at_generation(key, generation)

    async def set_if_generation(
        self,
        key: str,
        value: Any,
        generation: int,
        *,
        ttl: int | None = None,
    ) -> bool:
        """Write only when the captured generation is still current."""
        resolved_ttl = self.default_ttl if ttl is None else ttl

        if (
            isinstance(resolved_ttl, bool)
            or not isinstance(resolved_ttl, int)
            or resolved_ttl <= 0
        ):
            raise ValueError("Cache TTL must be a positive integer.")

        if isinstance(generation, bool) or not isinstance(generation, int):
            raise TypeError("Cache generation must be an integer.")

        if generation < 0:
            raise ValueError("Cache generation cannot be negative.")

        serialized_value = json.dumps(
            value,
            ensure_ascii=False,
            separators=(",", ":"),
        )

        result = await self.redis.eval(
            _CONDITIONAL_SET_SCRIPT,
            2,
            self.generation_key,
            self._build_key(key, generation),
            str(generation),
            serialized_value,
            str(resolved_ttl),
        )

        return result == 1

    async def set(
        self,
        key: str,
        value: Any,
        *,
        ttl: int | None = None,
    ) -> None:
        """Store a value only if the namespace generation remains unchanged."""
        generation = await self.get_generation()
        await self.set_if_generation(
            key,
            value,
            generation,
            ttl=ttl,
        )

    async def delete(self, key: str) -> bool:
        generation = await self.get_generation()
        deleted_count = await self.redis.delete(self._build_key(key, generation))
        return deleted_count > 0

    async def invalidate_namespace(self) -> int:
        """Atomically advance the namespace generation."""
        return await self.redis.incr(self.generation_key)

    def _build_lock_key(self, key: str) -> str:
        if not key or not key.strip():
            raise ValueError("Cache key cannot be empty.")

        key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()

        return f"{self.prefix}:lock:{key_hash}"

    async def acquire_lock(
        self,
        key: str,
        token: str,
        *,
        ttl_ms: int = 30_000,
    ) -> bool:
        if not token:
            raise ValueError("Lock token cannot be empty.")

        if isinstance(ttl_ms, bool) or not isinstance(ttl_ms, int) or ttl_ms <= 0:
            raise ValueError("Lock TTL must be a positive integer.")

        return bool(
            await self.redis.set(
                self._build_lock_key(key),
                token,
                nx=True,
                px=ttl_ms,
            )
        )

    async def release_lock(self, key: str, token: str) -> bool:
        if not token:
            raise ValueError("Lock token cannot be empty.")

        result = await self.redis.eval(
            _RELEASE_LOCK_SCRIPT,
            1,
            self._build_lock_key(key),
            token,
        )

        return result == 1
