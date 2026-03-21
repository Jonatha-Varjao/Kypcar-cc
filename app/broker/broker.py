from taskiq_aio_pika import AioPikaBroker
from taskiq import SimpleRetryMiddleware

from app.core.config import settings

broker = AioPikaBroker(
    url=settings.rabbitmq_url,
    declare_exchange_kwargs={"durable": True},
    declare_queue_kwargs={
        "durable": True,
        "arguments": {
            "x-dead-letter-exchange": "taskiq.dead_letter",
            "x-message-ttl": 60_000 * 60 * settings.dlqueue_ttl_hours,
        },
    },
).with_middlewares(
    SimpleRetryMiddleware(default_retry_count=settings.max_retries),
)
