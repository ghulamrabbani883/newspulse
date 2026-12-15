import asyncio
import logging
import smtplib
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.models.user import User
from app.repositories.articles import get_personalized_feed
from app.services.email import send_email_message
from app.worker.celery_app import celery_app
from app.worker.task_execution import (
    claim_task,
    complete_task,
    release_task_claim,
)

logger = logging.getLogger(__name__)

DIGEST_ARTICLE_LIMIT = 20


def build_digest_email(
    *,
    display_name: str | None,
    articles: list,
    period_start: datetime,
    period_end: datetime,
) -> tuple[str, str]:
    greeting = display_name or "there"

    subject = f"Your NewsPulse daily digest — {period_end:%d %b %Y}"

    lines = [
        f"Hi {greeting},",
        "",
        "Here are the latest articles selected for your interests.",
        f"Period: {period_start:%d %b %Y %H:%M UTC} – {period_end:%d %b %Y %H:%M UTC}",
        "",
    ]

    for index, article in enumerate(articles, start=1):
        lines.extend(
            [
                f"{index}. {article.title}",
                article.summary or "No summary available.",
            ]
        )

        if article.source_url:
            lines.append(f"Read more: {article.source_url}")

        lines.append("")

    lines.extend(
        [
            (
                "You can change your email digest preference "
                "from your NewsPulse account settings."
            ),
            "",
            "— NewsPulse",
        ]
    )

    return subject, "\n".join(lines)


async def _send_daily_digests() -> int:
    engine = create_async_engine(
        settings.database_url,
        poolclass=NullPool,
        pool_pre_ping=True,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    period_end = datetime.now(UTC)
    period_start = period_end - timedelta(days=1)
    sent_count = 0

    try:
        async with session_factory() as db:
            users_result = await db.execute(
                select(User.id).where(
                    User.is_active.is_(True),
                    User.is_verified.is_(True),
                    User.email_digest_enabled.is_(True),
                )
            )
            user_ids = list(users_result.scalars().all())

        for user_id in user_ids:
            idempotency_key = f"daily-digest:{user_id}:{period_end:%Y-%m-%d}"

            try:
                async with session_factory() as db:
                    claimed = await claim_task(
                        db,
                        task_name="send_daily_digest",
                        idempotency_key=idempotency_key,
                    )

                if not claimed:
                    continue

                async with session_factory() as db:
                    user = await db.get(User, user_id)

                    if (
                        user is None
                        or not user.is_active
                        or not user.is_verified
                        or not user.email_digest_enabled
                    ):
                        await complete_task(
                            db,
                            idempotency_key=idempotency_key,
                        )
                        continue

                    articles, _ = await get_personalized_feed(
                        db,
                        user_id,
                        as_of=period_end,
                        limit=DIGEST_ARTICLE_LIMIT,
                    )

                    recent_articles = [
                        article
                        for article in articles
                        if article.published_at is not None
                        and period_start <= article.published_at <= period_end
                    ]

                    if not recent_articles:
                        await complete_task(
                            db,
                            idempotency_key=idempotency_key,
                        )
                        continue

                    recipient = user.email
                    display_name = user.display_name

                subject, body = build_digest_email(
                    display_name=display_name,
                    articles=recent_articles,
                    period_start=period_start,
                    period_end=period_end,
                )

                await asyncio.to_thread(
                    send_email_message,
                    to_email=recipient,
                    subject=subject,
                    body=body,
                )

                async with session_factory() as db:
                    await complete_task(
                        db,
                        idempotency_key=idempotency_key,
                    )

                sent_count += 1

            except Exception:
                logger.exception(
                    "Daily digest failed. user_id=%s",
                    user_id,
                )

                async with session_factory() as db:
                    await release_task_claim(
                        db,
                        idempotency_key=idempotency_key,
                    )

                raise

        return sent_count

    finally:
        await engine.dispose()


@celery_app.task(
    bind=True,
    name="app.worker.digest_tasks.send_daily_digests",
    ignore_result=True,
    autoretry_for=(
        OSError,
        smtplib.SMTPException,
        SQLAlchemyError,
    ),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def send_daily_digests(self) -> None:
    sent_count = asyncio.run(_send_daily_digests())

    logger.info(
        "Daily digest execution completed. task_id=%s sent_count=%s",
        self.request.id,
        sent_count,
    )
