"""A small rate limiter for sign-in and sign-up (audit F-11).

One API process serves the demo (one worker: each would load its own models), so by default an
in-memory sliding window per client and route is enough. With several instances behind a load
balancer each would allow the limit on its own; with ``REDIS_URL`` set they share one window in
Redis instead (``SharedRateLimiter``), and fall back to their own when Redis fails.
"""

import hashlib
import logging
import secrets
import threading
import time
from collections import deque

log = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, now: float | None = None) -> float | None:
        """Count one attempt. None when allowed, else the seconds to wait."""
        if self.limit <= 0:
            return None
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return max(hits[0] + self.window - now, 1.0)
            hits.append(now)
            if len(self._hits) > 10_000:  # forget idle clients
                for k in [k for k, v in self._hits.items() if not v or v[-1] <= now - self.window]:
                    del self._hits[k]
            return None


# Atomic in Redis: drop the hits older than the window, refuse when the limit is reached (answer the
# milliseconds to wait), else record this hit. Redis's own clock, so instances need not agree on time.
SLIDING_WINDOW = """
local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)
local window = tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[2]) then
  local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  return tostring(tonumber(oldest[2]) + window - now)
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window)
return false
"""
PREFIX = "liversira:ratelimit:"


def shared_key(key: str) -> str:
    """The Redis key of ``key`` (route, client address or e-mail): a hash, so Redis holds no address."""
    return PREFIX + hashlib.sha256(key.encode()).hexdigest()[:32]


class SharedRateLimiter:
    """The same limit for every instance that uses one Redis. A Redis error during a request is logged and
    that attempt is counted by this process's own limiter instead: the limit still holds, per process."""

    def __init__(self, client, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self.local = RateLimiter(limit, window)
        self._script = client.register_script(SLIDING_WINDOW)

    def hit(self, key: str, now: float | None = None) -> float | None:
        if self.limit <= 0:
            return None
        try:
            wait = self._script(keys=[shared_key(key)], args=[int(self.window * 1000), self.limit,
                                                               secrets.token_hex(8)])
        except Exception as exc:
            log.warning("rate limit: Redis failed (%s): counting in this process", type(exc).__name__)
            return self.local.hit(key, now)
        return None if wait is None else max(float(wait) / 1000, 1.0)


def make_rate_limiter(limit: int, client=None) -> RateLimiter | SharedRateLimiter:
    """Shared in Redis when a client is given (REDIS_URL), else this process's own (the default)."""
    return SharedRateLimiter(client, limit) if client is not None and limit > 0 else RateLimiter(limit)
