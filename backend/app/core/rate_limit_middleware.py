import logging

from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.rate_limit import check_rate_limit

logger = logging.getLogger(__name__)


def get_rate_limit_policy(
    path: str,
    method: str,
) -> tuple[str, int, int]:
    if path == "/auth/login" and method == "POST":
        return (
            "auth-login",
            settings.rate_limit_login_requests,
            settings.rate_limit_login_window_seconds,
        )

    if path == "/auth/register" and method == "POST":
        return (
            "auth-register",
            settings.rate_limit_register_requests,
            settings.rate_limit_register_window_seconds,
        )

    if path == "/auth/refresh" and method == "POST":
        return (
            "auth-refresh",
            settings.rate_limit_refresh_requests,
            settings.rate_limit_refresh_window_seconds,
        )

    return (
        "general",
        settings.rate_limit_general_requests,
        settings.rate_limit_general_window_seconds,
    )


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next,
    ) -> Response:
        path = request.url.path

        # Keep health checks available for infrastructure monitoring.
        if path in {"/health/live", "/health/ready"} or request.method == "OPTIONS":
            return await call_next(request)

        policy_name, limit, window_seconds = get_rate_limit_policy(
            path,
            request.method,
        )

        # Nginx sets X-Real-IP from the incoming client address.
        # Trust this header only because API containers are not
        # directly published to the host in our Compose setup.
        client_ip = request.headers.get("x-real-ip") or (
            request.client.host if request.client else "unknown"
        )

        redis: Redis | None = getattr(
            request.app.state,
            "redis",
            None,
        )

        if redis is None:
            logger.error("Redis client is not initialized; rate limiting unavailable.")
            return JSONResponse(
                status_code=503,
                content={"detail": "Rate limiting service is temporarily unavailable."},
            )

        try:
            allowed, remaining, reset_after = await check_rate_limit(
                redis,
                client_ip=client_ip,
                policy_name=policy_name,
                limit=limit,
                window_seconds=window_seconds,
            )
        except RedisError:
            # Availability-first behavior: don't take down the API
            # solely because Redis rate limiting is unavailable.
            logger.warning("Redis rate limiting unavailable; allowing request.")
            return await call_next(request)

        headers = {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(reset_after),
        }

        if not allowed:
            headers["Retry-After"] = str(reset_after)

            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again later."},
                headers=headers,
            )

        response = await call_next(request)

        for header_name, header_value in headers.items():
            response.headers[header_name] = header_value

        return response
