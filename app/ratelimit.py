"""Inbound rate limiting, sliding window over a Redis sorted set.

Two separate budgets: writes (which can cost an upstream fetch and an account's
goodwill) are limited far more tightly than cached reads.
"""

import logging
import secrets
import time

from fastapi import HTTPException

from app import metrics
from app.db import redis

log = logging.getLogger(__name__)


async def check(identity: str, bucket: str, limit: int, window_sec: int) -> tuple[int, int]:
    """Returns (remaining, retry_after). Raises HTTPException(429) when over.

    ponytail: counts then adds, so a burst of concurrent requests can slip one or
    two over the limit. Move to a Lua script if exactness ever matters.
    """
    key = f"rl:{bucket}:{identity}"
    now = time.time()
    try:
        async with redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(key, 0, now - window_sec)
            pipe.zcard(key)
            pipe.expire(key, window_sec + 1)
            _, used, _ = await pipe.execute()
    except Exception as e:
        log.warning("rate limiter unavailable, allowing request: %s", e)
        return limit, 0

    if used >= limit:
        oldest = await redis.zrange(key, 0, 0, withscores=True)
        retry_after = max(1, int(window_sec - (now - oldest[0][1]))) if oldest else window_sec
        await metrics.incr("rate_limited")
        raise HTTPException(
            429,
            {
                "code": "rate_limited",
                "message": f"{limit} requests per {window_sec}s exceeded",
                "retryable": True,
                "retry_after": retry_after,
            },
        )

    await redis.zadd(key, {f"{now}:{secrets.token_hex(4)}": now})
    return limit - used - 1, 0
