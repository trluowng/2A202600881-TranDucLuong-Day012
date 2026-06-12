"""Redis sliding-window rate limiter shared by all replicas."""
import math
import time
import uuid

from fastapi import HTTPException
from redis import WatchError

from config import settings
from redis_client import get_redis


WINDOW_SECONDS = 60


def check_rate_limit(subject: str) -> dict[str, int]:
    client = get_redis()
    key = f"an:rate:{subject}"
    now_ms = int(time.time() * 1000)
    cutoff_ms = now_ms - WINDOW_SECONDS * 1000
    client.zremrangebyscore(key, 0, cutoff_ms)

    while True:
        with client.pipeline() as pipe:
            try:
                pipe.watch(key)
                count = int(pipe.zcard(key))
                if count >= settings.rate_limit_per_minute:
                    oldest = pipe.zrange(key, 0, 0, withscores=True)
                    pipe.unwatch()
                    oldest_ms = int(oldest[0][1]) if oldest else now_ms
                    retry_after = max(
                        1,
                        math.ceil((oldest_ms + WINDOW_SECONDS * 1000 - now_ms) / 1000),
                    )
                    raise HTTPException(
                        status_code=429,
                        detail="Rate limit exceeded",
                        headers={"Retry-After": str(retry_after)},
                    )
                pipe.multi()
                pipe.zadd(key, {f"{now_ms}:{uuid.uuid4().hex}": now_ms})
                pipe.expire(key, WINDOW_SECONDS + 1)
                pipe.execute()
                return {
                    "limit": settings.rate_limit_per_minute,
                    "remaining": settings.rate_limit_per_minute - count - 1,
                }
            except WatchError:
                continue
