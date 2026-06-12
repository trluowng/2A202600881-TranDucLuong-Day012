"""Shared Redis connection."""
from redis import Redis

from config import settings


redis_client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=settings.redis_timeout_seconds,
    socket_timeout=settings.redis_timeout_seconds,
    health_check_interval=30,
)


def get_redis() -> Redis:
    return redis_client
