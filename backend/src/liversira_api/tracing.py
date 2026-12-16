"""Optional OpenTelemetry tracing: off by default, so a slow request can be followed to its SQL and model spans.

    LIVERSIRA_TRACING=true                          # on (default off: the SDK is never imported)
    LIVERSIRA_TRACING_EXPORTER=otlp                 # otlp (default) or console (the server log)
    LIVERSIRA_TRACING_SAMPLE_RATIO=0.1              # share of new traces kept (default 10%)
    OTEL_EXPORTER_OTLP_ENDPOINT=https://...         # the standard OpenTelemetry variables pick the backend:
    OTEL_EXPORTER_OTLP_HEADERS=authorization=...    # Jaeger, Grafana Cloud, Honeycomb... (no new service here)

Spans: one per request, named by its route template (``POST /api/cases``); one per SQL statement
under it; and ``model.cv.predict`` / ``model.nlp.analyze`` around the two model calls.

**No patient data leaves the server in a span.** Every span passes through ``ScrubbingExporter``
before it is sent, which keeps only the attributes in ``ALLOWED`` (method, route template, status
code, SQL text with its placeholders, model kind and outcome) and drops the rest: the real path (it
holds ids), the query string, client address, user agent, headers. SQL parameters are never recorded
(the SQLAlchemy instrumentation does not read them), exception messages and status descriptions are
dropped (a database error can quote a value), only the exception type is kept.

The packages are the ``tracing`` extra (``pip install -e 'backend[tracing]'``); if they are missing
while ``LIVERSIRA_TRACING=true``, the API logs a warning and runs without tracing.
"""

import logging
from contextlib import contextmanager, nullcontext

log = logging.getLogger(__name__)

SERVICE_NAME = "liversira-api"
NOT_TRACED = "/api/health,/healthz,/readyz"
# The only span attributes that are exported. Anything else an instrumentation adds is dropped.
ALLOWED = frozenset({
    "http.method", "http.request.method", "http.route", "http.status_code", "http.response.status_code",
    "http.scheme", "url.scheme", "http.flavor", "network.protocol.version",
    "db.system", "db.system.name", "db.name", "db.namespace", "db.statement", "db.query.text", "db.operation",
    "liversira.model.kind", "liversira.model.outcome",
})
MAX_STATEMENT = 2000


def _scrub(span):
    """A copy of ``span`` with only allowed attributes, no exception messages and no status text."""
    from opentelemetry.sdk.trace import Event, ReadableSpan
    from opentelemetry.trace import Status

    attributes = {}
    for key, value in (span.attributes or {}).items():
        if key in ALLOWED:
            if isinstance(value, str) and len(value) > MAX_STATEMENT:
                value = value[:MAX_STATEMENT] + " ..."
            attributes[key] = value
    events = [Event(e.name, {k: v for k, v in (e.attributes or {}).items() if k == "exception.type"}, e.timestamp)
              for e in span.events]
    return ReadableSpan(name=span.name, context=span.context, parent=span.parent, resource=span.resource,
                        attributes=attributes, events=events, links=(), kind=span.kind,
                        status=Status(span.status.status_code), start_time=span.start_time, end_time=span.end_time,
                        instrumentation_scope=span.instrumentation_scope)


class ScrubbingExporter:
    """Wraps the real exporter: every span is scrubbed (``_scrub``) before it leaves the process."""

    def __init__(self, inner):
        self.inner = inner

    def export(self, spans):
        return self.inner.export([_scrub(s) for s in spans])

    def shutdown(self):
        return self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000):
        flush = getattr(self.inner, "force_flush", None)
        return flush(timeout_millis) if flush else True


def make_exporter(kind: str):
    if kind == "console":
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter

        return ConsoleSpanExporter()
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    return OTLPSpanExporter()  # endpoint, headers and timeout from the OTEL_EXPORTER_OTLP_* variables


def setup_tracing(app, engine, settings) -> bool:
    """Instrument this app and its database engine (not the whole process). False when off."""
    if not settings.tracing_enabled:
        return False
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.sqlalchemy.engine import EngineTracer
        from opentelemetry.metrics import NoOpMeterProvider
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
    except ImportError:
        log.warning("LIVERSIRA_TRACING is on but the tracing packages are not installed "
                    "(pip install 'liversira-api[tracing]'): running without tracing")
        return False
    resource = Resource.create({"service.name": SERVICE_NAME, "deployment.environment": settings.environment})
    provider = TracerProvider(resource=resource, sampler=ParentBased(TraceIdRatioBased(settings.tracing_sample_ratio)))
    provider.add_span_processor(BatchSpanProcessor(ScrubbingExporter(make_exporter(settings.tracing_exporter))))
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider, meter_provider=NoOpMeterProvider(),
                                       excluded_urls=NOT_TRACED, exclude_spans=["receive", "send"])
    connections = NoOpMeterProvider().get_meter(__name__).create_up_down_counter("db.client.connections.usage")
    EngineTracer(provider.get_tracer("opentelemetry.instrumentation.sqlalchemy"), engine, connections,
                 enable_commenter=False)
    app.state.tracer_provider = provider
    app.state.tracer = provider.get_tracer("liversira_api")
    log.info("Tracing on: %s exporter, %.0f%% of traces", settings.tracing_exporter,
             settings.tracing_sample_ratio * 100)
    return True


@contextmanager
def model_span(app, kind: str):
    """A span around one model call (``kind``: cv or nlp), or nothing when tracing is off. Yields a
    function that records the outcome (ok, rejected, unavailable, failed)."""
    tracer = getattr(app.state, "tracer", None)
    if tracer is None:
        with nullcontext():
            yield lambda outcome: None
        return
    name = "model.cv.predict" if kind == "cv" else "model.nlp.analyze"
    with tracer.start_as_current_span(name, attributes={"liversira.model.kind": kind}) as span:
        yield lambda outcome: span.set_attribute("liversira.model.outcome", outcome)


def shutdown_tracing(app) -> None:
    provider = getattr(app.state, "tracer_provider", None)
    if provider is not None:
        provider.shutdown()  # sends what is still buffered
