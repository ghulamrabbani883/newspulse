import uuid
from datetime import datetime
from re import compile as re_compile
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

SLUG_PATTERN = re_compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def validate_slug(value: str) -> str:
    value = value.strip().lower()

    if not SLUG_PATTERN.fullmatch(value):
        raise ValueError(
            "Slug must contain lowercase letters, numbers, "
            "and single hyphens between words."
        )

    return value


def validate_optional_url(value: str | None) -> str | None:
    if value is None:
        return None

    value = value.strip()

    if not value:
        return None

    parsed = urlparse(value)

    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL must be a valid HTTP or HTTPS URL.")

    return value


class PublisherCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    slug: str = Field(min_length=2, max_length=180)
    description: str | None = None
    website_url: str | None = Field(default=None, max_length=2048)
    logo_url: str | None = Field(default=None, max_length=2048)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Publisher name cannot be empty.")

        return value

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str) -> str:
        return validate_slug(value)

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return value.strip() or None

    @field_validator("website_url", "logo_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_url(value)


class PublisherUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    slug: str | None = Field(default=None, min_length=2, max_length=180)
    description: str | None = None
    website_url: str | None = Field(default=None, max_length=2048)
    logo_url: str | None = Field(default=None, max_length=2048)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()

        if not value:
            raise ValueError("Publisher name cannot be empty.")

        return value

    @field_validator("slug")
    @classmethod
    def normalize_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return validate_slug(value)

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return value.strip() or None

    @field_validator("website_url", "logo_url")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_url(value)


class PublisherResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    website_url: str | None
    logo_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PublisherListResponse(BaseModel):
    items: list[PublisherResponse]
    total: int
    limit: int
    offset: int
