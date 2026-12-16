"""Phase 6, item 16: the optional cache. Off by default; in this process or in Redis when asked; one
computation per key under load; never fails a request; never holds patient or user data."""

import json
import logging
import shutil
import socket
import subprocess
import threading
import time

import pytest

pytest.importorskip("fastapi")

from sqlalchemy import event  # noqa: E402
from test_care_links import verified_doctor  # noqa: E402
from test_cases import C1, C2, SECRET, FakeModels, post_case  # noqa: E402
from test_identity import admin_client  # noqa: E402

from liversira_api import cache as cache_module  # noqa: E402
from liversira_api.cache import Cache, MemoryCache, RedisCache, make_cache  # noqa: E402
from liversira_api.config import Settings, load_settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402


class FakeRedis:
    """Enough of redis-py for RedisCache: one shared dict stands for one Redis server."""

    def __init__(self, store=None, fail=False):
        self.store = {} if store is None else store
        self.fail = fail
        self.lock = threading.Lock()

    def _check(self):
        if self.fail:
            raise ConnectionError("down")

    def ping(self):
        self._check()
        return True

    def get(self, key):
        self._check()
        with self.lock:
            item = self.store.get(key)
            if item is None or item[0] < time.monotonic():
                return None
            return item[1].encode()

    def set(self, key, value, px=None, nx=False):
        self._check()
        with self.lock:
            if nx and key in self.store and self.store[key][0] >= time.monotonic():
                return None
            self.store[key] = (time.monotonic() + (px / 1000 if px else 1e9), str(value))
            return True

    def incr(self, key):
        self._check()
        with self.lock:
            value = int(self.store.get(key, (0, "0"))[1]) + 1
            self.store[key] = (1e18, str(value))
            return value

    def delete(self, key):
        self._check()
        with self.lock:
            self.store.pop(key, None)

    def register_script(self, script):
        assert "GET" in script and "DEL" in script  # cache.RELEASE: compare-and-delete

        def release(keys, args):
            self._check()
            with self.lock:
                item = self.store.get(keys[0])
                if item is not None and item[1] == args[0]:
                    del self.store[keys[0]]
                    return 1
                return 0
        return release


# ── choosing the cache ──

def test_off_by_default_and_chosen_by_the_environment():
    assert load_settings({}).cache_mode == "off" and load_settings({}).redis_url == ""
    assert type(make_cache("off", "")) is Cache and not make_cache("off", "").enabled
    assert isinstance(make_cache("memory", ""), MemoryCache)
    redis = make_cache("off", "redis://cache:6379/0", connect=lambda url: FakeRedis())
    assert isinstance(redis, RedisCache)
    settings = load_settings({"LIVERSIRA_CACHE": "memory", "LIVERSIRA_CACHE_TTL_SECONDS": "30",
                              "REDIS_URL": "redis://x:6379/0"})
    assert (settings.cache_mode, settings.cache_ttl_seconds, settings.redis_url) == ("memory", 30.0, "redis://x:6379/0")


def test_an_unreachable_redis_at_start_is_logged_and_gives_no_cache(caplog):
    with caplog.at_level(logging.WARNING):
        cache = make_cache("memory", "redis://nowhere:6379/0", connect=lambda url: FakeRedis(fail=True))
    assert type(cache) is Cache and not cache.enabled
    assert "Redis cannot be reached" in caplog.text and "nowhere" not in caplog.text


def test_with_the_cache_off_every_call_computes():
    calls = []
    cache = Cache()
    for _ in range(3):
        assert cache.get_or_compute("ns", "k", 60, lambda: calls.append(1) or {"n": len(calls)}) == {"n": len(calls)}
    assert len(calls) == 3


# ── the memory backend ──

def test_memory_keeps_values_for_their_time_and_forgets_the_least_recently_used():
    cache = MemoryCache(max_items=2)
    calls = []

    def compute(name):
        return lambda: calls.append(name) or name

    assert cache.get_or_compute("ns", "a", 60, compute("a")) == "a"
    assert cache.get_or_compute("ns", "a", 60, compute("a")) == "a" and calls == ["a"]
    cache.get_or_compute("ns", "b", 60, compute("b"))
    cache.get_or_compute("ns", "a", 60, compute("a"))  # a is now the most recently used
    cache.get_or_compute("ns", "c", 60, compute("c"))  # b goes
    assert calls == ["a", "b", "c"]
    cache.get_or_compute("ns", "a", 60, compute("a"))
    cache.get_or_compute("ns", "b", 60, compute("b"))
    assert calls == ["a", "b", "c", "b"]
    cache.get_or_compute("ns", "short", 0.05, compute("short"))
    time.sleep(0.08)
    cache.get_or_compute("ns", "short", 0.05, compute("short"))
    assert calls.count("short") == 2


def test_each_caller_gets_its_own_copy():
    cache = MemoryCache()
    first = cache.get_or_compute("ns", "k", 60, lambda: {"items": [1, 2]})
    first["items"].append(3)
    assert cache.get_or_compute("ns", "k", 60, lambda: {"items": []}) == {"items": [1, 2]}


def test_bump_makes_the_namespace_compute_again():
    cache = MemoryCache()
    calls = []
    cache.get_or_compute("ns", "k", 60, lambda: calls.append(1) or 1)
    cache.get_or_compute("other", "k", 60, lambda: calls.append(2) or 2)
    cache.bump("ns")
    cache.get_or_compute("ns", "k", 60, lambda: calls.append(3) or 3)
    cache.get_or_compute("other", "k", 60, lambda: calls.append(4) or 4)
    assert calls == [1, 2, 3]


def test_values_live_their_time_with_a_little_jitter():
    cache = MemoryCache()
    seen = []
    cache._set = lambda key, value, ttl: seen.append(ttl)
    for i in range(50):
        cache.get_or_compute("ns", f"k{i}", 100, lambda: 1)
    assert all(90 <= t <= 110 for t in seen) and len({round(t, 3) for t in seen}) > 10


# ── stampede protection ──

def stampede(caches, threads=20, work=0.1):
    """``threads`` callers ask at once for a missing key, spread over ``caches`` (one per instance)."""
    calls = []
    start = threading.Barrier(threads)
    results = []

    def compute():
        calls.append(1)
        time.sleep(work)
        return {"value": 42}

    def ask(i):
        start.wait()
        results.append(caches[i % len(caches)].get_or_compute("ns", "k", 60, compute))

    pool = [threading.Thread(target=ask, args=(i,)) for i in range(threads)]
    for t in pool:
        t.start()
    for t in pool:
        t.join()
    return calls, results


def test_one_computation_per_key_in_one_process():
    calls, results = stampede([MemoryCache()])
    assert len(calls) == 1 and results == [{"value": 42}] * 20


def test_one_computation_per_key_across_instances_sharing_redis():
    store = {}
    instances = [RedisCache(FakeRedis(store)) for _ in range(3)]
    calls, results = stampede(instances)
    assert len(calls) == 1 and results == [{"value": 42}] * 20
    assert not any(k.startswith("liversira:cache:lock:") for k in store)  # the lock is released


def test_a_lock_is_released_only_by_its_own_computation():
    store = {}
    one, two = RedisCache(FakeRedis(store)), RedisCache(FakeRedis(store))
    assert one._lock("k", "token-one") and not two._lock("k", "token-two")
    store["liversira:cache:lock:k"] = (time.monotonic() + 10, "token-two")  # one's lock expired; two took it
    one._unlock("k", "token-one")  # one finishes late: it must not delete two's lock
    assert store["liversira:cache:lock:k"][1] == "token-two"
    two._unlock("k", "token-two")
    assert "liversira:cache:lock:k" not in store


def test_a_redis_failure_during_a_request_computes_without_the_cache(caplog):
    client = FakeRedis()
    cache = RedisCache(client)
    client.fail = True
    with caplog.at_level(logging.WARNING):
        assert cache.get_or_compute("ns", "k", 60, lambda: {"ok": True}) == {"ok": True}
        cache.bump("ns")
    assert "computing without it" in caplog.text


# ── in the app: the monitoring aggregates ──

def app_with(**overrides):
    settings = Settings(database_url="sqlite://", jwt_secret=SECRET, **overrides)
    app = create_app(settings, FakeModels(p1=True, c3_count="1"))
    admin = admin_client(app)
    doctor = verified_doctor(app, admin)
    for report in (C1, C2):
        assert post_case(doctor, report, same_exam=False).status_code == 201
    return app, admin, doctor


def inference_reads(app, client) -> tuple[dict, int]:
    seen = []

    def count(conn, cursor, statement, *args):
        if "FROM ai_inferences" in statement:
            seen.append(statement)

    engine = app.state.database.engine
    event.listen(engine, "before_cursor_execute", count)
    try:
        r = client.get("/api/admin/monitoring")
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert r.status_code == 200, r.text
    return r.json(), len(seen)


def test_without_a_cache_the_monitoring_page_reads_the_records_every_time():
    app, admin, _ = app_with()
    assert not app.state.cache.enabled
    assert inference_reads(app, admin)[1] == 1 and inference_reads(app, admin)[1] == 1


def test_with_the_memory_cache_monitoring_is_read_once_until_a_case_changes_it():
    app, admin, doctor = app_with(cache_mode="memory")
    first, reads = inference_reads(app, admin)
    again, reads_again = inference_reads(app, admin)
    assert (reads, reads_again) == (1, 0)
    strip = lambda body: {k: v for k, v in body.items() if k != "latency"}  # noqa: E731
    assert strip(again) == strip(first) and again["latency"]["routes"]  # response times stay live
    assert post_case(doctor, C1, same_exam=False).status_code == 201  # a new case: stale
    after, reads_after = inference_reads(app, admin)
    assert reads_after == 1 and after["nlp"]["reports"] == first["nlp"]["reports"] + 1
    case_id = doctor.get("/api/cases?limit=1").json()["items"][0]["id"]
    assert doctor.delete(f"/api/cases/{case_id}").status_code == 204  # a deleted case: stale
    assert inference_reads(app, admin)[0]["nlp"]["reports"] == first["nlp"]["reports"]


def test_an_empty_memory_cache_is_still_used():
    """No write since start (no case yet in this process): the first read is still kept."""
    settings = Settings(database_url="sqlite://", jwt_secret=SECRET, cache_mode="memory")
    app = create_app(settings, FakeModels(p1=True, c3_count="1"))
    admin = admin_client(app)
    assert len(app.state.cache) == 0
    assert (inference_reads(app, admin)[1], inference_reads(app, admin)[1]) == (1, 0)


def test_the_cache_holds_nothing_about_a_patient_or_a_user():
    app, admin, doctor = app_with(cache_mode="memory")
    for url in ("/api/cases", "/api/dashboard", "/api/auth/me", "/api/models", "/api/patients"):
        doctor.get(url)
    case_id = doctor.get("/api/cases?limit=1").json()["items"][0]["id"]
    doctor.get(f"/api/cases/{case_id}")
    admin.get("/api/admin/monitoring")
    admin.get("/api/admin/monitoring?days=7")
    keys = list(app.state.cache._items)
    assert keys and all(k.startswith(("monitoring:", "gen:monitoring")) for k in keys), keys
    stored = " ".join(v for _, v in app.state.cache._items.values())
    assert "FINDINGS" not in stored and "dana@example.com" not in stored and "scan.png" not in stored


# ── against a real Redis, when one is installed ──

@pytest.fixture(scope="module")
def redis_url():
    if not shutil.which("redis-server"):
        pytest.skip("no redis-server")
    pytest.importorskip("redis")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = subprocess.Popen(["redis-server", "--port", str(port), "--save", "", "--appendonly", "no"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.1).close()
                break
            except OSError:
                time.sleep(0.05)
        yield f"redis://127.0.0.1:{port}/0"
    finally:
        server.terminate()
        server.wait()


def test_real_redis_two_instances_share_values_and_invalidation(redis_url):
    one, two = make_cache("off", redis_url), make_cache("off", redis_url)
    assert isinstance(one, RedisCache) and isinstance(two, RedisCache)
    calls, results = stampede([one, two])
    assert len(calls) == 1 and results == [{"value": 42}] * 20
    two.bump("ns")
    assert one.get_or_compute("ns", "k", 60, lambda: {"value": 7}) == {"value": 7}
    stored = one.client.get(f"{cache_module.PREFIX}ns:1:k")
    assert json.loads(stored) == {"value": 7} and 54_000 <= one.client.pttl(f"{cache_module.PREFIX}ns:1:k") <= 66_000


def test_real_redis_lock_release_is_compare_and_delete(redis_url):
    one, two = make_cache("off", redis_url), make_cache("off", redis_url)
    key = "liversira:cache:lock:k"
    assert one._lock("k", "token-one")
    one.client.set(key, "token-two", px=10_000)  # one's lock expired and two took it
    one._unlock("k", "token-one")
    assert one.client.get(key) == b"token-two"
    two._unlock("k", "token-two")
    assert one.client.get(key) is None


def test_real_redis_in_the_app(redis_url):
    app, admin, doctor = app_with(redis_url=redis_url)
    assert app.state.cache.backend == "redis"
    assert [inference_reads(app, admin)[1] for _ in range(2)] == [1, 0]
    assert post_case(doctor, C1, same_exam=False).status_code == 201
    assert inference_reads(app, admin)[1] == 1
