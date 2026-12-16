"""Phase 6, item 18: ready for 2+ instances behind a load balancer, with nothing changed for one.

/healthz and /readyz; the sign-in rate limit and the used Google tickets shared in Redis when REDIS_URL
is set (per process otherwise, as before); migrations and the retention purge safe when several
instances start together on PostgreSQL."""

import logging
import os
import threading
import time

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, inspect, text, update  # noqa: E402
from test_cache import redis_url  # noqa: E402, F401  (a real redis-server, when one is installed)
from test_cases import C1, C2, SECRET, FakeModels, client_for, post_case  # noqa: E402
from test_cursor_pagination import empty_postgres  # noqa: E402

from liversira_api import migrate  # noqa: E402
from liversira_api.cache import Cache, redis_client  # noqa: E402
from liversira_api.config import Settings  # noqa: E402
from liversira_api.db import normalize_url  # noqa: E402
from liversira_api.identity.google import SharedTickets, _UsedTickets  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import Case  # noqa: E402
from liversira_api.ratelimit import RateLimiter, SharedRateLimiter, make_rate_limiter  # noqa: E402
from liversira_api.readiness import Readiness  # noqa: E402
from liversira_api.retention import purge_expired  # noqa: E402
from liversira_api.services import ModelService  # noqa: E402

PG = os.environ.get("LIVERSIRA_TEST_DATABASE_URL")
needs_postgres = pytest.mark.skipif(not PG, reason="LIVERSIRA_TEST_DATABASE_URL is not set")


def app_for(**overrides):
    settings = Settings(**{"database_url": "sqlite://", "jwt_secret": SECRET, **overrides})
    return create_app(settings, FakeModels())


class SlowModels(FakeModels):
    """Not loaded until ``warm`` runs (and ``release`` is set); ``fail`` makes loading fail."""

    def __init__(self, fail=False):
        super().__init__()
        self.loaded, self.fail, self.warmed = False, fail, 0
        self.release = threading.Event()

    def warm(self):
        self.warmed += 1
        self.release.wait(5)
        self.loaded = not self.fail

    def info(self):
        return [{"kind": kind, "loaded": self.loaded, "available": not (self.fail and self.warmed)}
                for kind in ("cv", "nlp")]


# ── /healthz and /readyz ──

def test_healthz_and_readyz_with_the_models_loaded():
    client = TestClient(app_for())
    assert client.get("/healthz").json() == {"status": "ok"}
    r = client.get("/readyz")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert r.json() == {"status": "ready", "checks": {"database": "ok", "models": {}}}


def test_readyz_loads_the_models_in_the_background_and_is_ready_once_they_are():
    models = SlowModels()
    client = TestClient(create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), models))
    r = client.get("/readyz")
    assert r.status_code == 503 and r.json()["checks"]["models"] == {"cv": "loading", "nlp": "loading"}
    assert client.get("/healthz").status_code == 200  # alive while it warms up
    assert client.get("/readyz").status_code == 503 and models.warmed == 1  # one load at a time
    models.release.set()
    for _ in range(100):
        if client.get("/readyz").status_code == 200:
            break
        time.sleep(0.02)
    assert client.get("/readyz").json()["checks"]["models"] == {"cv": "loaded", "nlp": "loaded"}


def test_a_model_that_cannot_load_keeps_the_instance_out_and_is_retried_slowly():
    models = SlowModels(fail=True)
    models.release.set()
    now = [0.0]
    readiness = Readiness(app_for().state.database, models, retry_seconds=30, clock=lambda: now[0])
    readiness.check()
    readiness._loading.join(5)
    ready, body = readiness.check()
    assert not ready and body["checks"]["models"] == {"cv": "unavailable", "nlp": "unavailable"}
    assert models.warmed == 1  # not again within 30 s
    now[0] = 31.0
    readiness.check()
    readiness._loading.join(5)
    assert models.warmed == 2


def test_real_model_service_with_missing_files_is_not_ready_and_says_nothing_more(tmp_path):
    client = TestClient(create_app(Settings(database_url="sqlite://", jwt_secret=SECRET),
                                   ModelService(tmp_path)))
    client.get("/readyz")
    client.app.state.readiness._loading.join(10)
    r = client.get("/readyz")
    assert r.status_code == 503
    assert r.json() == {"status": "not ready",
                        "checks": {"database": "ok", "models": {"cv": "unavailable", "nlp": "unavailable"}}}
    assert str(tmp_path) not in r.text


def test_readyz_says_when_the_database_does_not_answer(caplog):
    class Down:
        class engine:  # noqa: N801
            @staticmethod
            def connect():
                raise OSError("connection refused to db.internal:5432")

    with caplog.at_level(logging.WARNING):
        ready, body = Readiness(Down, FakeModels()).check()
    assert not ready and body["checks"]["database"] == "unreachable"
    assert "db.internal" not in caplog.text


def test_health_checks_are_not_counted_as_traffic():
    app = app_for()
    client = TestClient(app)
    for path in ("/healthz", "/readyz", "/api/health"):
        client.get(path)
    routes = {row["route"] for row in app.state.latency.snapshot()}
    assert routes == {"GET /api/health"}


# ── per-process state: the default is unchanged ──

def test_without_redis_everything_stays_in_the_process():
    app = app_for()
    assert type(app.state.auth_limiter) is RateLimiter and app.state.used_tickets is None
    assert type(app.state.cache) is Cache
    assert type(make_rate_limiter(10)) is RateLimiter and type(make_rate_limiter(0, object())) is RateLimiter


def test_an_unreachable_redis_leaves_every_limit_in_the_process(caplog):
    with caplog.at_level(logging.WARNING):
        app = app_for(redis_url="redis://127.0.0.1:1/0", cache_mode="memory")
    assert type(app.state.auth_limiter) is RateLimiter and app.state.used_tickets is None
    assert type(app.state.cache) is Cache and not app.state.cache.enabled  # asked for Redis: no cache
    assert "Redis cannot be reached" in caplog.text


class BrokenRedis:
    def register_script(self, script):
        def run(**kwargs):
            raise ConnectionError("down")
        return run

    def set(self, *args, **kwargs):
        raise ConnectionError("down")


def test_a_redis_failure_falls_back_to_the_process_limits(caplog):
    limiter = SharedRateLimiter(BrokenRedis(), limit=2)
    with caplog.at_level(logging.WARNING):
        results = [limiter.hit("login:1.2.3.4") for _ in range(3)]
    assert results[:2] == [None, None] and results[2] >= 1  # still limited, by this process
    assert "counting in this process" in caplog.text
    tickets = SharedTickets(BrokenRedis())
    expires = time.time() + 60
    assert tickets.claim("t1", expires) and not tickets.claim("t1", expires)


# ── shared in Redis ──

def test_real_redis_one_rate_limit_for_every_instance(redis_url):  # noqa: F811
    client = redis_client(redis_url)
    one, two = make_rate_limiter(3, client), make_rate_limiter(3, redis_client(redis_url))
    assert isinstance(one, SharedRateLimiter)
    results = [one.hit("login:10.0.0.1"), two.hit("login:10.0.0.1"), one.hit("login:10.0.0.1"),
               two.hit("login:10.0.0.1")]
    assert results[:3] == [None, None, None] and 1 <= results[3] <= 60
    assert one.hit("login:10.0.0.2") is None  # another client: its own window
    keys = [k.decode() for k in client.keys("liversira:ratelimit:*")]
    assert len(keys) == 2 and not any("10.0.0" in k for k in keys)  # hashed: no address in Redis
    assert 0 < client.pttl(keys[0]) <= 60_000


def test_real_redis_a_google_ticket_is_traded_once_across_instances(redis_url):  # noqa: F811
    one, two = SharedTickets(redis_client(redis_url)), SharedTickets(redis_client(redis_url))
    expires = time.time() + 120
    assert one.claim("jti-1", expires) and not two.claim("jti-1", expires) and not one.claim("jti-1", expires)
    assert two.claim("jti-2", expires)
    assert 0 < redis_client(redis_url).pttl("liversira:google-ticket:jti-1") <= 120_000
    assert isinstance(_UsedTickets(), _UsedTickets)


def test_real_redis_sign_in_attempts_are_counted_across_two_apps(redis_url):  # noqa: F811
    apps = [app_for(redis_url=redis_url, auth_rate_limit_per_minute=2) for _ in range(2)]
    assert all(isinstance(a.state.auth_limiter, SharedRateLimiter) for a in apps)
    assert all(isinstance(a.state.used_tickets, SharedTickets) for a in apps)
    clients = [TestClient(a) for a in apps]
    body = {"email": "nobody-shared@example.com", "password": "wrong-123"}
    codes = [clients[i % 2].post("/api/auth/login", json=body).status_code for i in range(3)]
    assert codes == [401, 401, 429]


# ── several instances starting together on PostgreSQL ──

@needs_postgres
def test_migrations_run_once_when_instances_start_together():
    empty_postgres(PG)
    results, errors = [], []

    def start():
        try:
            results.append(migrate.upgrade_database(PG))
        except Exception as exc:  # pragma: no cover - the failure is the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=start) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    try:
        assert not errors and len(set(results)) == 1 and results[0]
        engine = create_engine(normalize_url(PG))
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM alembic_version")).scalar() == 1
            assert "cases" in inspect(conn).get_table_names()
        engine.dispose()
    finally:
        empty_postgres(PG)


@needs_postgres
def test_two_instances_purging_at_once_delete_each_expired_case_once():
    empty_postgres(PG)
    client = client_for(FakeModels(p1=True, c3_count="1"), database_url=PG)
    try:
        for report in (C1, C2, C1):
            assert post_case(client, report, same_exam=False).status_code == 201
        database = client.app.state.database
        with database.sessions() as db:
            db.execute(update(Case).values(expires_at=text("now() - interval '1 day'")))
            db.commit()
        first_holds, release = threading.Event(), threading.Event()
        seen = {"first": [], "second": []}

        def first_on_delete(case):
            seen["first"].append(case.id)
            first_holds.set()
            release.wait(10)  # keep the rows locked while the other instance purges

        def purge(on_delete):
            with database.sessions() as db:
                purge_expired(db, on_delete=on_delete)

        first = threading.Thread(target=purge, args=(first_on_delete,))
        first.start()
        assert first_holds.wait(10)
        purge(lambda case: seen["second"].append(case.id))  # does not wait, takes nothing
        release.set()
        first.join(10)
        assert len(seen["first"]) == 3 and seen["second"] == []
        with database.sessions() as db:
            assert db.query(Case).count() == 0
    finally:
        client.app.state.database.engine.dispose()
        empty_postgres(PG)
