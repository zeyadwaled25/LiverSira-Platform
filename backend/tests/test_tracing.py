"""Optional OpenTelemetry tracing (tracing.py): off by default, and no patient data in an exported span."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("opentelemetry.sdk")

from fastapi.testclient import TestClient  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402
from test_cases import C1, FakeModels, SECRET, post_case  # noqa: E402

from liversira_api import tracing  # noqa: E402
from liversira_api.config import Settings, load_settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402

BACKEND = Path(__file__).resolve().parents[1]
SECRET_NAME = "Synthetic Searchname"


def traced_app(monkeypatch, ratio=1.0):
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "make_exporter", lambda kind: exporter)
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, tracing_enabled=True,
                              tracing_sample_ratio=ratio), FakeModels())
    return app, exporter


def spans_of(app, exporter):
    app.state.tracer_provider.force_flush()
    return exporter.get_finished_spans()


def sign_in(app):
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post("/api/auth/register", json={"email": "dana@example.com", "full_name": "Dana Doctor",
                                                "password": "secret123"})
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


def test_off_by_default_and_the_sdk_is_never_imported():
    # FastAPI itself imports the opentelemetry API when it is installed (a no-op without a provider);
    # the SDK, the instrumentations and the exporter load only when tracing is on.
    assert load_settings({}).tracing_enabled is False
    code = ("from liversira_api.main import create_app; from liversira_api.config import Settings; import sys; "
            f"app = create_app(Settings(database_url='sqlite://', jwt_secret='{SECRET}'), models=object()); "
            "print(getattr(app.state, 'tracer', None), any(m.startswith(('opentelemetry.sdk', 'opentelemetry.instrumentation', 'opentelemetry.exporter')) for m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=BACKEND, check=True)
    assert out.stdout.split() == ["None", "False"]


def test_settings_from_the_environment():
    s = load_settings({"LIVERSIRA_TRACING": "true", "LIVERSIRA_TRACING_EXPORTER": "Console",
                       "LIVERSIRA_TRACING_SAMPLE_RATIO": "7"})
    assert s.tracing_enabled and s.tracing_exporter == "console" and s.tracing_sample_ratio == 1.0
    assert load_settings({"LIVERSIRA_TRACING": "true"}).tracing_sample_ratio == 0.1


def test_a_request_has_route_sql_and_model_spans(monkeypatch):
    app, exporter = traced_app(monkeypatch)
    client = sign_in(app)
    assert post_case(client, C1).status_code == 201
    spans = spans_of(app, exporter)
    server = [s for s in spans if s.name == "POST /api/cases"]
    assert len(server) == 1
    trace_id = server[0].context.trace_id
    in_trace = [s for s in spans if s.context.trace_id == trace_id]
    names = {s.name for s in in_trace}
    assert {"model.cv.predict", "model.nlp.analyze"} <= names
    assert any(s.attributes.get("db.statement", "").startswith("INSERT INTO cases") for s in in_trace)
    cv = next(s for s in in_trace if s.name == "model.cv.predict")
    assert cv.parent.span_id == server[0].context.span_id
    assert dict(cv.attributes) == {"liversira.model.kind": "cv", "liversira.model.outcome": "ok"}
    assert server[0].attributes["http.route"] == "/api/cases"


def test_no_id_query_client_or_value_leaves_in_a_span(monkeypatch):
    app, exporter = traced_app(monkeypatch)
    client = sign_in(app)
    case_id = post_case(client, C1, name="scan-of-synthetic.png").json()["id"]
    client.get(f"/api/cases/{case_id}?x=1", headers={"User-Agent": "UA-Probe/9"})
    client.get("/api/cases", params={"q": SECRET_NAME})
    spans = spans_of(app, exporter)
    assert any(s.name == "GET /api/cases/{case_id}" for s in spans)
    text = json.dumps([{"name": s.name, "attributes": dict(s.attributes),
                        "events": [dict(e.attributes) for e in s.events]} for s in spans])
    for leak in (f"/api/cases/{case_id}", SECRET_NAME, "Searchname", "UA-Probe", "127.0.0.1", "testclient",
                 "dana@example.com", "Dana Doctor", "scan-of-synthetic", "secret123", "LIVER"):
        assert leak not in text, leak
    for s in spans:
        assert set(s.attributes) <= tracing.ALLOWED


def test_an_error_keeps_its_type_and_not_its_message(monkeypatch):
    app, exporter = traced_app(monkeypatch)

    @app.get("/api/explode")
    def explode():
        raise RuntimeError("patient Synthetic Searchname broke it")

    assert sign_in(app).get("/api/explode").status_code == 500
    span = next(s for s in spans_of(app, exporter) if s.name == "GET /api/explode")
    assert span.status.status_code.name == "ERROR" and not span.status.description
    events = [dict(e.attributes) for e in span.events]
    assert events and all(set(e) <= {"exception.type"} for e in events)
    assert "Searchname" not in json.dumps(events)


def test_sampling_zero_sends_nothing_and_health_is_never_traced(monkeypatch):
    app, exporter = traced_app(monkeypatch, ratio=0.0)
    client = sign_in(app)
    client.get("/api/cases")
    assert spans_of(app, exporter) == ()
    app, exporter = traced_app(monkeypatch)
    TestClient(app).get("/api/health")
    assert spans_of(app, exporter) == ()


def test_missing_packages_leave_tracing_off(monkeypatch, caplog):
    import builtins

    real_import = builtins.__import__

    def no_otel(name, *args, **kwargs):
        if name.startswith("opentelemetry"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_otel)
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, tracing_enabled=True), FakeModels())
    assert getattr(app.state, "tracer", None) is None
    assert "tracing packages are not installed" in caplog.text
    assert TestClient(app).get("/api/health").status_code == 200
