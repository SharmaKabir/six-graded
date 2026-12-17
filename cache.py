import threading
import time
from typing import Any

CACHE_TTL_SECONDS = 60

_cache: dict[str, tuple[float, Any]] = {}
_lock = threading.Lock()


def tickets_key(user_id: int) -> str:
    return f"tickets:user:{user_id}"


def get_cached(key: str) -> Any | None:
    with _lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.time() >= expires_at:
            del _cache[key]
            return None
        return value


def set_cached(key: str, value: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
    with _lock:
        _cache[key] = (time.time() + ttl, value)


def invalidate_user_tickets(user_id: int) -> None:
    with _lock:
        _cache.pop(tickets_key(user_id), None)


def clear_cache() -> None:
    with _lock:
        _cache.clear()
