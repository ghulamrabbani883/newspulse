import asyncio
import hashlib
import json
import logging
import smtplib
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.ai.embeddings import EmbeddingService
from app.ai.vector_store import ArticleVectorStore
from app.core.config import settings
from app.kafka.producer import KafkaEventProducer
from app.kafka.topics import ARTICLE_EVENTS_TOPIC
from app.models.article import Article, ArticleStatus
from app.models.article_chunk import ArticleChunk
from app.services.email import send_email_message
from app.services.article_index_jobs import update_article_index_job
from app.services.notifications import notify_users_about_article
from app.worker.celery_app import celery_app
from app.worker.outbox import (
    claim_pending_events,
    mark_event_published,
    reschedule_event,
)
from app.worker.task_execution import (
    claim_task,
    complete_task,
    release_task_claim,
)

logger = logging.getLogger(__name__)


@celery_app.task(
    name="app.worker.tasks.health_check",
    ignore_result=True,
)
def health_check() -> dict[str, str]:
    """Verify that the Celery worker can execute a task."""

    executed_at = datetime.now(UTC).isoformat()

    logger.info("NewsPulse Celery health check executed at %s", executed_at)

    return {
        "status": "ok",
        "worker": "newspulse",
        "executed_at": executed_at,
    }


async def _create_article_notifications(
    article_id: str,
) -> int:
    """Create notifications with durable task execution tracking."""

    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    idempotency_key = f"article-notifications:{article_id}"

    try:
        async with session_factory() as db:
            claimed = await claim_task(
                db,
                task_name="notify_article_followers",
                idempotency_key=idempotency_key,
            )

            if not claimed:
                logger.info(
                    "Skipping already completed or active notification task. "
                    "article_id=%s",
                    article_id,
                )
                return 0

            try:
                created = await notify_users_about_article(
                    db,
                    article_id=uuid.UUID(article_id),
                )

                await complete_task(
                    db,
                    idempotency_key=idempotency_key,
                )

                return len(created)

            except Exception:
                await db.rollback()

                await release_task_claim(
                    db,
                    idempotency_key=idempotency_key,
                )
                raise

    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="app.worker.tasks.notify_article_followers",
    ignore_result=True,
    autoretry_for=(OperationalError, InterfaceError),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def notify_article_followers(self, article_id: str) -> None:
    """Create in-app notifications for users following an article's topics."""

    logger.info(
        "Starting article notification task. task_id=%s article_id=%s attempt=%s",
        self.request.id,
        article_id,
        self.request.retries + 1,
    )

    created_count = asyncio.run(_create_article_notifications(article_id))

    logger.info(
        "Article notification task completed. task_id=%s article_id=%s "
        "created_count=%s",
        self.request.id,
        article_id,
        created_count,
    )


def _article_index_fingerprint(title: str, content: str) -> str:
    """Build a stable version identifier for searchable article content."""

    normalized = json.dumps(
        {"title": title, "content": content},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


async def _index_article(article_id: str) -> int:
    """Index only the current published article version, safely under races."""

    article_uuid = uuid.UUID(article_id)
    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    try:
        async with session_factory() as db:
            article = await db.scalar(select(Article).where(Article.id == article_uuid))
            if article is None:
                logger.info(
                    "Article no longer exists; skipping indexing. article_id=%s",
                    article_id,
                )
                return 0

            fingerprint = _article_index_fingerprint(article.title, article.content)
            idempotency_key = f"article-index:{article.id}:{fingerprint}"
            claimed = await claim_task(
                db,
                task_name="index_article",
                idempotency_key=idempotency_key,
            )
            if not claimed:
                logger.info(
                    "Skipping already indexed or active article version. article_id=%s fingerprint=%s",
                    article_id,
                    fingerprint,
                )
                return 0

            try:
                vector_store = ArticleVectorStore(EmbeddingService())
                prepared = None
                if article.status == ArticleStatus.PUBLISHED.value:
                    # Network/AI work happens before taking the row lock.
                    prepared = await vector_store.prepare_article(
                        title=article.title,
                        content=article.content,
                    )

                # Serialize the final decision and vector replacement with article
                # updates, archives, deletes, and other indexing tasks.
                current = await db.scalar(
                    select(Article)
                    .where(Article.id == article_uuid)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )

                if current is None:
                    await db.execute(
                        delete(ArticleChunk).where(
                            ArticleChunk.article_id == article_uuid
                        )
                    )
                    await complete_task(db, idempotency_key=idempotency_key)
                    return 0

                if current.status != ArticleStatus.PUBLISHED.value:
                    await vector_store.delete_article(db, article_id=article_uuid)
                    await complete_task(db, idempotency_key=idempotency_key)
                    logger.info(
                        "Removed vectors for non-published article. article_id=%s",
                        article_id,
                    )
                    return 0

                current_fingerprint = _article_index_fingerprint(
                    current.title,
                    current.content,
                )
                if current_fingerprint != fingerprint:
                    # A newer article version won while embeddings were generated.
                    # Do not persist stale vectors; release this version's claim.
                    await db.rollback()
                    await release_task_claim(db, idempotency_key=idempotency_key)
                    logger.info(
                        "Discarded stale article embeddings. article_id=%s old=%s current=%s",
                        article_id,
                        fingerprint,
                        current_fingerprint,
                    )
                    return 0

                if prepared is None:
                    raise RuntimeError("Published article has no prepared embeddings.")

                chunk_count = await vector_store.persist_prepared_article(
                    db,
                    article_id=article_uuid,
                    prepared=prepared,
                )
                # complete_task commits the chunk replacement and completion marker
                # in one transaction while the article row lock is still held.
                await complete_task(db, idempotency_key=idempotency_key)

                logger.info(
                    "Article indexed successfully. article_id=%s chunks=%s fingerprint=%s",
                    article_id,
                    chunk_count,
                    fingerprint,
                )
                return chunk_count

            except Exception:
                await db.rollback()
                await release_task_claim(db, idempotency_key=idempotency_key)
                raise
    finally:
        await engine.dispose()


async def _update_article_index_job(
    task_id: str,
    status: str,
) -> None:
    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    try:
        async with session_factory() as db:
            await update_article_index_job(
                db,
                task_id=task_id,
                status=status,
            )
    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="app.worker.tasks.index_article",
    ignore_result=True,
    autoretry_for=(
        OperationalError,
        InterfaceError,
        OSError,
    ),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def index_article(self, article_id: str) -> None:
    """Generate and persist embeddings for a published article."""

    task_id = self.request.id
    if not task_id:
        raise RuntimeError("Article indexing task has no Celery task ID.")

    logger.info(
        "Starting article indexing. task_id=%s article_id=%s attempt=%s",
        task_id,
        article_id,
        self.request.retries + 1,
    )

    asyncio.run(_update_article_index_job(task_id, "running"))

    try:
        chunk_count = asyncio.run(_index_article(article_id))
    except Exception as exc:
        retryable = isinstance(exc, (OperationalError, InterfaceError, OSError))
        retry_will_be_attempted = (
            retryable and self.request.retries < self.max_retries
        )
        asyncio.run(
            _update_article_index_job(
                task_id,
                "queued" if retry_will_be_attempted else "failed",
            )
        )
        raise

    asyncio.run(_update_article_index_job(task_id, "succeeded"))

    logger.info(
        "Article indexing task completed. task_id=%s article_id=%s chunks=%s",
        task_id,
        article_id,
        chunk_count,
    )


async def _remove_article_vectors(
    article_id: str,
    event_id: str,
) -> int:
    """Remove vectors only if the article is still archived or deleted."""

    article_uuid = uuid.UUID(article_id)
    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )
    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )
    idempotency_key = f"article-vector-cleanup:{event_id}"

    try:
        async with session_factory() as db:
            claimed = await claim_task(
                db,
                task_name="remove_article_vectors",
                idempotency_key=idempotency_key,
            )
            if not claimed:
                logger.info("Skipping completed vector cleanup. event_id=%s", event_id)
                return 0

            try:
                # A delayed archive event must not delete vectors for an article
                # that has since been republished. Lock to serialize with indexing.
                current = await db.scalar(
                    select(Article)
                    .where(Article.id == article_uuid)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
                if (
                    current is not None
                    and current.status == ArticleStatus.PUBLISHED.value
                ):
                    await complete_task(db, idempotency_key=idempotency_key)
                    logger.info(
                        "Skipping stale cleanup for currently published article. article_id=%s event_id=%s",
                        article_id,
                        event_id,
                    )
                    return 0

                result = await db.execute(
                    delete(ArticleChunk).where(ArticleChunk.article_id == article_uuid)
                )
                deleted_count = result.rowcount or 0
                await complete_task(db, idempotency_key=idempotency_key)
                logger.info(
                    "Article vectors removed. article_id=%s deleted_chunks=%s event_id=%s",
                    article_id,
                    deleted_count,
                    event_id,
                )
                return deleted_count
            except Exception:
                await db.rollback()
                await release_task_claim(db, idempotency_key=idempotency_key)
                raise
    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="app.worker.tasks.remove_article_vectors",
    ignore_result=True,
    autoretry_for=(
        OperationalError,
        InterfaceError,
        OSError,
    ),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def remove_article_vectors(
    self,
    article_id: str,
    event_id: str,
) -> None:
    """Remove an archived or deleted article from the vector index."""

    logger.info(
        "Starting article vector cleanup. task_id=%s article_id=%s",
        self.request.id,
        article_id,
    )

    asyncio.run(
        _remove_article_vectors(
            article_id=article_id,
            event_id=event_id,
        )
    )


@celery_app.task(
    bind=True,
    name="app.worker.tasks.send_email",
    ignore_result=True,
    autoretry_for=(
        OSError,
        smtplib.SMTPServerDisconnected,
        smtplib.SMTPConnectError,
    ),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def send_email(
    self,
    to_email: str,
    subject: str,
    body: str,
) -> None:
    """Send an email with bounded retries for temporary SMTP failures."""

    logger.info(
        "Sending email task. task_id=%s attempt=%s",
        self.request.id,
        self.request.retries + 1,
    )

    send_email_message(
        to_email=to_email,
        subject=subject,
        body=body,
    )

    logger.info(
        "Email accepted by SMTP server. task_id=%s",
        self.request.id,
    )


async def _dispatch_outbox_events() -> int:
    """Publish transactional outbox events to Kafka."""

    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    producer = KafkaEventProducer()
    dispatched = 0

    try:
        await producer.start()

        async with session_factory() as db:
            events = await claim_pending_events(db)

        for event in events:
            try:
                if event.lease_token is None:
                    raise RuntimeError(f"Outbox event {event.id} has no lease token.")

                lease_token = event.lease_token

                event_payload = {
                    "event_id": str(event.id),
                    "event_type": event.event_type,
                    "aggregate_id": str(event.aggregate_id),
                    "occurred_at": event.created_at.isoformat(),
                    "payload": event.payload,
                }

                await producer.publish(
                    topic=ARTICLE_EVENTS_TOPIC,
                    key=str(event.aggregate_id),
                    value=event_payload,
                )

                # Mark published only if this worker still owns the lease.
                async with session_factory() as db:
                    marked = await mark_event_published(
                        db,
                        event_id=event.id,
                        lease_token=lease_token,
                    )

                if marked:
                    dispatched += 1
                else:
                    logger.warning(
                        "Outbox event lease lost after Kafka publish. event_id=%s",
                        event.id,
                    )

            except Exception as exc:
                logger.exception(
                    "Kafka outbox publishing failed. event_id=%s",
                    event.id,
                )

                async with session_factory() as db:
                    rescheduled = await reschedule_event(
                        db,
                        event_id=event.id,
                        lease_token=event.lease_token,
                        error=str(exc),
                        attempts=event.attempts,
                    )

                if not rescheduled:
                    logger.warning(
                        "Could not reschedule outbox event because "
                        "its lease is no longer owned. event_id=%s",
                        event.id,
                    )

        return dispatched

    finally:
        try:
            await producer.stop()
        finally:
            await engine.dispose()


@celery_app.task(
    name="app.worker.tasks.dispatch_outbox_events",
    ignore_result=True,
)
def dispatch_outbox_events() -> None:
    dispatched = asyncio.run(_dispatch_outbox_events())

    if dispatched:
        logger.info(
            "Outbox dispatcher published %s events.",
            dispatched,
        )
