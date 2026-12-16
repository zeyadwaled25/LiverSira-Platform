"""Health checks a load balancer can use (Phase 6, item 18).

``GET /healthz`` (liveness): the process answers. Nothing else is checked, so a slow database never
gets a healthy instance restarted.

``GET /readyz`` (readiness): this instance can serve cases now, 200, or not yet, 503. It checks that
the database answers ``SELECT 1`` and that both models are loaded. The models load on first use, so the
first readiness check starts loading them in the background (at most one attempt every
``RETRY_SECONDS``): a new instance warms up before the load balancer sends it traffic. A model whose
files differ from their manifest never loads, so that instance never becomes ready.

Redis (REDIS_URL) is not checked on purpose: it holds only limits and cached numbers each instance can
do without (they fall back to the process), so a Redis outage must not take every instance out at once.

The answers name only the checks and their state: no address, no error text, no version.
"""

import logging
import threading
import time

from sqlalchemy import text

log = logging.getLogger(__name__)

RETRY_SECONDS = 30.0


class Readiness:
    def __init__(self, database, models, retry_seconds: float = RETRY_SECONDS, clock=time.monotonic):
        self.database, self.models = database, models
        self.retry_seconds, self.clock = retry_seconds, clock
        self._lock = threading.Lock()
        self._loading: threading.Thread | None = None
        self._last_attempt: float | None = None

    def database_ok(self) -> bool:
        try:
            with self.database.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True
        except Exception as exc:
            log.warning("readiness: the database does not answer (%s)", type(exc).__name__)
            return False

    def model_states(self) -> dict[str, str]:
        """``loaded``, ``loading`` or ``not loaded`` per model (``unavailable`` after a failed attempt)."""
        loading = self._loading is not None and self._loading.is_alive()
        states = {}
        for info in self.models.info():
            if info.get("loaded"):
                states[info["kind"]] = "loaded"
            elif loading:
                states[info["kind"]] = "loading"
            else:
                states[info["kind"]] = "not loaded" if info.get("available", True) else "unavailable"
        return states

    def warm(self) -> None:
        """Start loading the models in the background, unless that is running or was tried just now."""
        warm = getattr(self.models, "warm", None)
        if warm is None:
            return
        with self._lock:
            now = self.clock()
            if self._loading is not None and self._loading.is_alive():
                return
            if self._last_attempt is not None and now - self._last_attempt < self.retry_seconds:
                return
            self._last_attempt = now
            self._loading = threading.Thread(target=warm, name="readiness-warm", daemon=True)
            self._loading.start()

    def check(self) -> tuple[bool, dict]:
        database = self.database_ok()
        models = self.model_states()
        if any(state != "loaded" for state in models.values()):
            self.warm()
            models = self.model_states()
        ready = database and all(state == "loaded" for state in models.values())
        return ready, {"status": "ready" if ready else "not ready",
                       "checks": {"database": "ok" if database else "unreachable", "models": models}}
