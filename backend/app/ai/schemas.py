from pydantic import BaseModel, Field


class ExtractedEntity(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    entity_type: str = Field(description="PERSON, ORGANIZATION, LOCATION, or OTHER")


class ArticleIntelligence(BaseModel):
    summary: str = Field(min_length=30, max_length=1500)
    key_points: list[str] = Field(min_length=2, max_length=7)
    topics: list[str] = Field(min_length=1, max_length=8)
    entities: list[ExtractedEntity] = Field(max_length=20)
    language: str = Field(min_length=2, max_length=50)
    sentiment: str = Field(description="Positive, negative, or neutral")
    confidence: float = Field(ge=0.0, le=1.0)
