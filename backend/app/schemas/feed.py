from pydantic import BaseModel, Field

from app.schemas.article import ArticleResponse


class FeedResponse(BaseModel):
    items: list[ArticleResponse]
    next_cursor: str | None = None
    has_more: bool = False


class FeedQuery(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
