import math

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEVELOPMENT_JWT_SECRET = "development-only-change-this-secret-before-deployment"


class Settings(BaseSettings):
    app_name: str = "NewsPulse API"
    environment: str = "development"
    api_version: str = "v1"

    database_url: str = (
        "postgresql+asyncpg://newspulse:newspulse_dev_password@localhost:5432/newspulse"
    )
    cors_origins: list[str] = ["http://localhost:5173"]

    redis_url: str = "redis://localhost:6379/0"
    cache_default_ttl: int = 300

    rabbitmq_url: str = (
        "amqp://newspulse:newspulse_dev_password@localhost:5672/newspulse"
    )

    jwt_secret_key: str = DEVELOPMENT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_issuer: str = "newspulse-api"
    jwt_audience: str = "newspulse-client"
    jwt_refresh_token_expire_days: int = 30

    rate_limit_general_requests: int = 120
    rate_limit_general_window_seconds: int = 60

    rate_limit_login_requests: int = 10
    rate_limit_login_window_seconds: int = 60

    rate_limit_register_requests: int = 5
    rate_limit_register_window_seconds: int = 3600

    rate_limit_refresh_requests: int = 30
    rate_limit_refresh_window_seconds: int = 60

    feed_recency_weight: float = 0.50
    feed_topic_relevance_weight: float = 0.30
    feed_topic_diversity_weight: float = 0.20
    feed_recency_half_life_seconds: int = 86400

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_sender: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout_seconds: int = 15

    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_article_events_topic: str = "newspulse.article-events"
    kafka_notification_group: str = "newspulse-notifications"
    kafka_analytics_group: str = "newspulse-analytics"
    kafka_client_id: str = "newspulse-backend"

    kafka_dead_letter_topic: str = "newspulse.article-events.dlq"
    kafka_consumer_max_retries: int = 5
    kafka_consumer_retry_base_seconds: float = 1.0
    kafka_consumer_retry_max_seconds: float = 30.0

    # GenAI
    google_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_embedding_dimensions: int = 768

    ai_max_retries: int = 2
    ai_request_timeout_seconds: int = 60

    # RAG chunking
    rag_chunk_size: int = 1200
    rag_chunk_overlap: int = 200
    rag_retrieval_top_k: int = 5
    rag_embedding_batch_size: int = 50

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_jwt_configuration(self):
        if self.environment.lower() in {"production", "prod"} and (
            self.jwt_secret_key == DEVELOPMENT_JWT_SECRET
        ):
            raise ValueError("A production JWT_SECRET_KEY must be configured.")

        if len(self.jwt_secret_key) < 32:
            raise ValueError("JWT_SECRET_KEY must contain at least 32 characters.")

        if self.jwt_access_token_expire_minutes <= 0:
            raise ValueError("JWT access-token expiry must be positive.")

        if self.jwt_algorithm != "HS256":
            raise ValueError("Only HS256 is supported.")

        if self.jwt_refresh_token_expire_days <= 0:
            raise ValueError("JWT refresh-token expiry must be positive.")

        if self.cache_default_ttl <= 0:
            raise ValueError("Cache TTL must be positive.")

        rate_limit_values = (
            self.rate_limit_general_requests,
            self.rate_limit_general_window_seconds,
            self.rate_limit_login_requests,
            self.rate_limit_login_window_seconds,
            self.rate_limit_register_requests,
            self.rate_limit_register_window_seconds,
            self.rate_limit_refresh_requests,
            self.rate_limit_refresh_window_seconds,
        )

        if any(value <= 0 for value in rate_limit_values):
            raise ValueError("Rate-limit values must be positive.")

        feed_weights = (
            self.feed_recency_weight,
            self.feed_topic_relevance_weight,
            self.feed_topic_diversity_weight,
        )

        if any(not 0 <= weight <= 1 for weight in feed_weights):
            raise ValueError("Feed ranking weights must be between 0 and 1.")

        if not math.isclose(sum(feed_weights), 1.0, abs_tol=1e-9):
            raise ValueError("Feed ranking weights must sum to 1.")

        if self.feed_recency_half_life_seconds <= 0:
            raise ValueError("Feed recency half-life must be positive.")

        if not 1 <= self.smtp_port <= 65535:
            raise ValueError("SMTP port must be between 1 and 65535.")

        if self.smtp_timeout_seconds <= 0:
            raise ValueError("SMTP timeout must be positive.")

        if self.smtp_use_tls and self.smtp_use_ssl:
            raise ValueError("SMTP STARTTLS and SSL cannot both be enabled.")

        if self.kafka_consumer_max_retries < 1:
            raise ValueError("Kafka consumer retries must be positive.")

        if self.kafka_consumer_retry_base_seconds <= 0:
            raise ValueError("Kafka retry base must be positive.")

        if self.kafka_consumer_retry_max_seconds <= 0:
            raise ValueError("Kafka retry maximum must be positive.")

        if (
            self.kafka_consumer_retry_max_seconds
            < self.kafka_consumer_retry_base_seconds
        ):
            raise ValueError("Kafka retry maximum must be >= retry base.")

        if not 1 <= self.gemini_embedding_dimensions <= 3072:
            raise ValueError("Gemini embedding dimensions must be between 1 and 3072.")

        if self.ai_max_retries < 0:
            raise ValueError("AI retries cannot be negative.")

        if self.ai_request_timeout_seconds <= 0:
            raise ValueError("AI request timeout must be positive.")

        if self.rag_chunk_size <= 0:
            raise ValueError("RAG chunk size must be positive.")

        if not 0 <= self.rag_chunk_overlap < self.rag_chunk_size:
            raise ValueError("RAG chunk overlap must be smaller than chunk size.")

        if self.rag_retrieval_top_k <= 0:
            raise ValueError("RAG retrieval top-k must be positive.")

        if not 1 <= self.rag_embedding_batch_size <= 100:
            raise ValueError("RAG embedding batch size must be between 1 and 100.")

        return self


settings = Settings()
