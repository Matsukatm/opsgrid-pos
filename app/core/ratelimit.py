"""Fixed-window rate limits in Redis. Fails closed: no Redis, no sensitive request."""
from functools import lru_cache

import redis

from app.core.app_config import config
from app.core.errors import ApiError


@lru_cache(maxsize=1)
def _client() -> redis.Redis:
    return redis.Redis.from_url(config().redis_url, socket_timeout=2, socket_connect_timeout=2)


def limit(bucket: str, key: str, maximum: int, window_seconds: int) -> None:
    name = f"rl:{bucket}:{key}"
    try:
        pipe = _client().pipeline()
        pipe.set(name, 0, ex=window_seconds, nx=True)
        pipe.incr(name)
        count = pipe.execute()[1]
    except redis.RedisError as exc:
        raise ApiError(503, "rate_limiter_unavailable", "Please try again later") from exc
    if count > maximum:
        raise ApiError(429, "rate_limited", "Too many requests")
