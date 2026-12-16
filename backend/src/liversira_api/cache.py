"""An optional cache for data that is the same for everyone and costs time to compute (Phase 6, item 16).

Off by default: with neither variable set nothing is cached and every request computes its answer, as
before. ``LIVERSIRA_CACHE=memory`` keeps values in this process (bounded, with a time to live);
``REDIS_URL`` shares them between instances in Redis (``pip install .[redis]``). A Redis that cannot be
reached at start is logged and the cache stays off; a Redis error during a request is logged and the
request computes its answer itself. The cache never fails a request.

What may be cached: aggregates and files that hold no patient, case or user data, such as the admin's
model-monitoring aggregates and the Validation baseline file. Never case content, images, reports,
inference results, consents or anything about one patient or one user.

Stampede protection: when a value is missing, one caller computes it while the others wait for it
(single-flight: a lock per key in this process; in Redis a short ``SET NX PX`` lock key between
instances), and each value lives a little more or less than its time to live (jitter), so values made
together do not all expire together.

Invalidation: ``bump(namespace)`` starts a new generation of a namespace (an ``INCR`` in Redis), so
every value cached under the old generation is never read again and simply expires.
"""

import json
import logging
import random
import secrets
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

PREFIX = "liversira:cache:"
JITTER = 0.1  # each value lives 90 % to 110 % of its time to live
LOCK_MS = 10_000  # a Redis computation lock gives up after this long (a crashed instance)
WAIT_STEP = 0.05
# Delete a lock only if it still holds this computation's token.
RELEASE = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""


class Cache:
    """No cache: every ``get_or_compute`` computes. The default."""

    enabled = False
    backend = "off"

    def __init__(self) -> None:
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    # The backend's own storage: JSON text by key. Subclasses override these four.
    def _get(self, key: str) -> str | None:
        return None

    def _set(self, key: str, value: str, ttl: float) -> None:
        pass

    def _incr(self, key: str) -> int:
        return 0

    def _lock(self, key: str, token: str) -> bool:
        """Take the instance-wide computation lock of ``key`` as ``token`` (True), or see that another
        instance has it."""
        return True

    def _unlock(self, key: str, token: str) -> None:
        """Give the lock back, only if it is still ``token``'s."""

    # ── what callers use ──
    def generation(self, namespace: str) -> int:
        raw = self._safe(self._get, f"gen:{namespace}")
        return int(raw) if raw else 0

    def bump(self, namespace: str) -> None:
        """Values cached under ``namespace`` are no longer read: something they were made from changed."""
        self._safe(self._incr, f"gen:{namespace}")

    def get_or_compute(self, namespace: str, key: str, ttl: float, compute: Callable[[], Any]) -> Any:
        """The value of ``key`` (JSON-serialisable): from the cache, or computed once and stored. Each call
        returns a fresh copy."""
        if not self.enabled:
            return compute()
        full = f"{namespace}:{self.generation(namespace)}:{key}"
        hit = self._safe(self._get, full)
        if hit is not None:
            return json.loads(hit)
        with self._key_lock(full):  # one computation per key in this process
            hit = self._safe(self._get, full)
            if hit is not None:
                return json.loads(hit)
            token = secrets.token_hex(16)  # this computation's own: only it can release its lock
            owner = self._safe(self._lock, full, token)
            if owner is False:  # another instance is computing it: wait a little for its answer
                hit = self._wait(full)
                if hit is not None:
                    return json.loads(hit)
            try:
                value = compute()
                text = json.dumps(value, separators=(",", ":"), default=str)
                self._safe(self._set, full, text, ttl * random.uniform(1 - JITTER, 1 + JITTER))
                return json.loads(text)
            finally:
                if owner:
                    self._safe(self._unlock, full, token)

    # ── helpers ──
    def _key_lock(self, key: str) -> threading.Lock:
        with self._locks_guard:
            if len(self._locks) > 1024:  # forget the locks of old generations
                self._locks = {k: v for k, v in self._locks.items() if v.locked()}
            return self._locks.setdefault(key, threading.Lock())

    def _wait(self, key: str) -> str | None:
        deadline = time.monotonic() + LOCK_MS / 1000
        while time.monotonic() < deadline:
            time.sleep(WAIT_STEP)
            hit = self._safe(self._get, key)
            if hit is not None:
                return hit
            if self._safe(self._get, f"lock:{key}") is None:  # the other instance gave up
                return None
        return None

    def _safe(self, operation: Callable, *args):
        try:
            return operation(*args)
        except Exception as exc:  # a cache problem never fails a request
            log.warning("cache %s failed (%s): computing without it", operation.__name__, type(exc).__name__)
            return None


class MemoryCache(Cache):
    """This process only: at most ``max_items`` values, least recently used out first, each with its TTL."""

    enabled = True
    backend = "memory"

    def __init__(self, max_items: int = 256) -> None:
        super().__init__()
        self.max_items = max_items
        self._items: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._guard = threading.Lock()

    def _get(self, key: str) -> str | None:
        with self._guard:
            item = self._items.get(key)
            if item is None:
                return None
            if item[0] < time.monotonic():
                del self._items[key]
                return None
            self._items.move_to_end(key)
            return item[1]

    def _set(self, key: str, value: str, ttl: float) -> None:
        with self._guard:
            self._items[key] = (time.monotonic() + ttl, value)
            self._items.move_to_end(key)
            while len(self._items) > self.max_items:
                self._items.popitem(last=False)

    def _incr(self, key: str) -> int:
        with self._guard:
            value = int(self._items.get(key, (0, "0"))[1]) + 1
            self._items[key] = (float("inf"), str(value))
            return value

    def __len__(self) -> int:
        return len(self._items)


class RedisCache(Cache):
    """Shared by every instance that uses the same Redis. Keys start with ``liversira:cache:``."""

    enabled = True
    backend = "redis"

    def __init__(self, client) -> None:
        super().__init__()
        self.client = client
        self._release = client.register_script(RELEASE)

    def _get(self, key: str) -> str | None:
        value = self.client.get(PREFIX + key)
        return value.decode() if isinstance(value, bytes) else value

    def _set(self, key: str, value: str, ttl: float) -> None:
        self.client.set(PREFIX + key, value, px=max(1, int(ttl * 1000)))

    def _incr(self, key: str) -> int:
        return int(self.client.incr(PREFIX + key))

    def _lock(self, key: str, token: str) -> bool:
        return bool(self.client.set(PREFIX + f"lock:{key}", token, nx=True, px=LOCK_MS))

    def _unlock(self, key: str, token: str) -> None:
        # Compare-and-delete in one step: a computation that outlived its lock (LOCK_MS) must not delete
        # the lock another instance has taken since.
        self._release(keys=[PREFIX + f"lock:{key}"], args=[token])


def redis_client(url: str, connect=None):
    """A connected Redis client for ``url`` (REDIS_URL), or None, logged, when it does not answer now.
    Shared by the cache, the sign-in rate limit and the used Google tickets."""
    try:
        if connect is None:
            import redis

            connect = lambda url: redis.Redis.from_url(url, socket_timeout=0.5,  # noqa: E731
                                                       socket_connect_timeout=1)
        client = connect(url)
        client.ping()
        return client
    except Exception as exc:
        log.warning("REDIS_URL is set but Redis cannot be reached (%s): no cache, and the sign-in limits "
                    "stay per process", type(exc).__name__)
        return None


def make_cache(mode: str, redis_url: str = "", max_items: int = 256, connect=None, client=None) -> Cache:
    """The cache the settings ask for: Redis when ``redis_url`` is set (or a ``client`` is given), else
    memory when ``mode`` is ``memory``, else none. A Redis that does not answer now gives no cache."""
    if redis_url and client is None:
        client = redis_client(redis_url, connect)
        if client is None:
            return Cache()
    if client is not None:
        log.info("cache: Redis")
        return RedisCache(client)
    if mode == "memory":
        log.info("cache: in this process, at most %d values", max_items)
        return MemoryCache(max_items)
    return Cache()
