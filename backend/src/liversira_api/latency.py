"""Response times per route, kept in memory: count, p50, p95, p99 and max over a bounded window.

``LatencyMiddleware`` times every HTTP request with ``time.perf_counter()`` and files it under the
route's *template* (``GET /api/cases/{case_id}``), never the path it was called with, so no id, query
string, body or user reaches these numbers. Requests that match no route are filed as ``unmatched``.

Memory is bounded: the newest ``window`` durations per route (a ``deque``), and at most
``MAX_ROUTES`` routes (the app has about 80). The numbers are this process's, since it started: they
reset on a restart and are not shared between instances (see DEPLOY.md, several instances).
"""

import math
import threading
import time
from collections import deque
from datetime import datetime, timezone

MAX_ROUTES = 300
UNMATCHED = "unmatched"
# A load balancer's health checks (every few seconds) are not the app's traffic: not timed.
NOT_TIMED = frozenset({"/healthz", "/readyz"})


def percentile(ordered: list[float], p: float) -> float:
    """Linear interpolation between the closest ranks (``ordered`` is sorted, not empty)."""
    k = (len(ordered) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (k - lo)


class LatencyWindow:
    def __init__(self, window: int = 1000):
        self.window = window
        self.started_at = datetime.now(timezone.utc)
        self._lock = threading.Lock()  # recorded on the event loop, read from a worker thread
        self._durations: dict[str, deque[float]] = {}
        self._counts: dict[str, int] = {}
        self._errors: dict[str, int] = {}

    def record(self, route: str, ms: float, status: int) -> None:
        with self._lock:
            durations = self._durations.get(route)
            if durations is None:
                if len(self._durations) >= MAX_ROUTES:
                    route = UNMATCHED
                durations = self._durations.setdefault(route, deque(maxlen=self.window))
            durations.append(ms)
            self._counts[route] = self._counts.get(route, 0) + 1
            if status >= 500:
                self._errors[route] = self._errors.get(route, 0) + 1

    def snapshot(self) -> list[dict]:
        """One row per route, slowest p95 first."""
        with self._lock:
            copies = {route: sorted(d) for route, d in self._durations.items()}
            counts, errors = dict(self._counts), dict(self._errors)
        rows = []
        for route, ordered in copies.items():
            if not ordered:
                continue
            rows.append({"route": route, "count": counts[route], "window": len(ordered),
                         "errors": errors.get(route, 0),
                         "p50_ms": round(percentile(ordered, 0.50), 2), "p95_ms": round(percentile(ordered, 0.95), 2),
                         "p99_ms": round(percentile(ordered, 0.99), 2), "max_ms": round(ordered[-1], 2)})
        return sorted(rows, key=lambda r: (-r["p95_ms"], r["route"]))


class LatencyMiddleware:
    """Pure ASGI: times the request until the app returns, the whole response sent."""

    def __init__(self, app, window: LatencyWindow):
        self.app, self.latency = app, window

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") in NOT_TIMED:
            return await self.app(scope, receive, send)
        status = 500

        async def send_status(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        start = time.perf_counter()
        try:
            await self.app(scope, receive, send_status)
        finally:
            route = scope.get("route")  # set by the router once a route matched (FastAPI's APIRoute)
            name = f"{scope['method']} {route.path}" if getattr(route, "path", None) else UNMATCHED
            self.latency.record(name, (time.perf_counter() - start) * 1000, status)
