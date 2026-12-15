import uuid
from datetime import datetime
from re import compile as re_compile

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.article import ArticleStatus
from app.schemas.publisher import (
    PublisherResponse,
    validate_optional_url,
    validate_slug,
)
from app.schemas.topic import TopicResponse

LANGUAGE_PATTERN = re_compile(r"^[a-z]{2,3}(?:-[A-Z]{2})?$")


class ArticleCreate(BaseModel):
    publisher_id: uuid.UUID
    title: str = Field(min_length=5, max_length=300)
    slug: str = Field(min_length=3, max_length=350)
    summary: str | None = Field(default=None, max_length=2000)
    content: str = Field(min_length=1)
    source_url: str | None = Field(default=None, max_length=2048)
    image_url: str | None = Field(default=None, max_length=2048)
    language: str = Field(default="en", min_length=2, max_length=12)
    topic_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Article title cannot be empty.")

        return value

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return validate_slug(value)

    @field_validator("summary")
    @classmethod
    def normalize_summary(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return value.strip() or None

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Article content cannot be empty.")

        return value

    @field_validator("source_url", "image_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_url(value)

    @field_validator("language")
    @classmethod
    def normalize_language(cls, value: str) -> str:
        value = value.strip()

        if not LANGUAGE_PATTERN.fullmatch(value):
            raise ValueError("Language must use a valid format such as en or en-US.")

        return value

    @field_validator("topic_ids")
    @classmethod
    def validate_topic_ids(
        cls,
        value: list[uuid.UUID],
    ) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Duplicate topic IDs are not allowed.")

        return value


class ArticleUpdate(BaseModel):
    publisher_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=5, max_length=300)
    slug: str | None = Field(default=None, min_length=3, max_length=350)
    summary: str | None = Field(default=None, max_length=2000)
    content: str | None = Field(default=None, min_length=1)
    source_url: str | None = Field(default=None, max_length=2048)
    image_url: str | None = Field(default=None, max_length=2048)
    language: str | None = Field(default=None, min_length=2, max_length=12)
    topic_ids: list[uuid.UUID] | None = Field(default=None, max_length=20)

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError("Article title cannot be empty.")

        return value

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return validate_slug(value)

    @field_validator("summary")
    @classmethod
    def normalize_summary(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return value.strip() or None

    @field_validator("content")
    @classmethod
    def normalize_content(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError("Article content cannot be empty.")

        return value

    @field_validator("source_url", "image_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_url(value)

    @field_validator("language")
    @classmethod
    def normalize_language(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not LANGUAGE_PATTERN.fullmatch(value):
            raise ValueError("Language must use a valid format such as en or en-US.")

        return value

    @field_validator("topic_ids")
    @classmethod
    def validate_topic_ids(
        cls,
        value: list[uuid.UUID] | None,
    ) -> list[uuid.UUID] | None:
        if value is not None and len(value) != len(set(value)):
            raise ValueError("Duplicate topic IDs are not allowed.")

        return value


class ArticleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    publisher_id: uuid.UUID
    author_id: uuid.UUID | None
    title: str
    slug: str
    summary: str | None
    content: str
    source_url: str | None
    image_url: str | None
    language: str
    status: ArticleStatus
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime
    publisher: PublisherResponse
    topics: list[TopicResponse]


class ArticleListResponse(BaseModel):
    items: list[ArticleResponse]
    total: int
    limit: int
    offset: int
