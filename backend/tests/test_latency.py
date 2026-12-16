"""Response times per route (latency.py), shown on the admin's monitoring page next to the model measures."""

import json
import statistics

import pytest

pytest.importorskip("fastapi")

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from test_cases import C1, FakeModels, SECRET, client_for, post_case  # noqa: E402
from test_identity import admin_client  # noqa: E402

from liversira_api import latency  # noqa: E402
from liversira_api.config import Settings, load_settings  # noqa: E402
from liversira_api.latency import LatencyWindow, percentile  # noqa: E402
from liversira_api.main import create_app  # noqa: E402


def test_percentiles_match_the_standard_library():
    values = sorted(float(v) for v in [5, 1, 9, 3, 7, 2, 8, 4, 6, 10, 250])
    cuts = statistics.quantiles(values, n=100, method="inclusive")
    assert percentile(values, 0.50) == pytest.approx(statistics.median(values))
    assert percentile(values, 0.95) == pytest.approx(cuts[94])
    assert percentile(values, 0.99) == pytest.approx(cuts[98])
    assert percentile([4.0], 0.99) == 4.0


def test_the_window_is_bounded_and_the_count_is_not():
    w = LatencyWindow(window=100)
    for i in range(1, 251):
        w.record("GET /api/cases", float(i), 200)
    w.record("GET /api/cases", 1000.0, 503)
    [row] = w.snapshot()
    assert row["count"] == 251 and row["window"] == 100 and row["errors"] == 1
    assert row["max_ms"] == 1000.0 and row["p50_ms"] == pytest.approx(201.5)  # the newest 100: 152..250 and 1000


def test_routes_are_capped(monkeypatch):
    monkeypatch.setattr(latency, "MAX_ROUTES", 3)
    w = LatencyWindow(window=10)
    for i in range(6):
        w.record(f"GET /r{i}", 1.0, 200)
    assert {r["route"] for r in w.snapshot()} == {"GET /r0", "GET /r1", "GET /r2", "unmatched"}


def test_requests_are_filed_under_route_templates_with_no_id_or_query():
    client = client_for()
    ids = [post_case(client, C1).json()["id"] for _ in range(3)]
    for case_id in ids:
        assert client.get(f"/api/cases/{case_id}?q=Synthetic%20Name").status_code == 200
    client.get("/api/does-not-exist/12345")
    admin = admin_client(client.app)
    body = admin.get("/api/admin/monitoring").json()["latency"]
    routes = {r["route"]: r for r in body["routes"]}
    assert routes["GET /api/cases/{case_id}"]["count"] == 3
    assert routes["POST /api/cases"]["count"] == 3
    assert routes["unmatched"]["count"] == 1
    assert body["window"] == 1000 and body["since"]
    text = json.dumps(body)
    assert "Synthetic" not in text and "12345" not in text and "?" not in text
    assert not any(f"/api/cases/{i}" in text for i in ids)
    for r in body["routes"]:
        assert set(r) == {"route", "count", "window", "errors", "p50_ms", "p95_ms", "p99_ms", "max_ms"}
        assert 0 <= r["p50_ms"] <= r["p95_ms"] <= r["p99_ms"] <= r["max_ms"]


def test_server_errors_are_counted():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels())

    @app.get("/api/boom")
    def boom():
        raise RuntimeError("boom")

    @app.get("/api/teapot")
    def teapot():
        raise HTTPException(503, "busy")

    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/api/boom").status_code == 500
    assert client.get("/api/teapot").status_code == 503
    assert client.get("/api/health").status_code == 200
    rows = {r["route"]: r for r in app.state.latency.snapshot()}
    assert rows["GET /api/boom"]["errors"] == 1 and rows["GET /api/teapot"]["errors"] == 1
    assert rows["GET /api/health"]["errors"] == 0


def test_timing_can_be_turned_off():
    assert load_settings({}).latency_window == 1000
    assert load_settings({"LIVERSIRA_LATENCY_WINDOW": "0"}).latency_window == 0
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, latency_window=0), FakeModels())
    assert app.state.latency is None
    admin = admin_client(app)
    assert admin.get("/api/admin/monitoring").json()["latency"] is None


def test_only_the_administrator_sees_them():
    client = client_for()
    assert client.get("/api/admin/monitoring").status_code == 403
