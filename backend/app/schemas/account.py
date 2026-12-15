import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class AccountSessionResponse(BaseModel):
    id: uuid.UUID
    created_at: datetime
    expires_at: datetime
    is_current: bool


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AccountStatsResponse(BaseModel):
    articles_read: int
    topics_followed: int
    saved_stories: int


class BookmarkStatusResponse(BaseModel):
    is_bookmarked: bool
