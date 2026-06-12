"""Monthly per-client cost guard stored in Redis."""
from datetime import datetime, timezone

from fastapi import HTTPException
from redis import WatchError

from config import settings
from redis_client import get_redis


def _key(subject: str, now: datetime) -> str:
    return f"an:budget:{subject}:{now:%Y-%m}"


def _ttl(now: datetime) -> int:
    if now.month == 12:
        next_month = datetime(now.year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        next_month = datetime(now.year, now.month + 1, 1, tzinfo=timezone.utc)
    return int((next_month - now).total_seconds()) + 86400


def estimate_cost(input_tokens: int, output_tokens: int) -> float:
    return (
        input_tokens / 1000 * settings.estimated_input_cost_per_1k
        + output_tokens / 1000 * settings.estimated_output_cost_per_1k
    )


def check_budget(subject: str) -> None:
    if get_usage(subject)["cost_usd"] >= settings.monthly_budget_usd:
        raise HTTPException(status_code=402, detail="Monthly AI budget exceeded")


def record_usage(subject: str, input_tokens: int, output_tokens: int) -> dict:
    client = get_redis()
    now = datetime.now(timezone.utc)
    key = _key(subject, now)
    cost = estimate_cost(input_tokens, output_tokens)

    while True:
        with client.pipeline() as pipe:
            try:
                pipe.watch(key)
                current = float(pipe.hget(key, "cost_usd") or 0.0)
                if current + cost > settings.monthly_budget_usd:
                    pipe.unwatch()
                    raise HTTPException(status_code=402, detail="Monthly AI budget exceeded")
                pipe.multi()
                pipe.hincrbyfloat(key, "cost_usd", cost)
                pipe.hincrby(key, "requests", 1)
                pipe.hincrby(key, "input_tokens", input_tokens)
                pipe.hincrby(key, "output_tokens", output_tokens)
                pipe.expire(key, _ttl(now))
                result = pipe.execute()
                updated = float(result[0])
                return {
                    "request_cost_usd": round(cost, 6),
                    "cost_usd": round(updated, 6),
                    "budget_usd": settings.monthly_budget_usd,
                }
            except WatchError:
                continue


def get_usage(subject: str) -> dict:
    now = datetime.now(timezone.utc)
    raw = get_redis().hgetall(_key(subject, now))
    return {
        "month": now.strftime("%Y-%m"),
        "requests": int(raw.get("requests", 0)),
        "input_tokens": int(raw.get("input_tokens", 0)),
        "output_tokens": int(raw.get("output_tokens", 0)),
        "cost_usd": round(float(raw.get("cost_usd", 0.0)), 6),
        "budget_usd": settings.monthly_budget_usd,
    }
