"""The FastAPI application.

    uvicorn liversira_api.main:app --reload        # http://127.0.0.1:8000/docs
"""

import logging
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from brotli_asgi import BrotliMiddleware
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from liversira_api import monitoring
from liversira_api.analysis import AnalysisQueue
from liversira_api.cache import Cache, make_cache, redis_client
from liversira_api.config import Settings, get_settings
from liversira_api.db import Database
from liversira_api.latency import LatencyMiddleware, LatencyWindow
from liversira_api.tracing import setup_tracing, shutdown_tracing
from liversira_api.identity.google import SharedTickets
from liversira_api.ratelimit import make_rate_limiter
from liversira_api.readiness import Readiness
from liversira_api.routers import admin, auth, care, cases, dashboard, predictions, records, review, verification
from liversira_api.services import ModelService, Models

log = logging.getLogger(__name__)
REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
# The Hugging Face Space shows the app inside a frame on huggingface.co. connect-src allows blob: because
# the phone app's web version (/app) reads the photo it was given (a blob: URL) to upload it.
FRAME_ANCESTORS = "'self' https://huggingface.co https://*.hf.space"
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; "
       "media-src 'self' blob:; connect-src 'self' blob:; font-src 'self' data:; object-src 'none'; base-uri 'self'; "
       f"form-action 'self'; frame-ancestors {FRAME_ANCESTORS}")


def content_security_policy(asset_origin: str = "") -> str:
    """CSP, plus the origin of the web app's built files when they load from elsewhere (ASSET_BASE_URL):
    scripts, styles, fonts and images only. connect-src stays 'self': API calls never go there."""
    csp = CSP
    if asset_origin:
        for directive in ("script-src 'self'", "style-src 'self'", "img-src 'self'", "font-src 'self'"):
            csp = csp.replace(directive, f"{directive} {asset_origin}", 1)
    return csp
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")
# Response compression: Brotli when the client accepts it, gzip otherwise, for bodies of 1000 bytes and
# more. Not for bodies that are compressed already, where it would only cost CPU: case images (PNG/JPEG,
# kept byte for byte), the data export (a zip), and image and font files of the built web apps.
COMPRESS_MIN_BYTES = 1000
NOT_COMPRESSED = (r"^/api/cases/\d+/image$", r"^/api/auth/me/export$",
                  r"\.(png|jpe?g|gif|webp|avif|ico|woff2?|ttf|otf|zip|gz|br|mp4|webm)$")

DESCRIPTION = """
LiverSira AI: liver ultrasound image classification (HCC vs Hemangioma) and liver lesion
presence and count from report text, with accounts and a prediction history.

**Research prototype, not for clinical use.** Sign in with `POST /api/auth/login`, or the
Authorize button here, then send `Authorization: Bearer <token>`.
"""


def create_app(settings: Settings | None = None, models: Models | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Research-demo retention (Slice 2): delete expired cases now, then every hour.
        worker = None
        if settings.demo_retention_days > 0:
            from liversira_api.retention import RetentionWorker

            from liversira_api.audit import record_retention_delete

            worker = RetentionWorker(app.state.database, on_delete_factory=record_retention_delete)
            worker.start()
        yield
        if worker:
            worker.stop()
        app.state.analysis.shutdown()
        shutdown_tracing(app)

    docs = settings.show_docs  # off in production unless LIVERSIRA_DOCS_ENABLED (audit F-19)
    app = FastAPI(title="LiverSira AI API", version="0.1.0", description=DESCRIPTION, lifespan=lifespan,
                  docs_url="/docs" if docs else None, redoc_url="/redoc" if docs else None,
                  openapi_url="/openapi.json" if docs else None)
    app.state.settings = settings
    app.state.database = Database(settings.database_url)
    if settings.production:
        # The schema belongs to the migrations (deploy/start.sh runs them before the API starts):
        # never create tables behind their back, and refuse to run on a schema the code does not expect.
        from liversira_api.migrate import check_database_is_current

        check_database_is_current(settings.database_url)
    else:
        app.state.database.create_tables()
    # Optional (REDIS_URL): state shared by several instances behind a load balancer. Unset, or Redis not
    # answering at start: the sign-in limit, the used Google tickets and the optional cache stay per process.
    shared = redis_client(settings.redis_url) if settings.redis_url else None
    app.state.auth_limiter = make_rate_limiter(settings.auth_rate_limit_per_minute, shared)
    app.state.used_tickets = SharedTickets(shared) if shared is not None else None  # None: this process's
    app.state.models = models or ModelService(settings.ml_root, nlp_device=settings.nlp_device,
                                                 image_device=settings.image_device)

    # Innermost layer (added first): it sees each route's whole body at once, so it can keep bodies under
    # COMPRESS_MIN_BYTES as they are and set Content-Length. Outside the correlation middleware below,
    # every body would arrive as a stream and be compressed whatever its size.
    app.add_middleware(BrotliMiddleware, quality=4, minimum_size=COMPRESS_MIN_BYTES, gzip_fallback=True,
                       excluded_handlers=list(NOT_COMPRESSED))
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["Authorization", "Content-Type", "Prefer"],
                       expose_headers=["WWW-Authenticate", "Location", "Preference-Applied"])

    csp = content_security_policy(settings.asset_origin)

    @app.middleware("http")
    async def correlation_id(request: Request, call_next):
        # One ID per request, kept with the inference records and audit events it creates. A caller's
        # own X-Request-ID is reused only when it is a plain token.
        given = request.headers.get("X-Request-ID", "")
        request.state.correlation_id = given if REQUEST_ID.match(given) else str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.correlation_id
        # Security headers (audit F-10). /docs loads Swagger UI from a CDN, so it keeps its own.
        if not request.url.path.startswith(DOCS_PATHS):
            response.headers.setdefault("Content-Security-Policy", csp)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(), geolocation=()")
        if settings.production:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    # Outermost (added last): the time includes every other middleware, compression too. Route templates
    # only (``GET /api/cases/{case_id}``): no id, query, body or user in these numbers.
    app.state.latency = LatencyWindow(settings.latency_window) if settings.latency_window > 0 else None
    if app.state.latency is not None:
        app.add_middleware(LatencyMiddleware, window=app.state.latency)
    # Background case analysis (POST /api/cases with Prefer: respond-async): worker threads in this process.
    app.state.analysis = AnalysisQueue(app.state.database, settings.analysis_workers, settings.analysis_queue,
                                       app.state.latency)
    # Optional cache, off by default (LIVERSIRA_CACHE=memory or REDIS_URL): monitoring aggregates only.
    app.state.cache = (Cache() if settings.redis_url and shared is None  # Redis asked for but down: no cache
                       else make_cache(settings.cache_mode, max_items=settings.cache_max_items, client=shared))
    if app.state.cache.enabled:
        monitoring.invalidate_on_writes(app.state.database.sessions, app.state.cache)
    # Off by default (LIVERSIRA_TRACING): then the OpenTelemetry SDK is not even imported.
    setup_tracing(app, app.state.database.engine, settings)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse({"detail": "Internal server error"}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @app.get("/api/health", tags=["health"])
    def health() -> dict:
        return {"status": "ok"}

    # For a load balancer (readiness.py): liveness, and readiness (database and both models).
    app.state.readiness = Readiness(app.state.database, app.state.models)

    @app.get("/healthz", tags=["health"])
    def healthz() -> dict:
        return {"status": "ok"}

    @app.get("/readyz", tags=["health"], responses={503: {"description": "Not ready yet"}})
    def readyz() -> JSONResponse:
        ready, body = app.state.readiness.check()
        return JSONResponse(body, status_code=200 if ready else 503, headers={"Cache-Control": "no-store"})

    app.include_router(auth.router)
    app.include_router(auth.public)
    app.include_router(admin.router)
    app.include_router(verification.router)
    app.include_router(care.router)
    app.include_router(records.router)
    app.include_router(review.router)
    app.include_router(dashboard.router)
    app.include_router(cases.router)
    app.include_router(predictions.router)
    if settings.static_dir:
        serve_web_app(app, settings.static_dir, shared=bool(settings.asset_origin))
    return app


# The phone app's web version (mobile/, built by Expo) sits in this folder of the web app, so an iPhone
# can open it in Safari and add it to the home screen. Its routes fall back to its own index.html.
PHONE_APP = "app"
# Built files whose names carry a content hash: Vite's assets/, and Expo's _expo/ and assets/ under /app.
IMMUTABLE = ("assets/", f"{PHONE_APP}/_expo/", f"{PHONE_APP}/assets/")


def serve_web_app(app: FastAPI, static_dir: Path, shared: bool = False) -> None:
    """Serve the built web app (``frontend/dist``) next to the API, from the same origin.

    Files that exist are sent as they are; any other path gets ``index.html``, so the web app's own
    routes (``/cases/12``, ``/history``) work on reload. Under ``/app`` (the phone app, when it was
    built into ``app/``) the fallback is ``app/index.html``. Registered last: the API routes match first.

    ``shared`` (ASSET_BASE_URL is set): a CDN may fetch the hashed files from here and serve them to the
    web app on another origin, so they also say ``Access-Control-Allow-Origin: *`` (the browser loads
    module scripts and fonts with CORS). Only those public, hashed files; never ``index.html`` or an API.
    """
    root = static_dir.resolve()
    index = root / "index.html"
    if not index.is_file():
        raise RuntimeError(f"LIVERSIRA_STATIC_DIR has no index.html: {root} (run `npm run build` in frontend/)")
    phone_index = root / PHONE_APP / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def web_app(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
        file = (root / path).resolve()
        if path and file.is_relative_to(root) and file.is_file():
            if not path.startswith(IMMUTABLE):
                return FileResponse(file, headers={"Cache-Control": "no-cache"})
            headers = {"Cache-Control": "public, max-age=31536000, immutable"}
            if shared:
                headers["Access-Control-Allow-Origin"] = "*"
            return FileResponse(file, headers=headers)
        if (path == PHONE_APP or path.startswith(f"{PHONE_APP}/")) and phone_index.is_file():
            return FileResponse(phone_index, headers={"Cache-Control": "no-cache"})
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


def __getattr__(name: str):
    # ``uvicorn liversira_api.main:app`` builds the app on first access, so importing this
    # module (in tests, for example) does not create a database file.
    if name == "app":
        global app
        app = create_app()
        return app
    raise AttributeError(name)
