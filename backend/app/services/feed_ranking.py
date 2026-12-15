import math
import uuid
from datetime import datetime

from sqlalchemy import case, func, select

from app.models.article import Article, article_topics
from app.models.user_topic_preference import UserTopicPreference

RECENCY_WEIGHT = 0.60
TOPIC_RELEVANCE_WEIGHT = 0.40
RECENCY_HALF_LIFE_SECONDS = 24 * 60 * 60


def build_feed_score_expression(
    user_id: uuid.UUID,
    *,
    as_of: datetime,
):
    """Build the SQL expression for deterministic feed ranking."""

    age_seconds = func.greatest(
        0.0,
        func.extract("epoch", as_of - Article.published_at),
    )

    recency_score = func.exp(-math.log(2) * age_seconds / RECENCY_HALF_LIFE_SECONDS)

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

    topic_relevance_score = matched_topic_count / func.nullif(followed_topic_count, 0)

    return case(
        (
            has_preferences,
            RECENCY_WEIGHT * recency_score
            + TOPIC_RELEVANCE_WEIGHT * topic_relevance_score,
        ),
        else_=recency_score,
    )
