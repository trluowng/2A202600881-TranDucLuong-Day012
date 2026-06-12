"""Redis conversation history and profile storage."""
import json

from config import settings
from redis_client import get_redis


def _history_key(subject: str) -> str:
    return f"an:history:{subject}"


def _profile_key(subject: str) -> str:
    return f"an:profile:{subject}"


def load_history(subject: str) -> list[dict[str, str]]:
    raw = get_redis().lrange(_history_key(subject), 0, -1)
    return [json.loads(item) for item in raw]


def append_turn(subject: str, user_text: str, assistant_text: str, profile: dict) -> None:
    client = get_redis()
    history_key = _history_key(subject)
    profile_key = _profile_key(subject)
    entries = [
        json.dumps({"role": "user", "content": user_text}, ensure_ascii=False),
        json.dumps({"role": "assistant", "content": assistant_text}, ensure_ascii=False),
    ]
    with client.pipeline(transaction=True) as pipe:
        pipe.rpush(history_key, *entries)
        pipe.ltrim(history_key, -(settings.history_window * 2), -1)
        pipe.expire(history_key, settings.session_ttl_seconds)
        pipe.setex(profile_key, settings.session_ttl_seconds, json.dumps(profile, ensure_ascii=False))
        pipe.execute()


def load_profile(subject: str) -> dict:
    raw = get_redis().get(_profile_key(subject))
    return json.loads(raw) if raw else {}


def delete_session(subject: str) -> bool:
    return bool(get_redis().delete(_history_key(subject), _profile_key(subject)))
