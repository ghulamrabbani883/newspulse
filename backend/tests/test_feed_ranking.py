import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_feed_ranking_default_weights_sum_to_one():
    config = Settings()

    assert config.feed_recency_weight == 0.50
    assert config.feed_topic_relevance_weight == 0.30
    assert config.feed_topic_diversity_weight == 0.20

    assert (
        config.feed_recency_weight
        + config.feed_topic_relevance_weight
        + config.feed_topic_diversity_weight
        == 1.0
    )


def test_feed_ranking_accepts_custom_weights():
    config = Settings(
        feed_recency_weight=0.40,
        feed_topic_relevance_weight=0.40,
        feed_topic_diversity_weight=0.20,
    )

    assert config.feed_recency_weight == 0.40
    assert config.feed_topic_relevance_weight == 0.40
    assert config.feed_topic_diversity_weight == 0.20


@pytest.mark.parametrize(
    ("recency", "relevance", "diversity"),
    [
        (0.80, 0.30, 0.20),
        (-0.10, 0.80, 0.30),
        (0.50, 0.30, -0.20),
        (0.0, 0.0, 0.0),
    ],
)
def test_feed_ranking_rejects_invalid_weights(
    recency,
    relevance,
    diversity,
):
    with pytest.raises(ValidationError):
        Settings(
            feed_recency_weight=recency,
            feed_topic_relevance_weight=relevance,
            feed_topic_diversity_weight=diversity,
        )


@pytest.mark.parametrize("half_life", [0, -1])
def test_feed_ranking_rejects_invalid_half_life(half_life):
    with pytest.raises(ValidationError):
        Settings(feed_recency_half_life_seconds=half_life)


def test_feed_ranking_accepts_different_half_life():
    config = Settings(feed_recency_half_life_seconds=43200)

    assert config.feed_recency_half_life_seconds == 43200
