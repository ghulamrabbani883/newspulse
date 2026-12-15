from celery import Celery
from celery.schedules import crontab
from celery.signals import worker_init
from kombu import Exchange, Queue

from app.core.config import settings

task_exchange = Exchange(
    "newspulse",
    type="direct",
    durable=True,
)

dead_letter_exchange = Exchange(
    "newspulse.dlx",
    type="direct",
    durable=True,
)

task_queue = Queue(
    "newspulse.tasks",
    exchange=task_exchange,
    routing_key="newspulse.tasks",
    durable=True,
    queue_arguments={
        "x-dead-letter-exchange": "newspulse.dlx",
        "x-dead-letter-routing-key": "newspulse.failed",
    },
)

dead_letter_queue = Queue(
    "newspulse.dlq",
    exchange=dead_letter_exchange,
    routing_key="newspulse.failed",
    durable=True,
)

celery_app = Celery(
    "newspulse",
    broker=settings.rabbitmq_url,
    include=[
        "app.worker.tasks",
        "app.worker.digest_tasks",
    ],
)

celery_app.conf.update(
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=10,
    broker_heartbeat=30,
    broker_pool_limit=10,
    task_default_queue="newspulse.tasks",
    task_default_exchange="newspulse",
    task_default_exchange_type="direct",
    task_default_routing_key="newspulse.tasks",
    task_queues=(task_queue,),
    task_create_missing_queues=False,
    task_default_delivery_mode="persistent",
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_ignore_result=True,
    result_backend=None,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    # Failed tasks are rejected instead of acknowledged.
    # RabbitMQ routes rejected messages to the configured DLQ.
    task_acks_on_failure_or_timeout=False,
    task_publish_retry=True,
    worker_prefetch_multiplier=1,
    worker_cancel_long_running_tasks_on_connection_loss=True,
    task_track_started=True,
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "dispatch-outbox-events": {
            "task": "app.worker.tasks.dispatch_outbox_events",
            "schedule": 5.0,
        },
        "send-daily-digests": {
            "task": "app.worker.digest_tasks.send_daily_digests",
            "schedule": crontab(hour=8, minute=0),
        },
    },
)


@worker_init.connect
def declare_dead_letter_topology(sender=None, **kwargs):
    """Declare the durable dead-letter exchange and queue."""

    app = sender.app if sender is not None else celery_app

    with (
        app.connection_for_write() as connection,
        connection.channel() as channel,
    ):
        dead_letter_exchange(channel).declare()
        dead_letter_queue(channel).declare()
