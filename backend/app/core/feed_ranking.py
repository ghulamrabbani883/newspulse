import math
import uuid
from datetime import datetime

from sqlalchemy import Float, case, cast, func, select

from app.core.config import settings
from app.models.article import Article, ArticleStatus, article_topics
from app.models.publisher import Publisher
from app.models.user_topic_preference import UserTopicPreference


def build_feed_score_components(
    user_id: uuid.UUID,
    *,
    as_of: datetime,
):
    """Build SQL expressions for recency, topic relevance, and topic diversity."""

    age_seconds = func.greatest(
        0.0,
        func.extract("epoch", as_of - Article.published_at),
    )

    recency_score = func.exp(
        -math.log(2) * age_seconds / settings.feed_recency_half_life_seconds
    )

    has_preferences = (
        select(UserTopicPreference.user_id)
        .where(UserTopicPreference.user_id == user_id)
        .exists()
    )

    followed_topic_count = (
        select(func.count(UserTopicPreference.topic_id))
        .where(UserTopicPreference.user_id == user_id)
        .scalar_subquery()
    )

    matched_topic_count = (
        select(func.count(article_topics.c.topic_id))
        .select_from(
            article_topics.join(
                UserTopicPreference,
                article_topics.c.topic_id == UserTopicPreference.topic_id,
            )
        )
        .where(
            article_topics.c.article_id == Article.id,
            UserTopicPreference.user_id == user_id,
        )
        .correlate(Article)
        .scalar_subquery()
    )

    raw_topic_relevance = cast(matched_topic_count, Float) / func.nullif(
        followed_topic_count,
        0,
    )

    topic_relevance_score = case(
        (has_preferences, func.coalesce(raw_topic_relevance, 0.0)),
        else_=0.0,
    )

    matched_topics = article_topics.alias("matched_topics")

    topic_popularity = (
        select(func.count(article_topics.c.article_id))
        .select_from(
            article_topics.join(
                Article,
                article_topics.c.article_id == Article.id,
            )
        )
        .where(
            article_topics.c.topic_id == matched_topics.c.topic_id,
            Article.status == ArticleStatus.PUBLISHED.value,
            Article.published_at.is_not(None),
            Article.published_at <= as_of,
            Article.publisher.has(Publisher.is_active.is_(True)),
        )
        .correlate(matched_topics)
        .scalar_subquery()
    )

    topic_novelty = 1.0 / (1.0 + func.ln(1.0 + cast(topic_popularity, Float)))

    raw_topic_diversity = (
        select(func.avg(topic_novelty))
        .select_from(
            matched_topics.join(
                UserTopicPreference,
                matched_topics.c.topic_id == UserTopicPreference.topic_id,
            )
        )
        .where(
            matched_topics.c.article_id == Article.id,
            UserTopicPreference.user_id == user_id,
        )
        .correlate(Article)
        .scalar_subquery()
    )

    topic_diversity_score = case(
        (
            has_preferences,
            func.coalesce(raw_topic_diversity, 0.0),
        ),
        else_=0.0,
    )

    return (
        recency_score,
        topic_relevance_score,
        topic_diversity_score,
        has_preferences,
    )


def build_feed_score_expression(
    user_id: uuid.UUID,
    *,
    as_of: datetime,
):
    """Build the configurable SQL expression for deterministic feed ranking."""

    (
        recency_score,
        topic_relevance_score,
        topic_diversity_score,
        has_preferences,
    ) = build_feed_score_components(user_id, as_of=as_of)

    personalized_score = (
        settings.feed_recency_weight * recency_score
        + settings.feed_topic_relevance_weight * topic_relevance_score
        + settings.feed_topic_diversity_weight * topic_diversity_score
    )

    return case(
        (has_preferences, personalized_score),
        else_=recency_score,
    )
