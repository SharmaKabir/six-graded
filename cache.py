import logging
import time
from typing import Any

CACHE_TTL_SECONDS = 60
logger = logging.getLogger("support_tickets")

# key -> (expiry timestamp, cached value)
_cache: dict[str, tuple[float, Any]] = {}


def tickets_key(user_id: int) -> str:
    return f"tickets:user:{user_id}"


def get_cached(key: str) -> Any | None:
    entry = _cache.get(key)
    if entry is None:
        logger.info("Ticket cache miss: key=%s", key)
        return None
    expires_at, value = entry
    if time.time() >= expires_at:
        del _cache[key]
        logger.info("Ticket cache expired: key=%s", key)
        return None
    logger.info("Ticket cache hit: key=%s", key)
    return value


def set_cached(key: str, value: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
    _cache[key] = (time.time() + ttl, value)
    logger.info("Ticket cache populated: key=%s ttl_seconds=%s", key, ttl)


def invalidate_user_tickets(user_id: int) -> None:
    key = tickets_key(user_id)
    removed = _cache.pop(key, None)
    logger.info("Ticket cache invalidated: key=%s existed=%s", key, removed is not None)


def clear_cache() -> None:
    entries = len(_cache)
    _cache.clear()
    logger.info("Ticket cache cleared: entries=%s", entries)
