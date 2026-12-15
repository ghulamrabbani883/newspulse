from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ai, articles, feed, publishers, topic_preferences, topics
from app.api.account import router as account_router
from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.digest_preferences import router as digest_preferences_router
from app.api.health import router as health_router
from app.api.notifications import router as notifications_router
from app.core.config import settings
from app.core.database import engine
from app.core.rate_limit_middleware import RateLimitMiddleware
from app.core.redis import close_redis_client, create_redis_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    redis_client = create_redis_client()
    app.state.redis = redis_client

    try:
        yield
    finally:
        await close_redis_client(redis_client)
        await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.api_version,
    description="Distributed AI-powered news platform",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(publishers.router)
app.include_router(topics.router)
app.include_router(articles.router)
app.include_router(account_router)
app.include_router(topic_preferences.router)
app.include_router(feed.router)
app.include_router(notifications_router)
app.include_router(digest_preferences_router)
app.include_router(ai.router)


@app.get("/")
async def root():
    return {
        "message": "Welcome to NewsPulse API",
        "environment": settings.environment,
    }
