from taskiq_redis import ListQueueBroker

from app.core.config import settings
from app.utils.retry import retry_middleware

broker = ListQueueBroker(settings.REDIS_URL).with_middlewares(retry_middleware)
