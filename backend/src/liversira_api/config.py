"""API settings, read once from environment variables (``LIVERSIRA_*``)."""

import logging
import os
import secrets
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

log = logging.getLogger(__name__)

# The LiverSira-AI checkout (git submodule ``ml/`` at the repository root): frozen model files and code.
DEFAULT_ML_ROOT = Path(__file__).resolve().parents[3] / "ml"


def _list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def asset_origin(value: str | None) -> str:
    """The origin (``https://cdn.example.com``) of ASSET_BASE_URL, the address the web app's built files
    were built to load from (frontend/assetBase.ts); "" when unset."""
    text = (value or "").strip()
    if not text:
        return ""
    parts = urlsplit(text)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.query or parts.fragment \
            or parts.username or parts.password:
        raise ValueError("ASSET_BASE_URL must be an http(s) URL with no query, fragment or credentials")
    return f"{parts.scheme}://{parts.netloc}".lower()


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    database_url: str = "sqlite:///./liversira.db"
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    token_minutes: int = 60 * 12
    # "Remember me" on a sign-in: the token lasts this many days instead (0 turns it off).
    remember_days: int = 30
    cors_origins: list[str] = field(default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"])
    max_upload_mb: float = 10.0
    max_report_chars: int = 20_000
    nlp_device: str | None = None
    image_device: str | None = None
    ml_root: Path = DEFAULT_ML_ROOT
    # The built web app (``frontend/dist``). When set, the API also serves it, so both run on one origin.
    static_dir: Path | None = None
    # ── feature flags and limits added by the audit plan's slices (all default to the safe side) ──
    # Slice 1: the old /api/predictions write endpoints skip the image checks (audit F-03). Off: 410.
    legacy_predictions_enabled: bool = False
    # Slice 2: research-demo cases are deleted this many days after they were made (0: kept).
    demo_retention_days: int = 0
    # Slice 2 (decision N-03): whether anyone may create an account.
    registration_open: bool = True
    # Slice 3: /docs and /openapi.json. None: on in development, off in production (F-19).
    docs_enabled: bool | None = None
    # Slice 3: sign-in and sign-up attempts per client address per minute (F-11). 0: no limit.
    auth_rate_limit_per_minute: int = 10
    # Slice 4 (decision D-07): a changed licence or specialty sends an approved doctor back to review.
    reverify_on_credential_change: bool = True
    # Slices 5-6: patients, consent, CareLink and patient reports. Phase 2, PENDING_APPROVAL: test data
    # only. None: decided by the environment, on in development and OFF in production (and anything
    # else) until the approvals are in. A demo turns it on explicitly with LIVERSIRA_PHASE2_REGISTRY=true.
    # Off: those endpoints answer 404 and the web app hides them.
    phase2_registry: bool | None = None
    # Google sign-in (OAuth 2.0 / OpenID Connect, authorization code flow on the server). Both set: on.
    google_client_id: str = ""
    google_client_secret: str = ""
    # The address users reach the server at (https://...), for the Google redirect URI. Empty: read from
    # each request (uvicorn's --proxy-headers gives the right scheme and host behind the Space's proxy).
    public_url: str = ""
    # Where a Google sign-in may return besides this server and the CORS origins: the phone app's scheme.
    # ``exp://`` (Expo Go) is added outside production.
    google_return_schemes: list[str] = field(default_factory=lambda: ["liversira"])
    # Response times per route for the admin's monitoring page (latency.py): the newest N per route, in
    # this process's memory. 0 turns the timing off.
    latency_window: int = 1000
    # OpenTelemetry tracing (tracing.py), off by default. The OTLP endpoint and headers come from the
    # standard OTEL_EXPORTER_OTLP_* variables.
    tracing_enabled: bool = False
    tracing_exporter: str = "otlp"  # otlp or console
    tracing_sample_ratio: float = 0.1
    # Background case analysis (analysis.py): worker threads, uploads that may wait, and when a job
    # still pending is given up (its process restarted).
    analysis_workers: int = 1
    analysis_queue: int = 8
    analysis_timeout_seconds: int = 600
    # Optional cache (cache.py), off by default: "memory" (this process) or REDIS_URL (shared). Only data
    # with nothing about a patient or a user (the admin's monitoring aggregates).
    cache_mode: str = "off"
    redis_url: str = ""
    cache_ttl_seconds: float = 60.0
    cache_max_items: int = 256
    # Optional (ASSET_BASE_URL): the origin the web app's hashed files load from, such as a CDN. The same
    # value the web app was built with; it is added to the Content-Security-Policy. "" (default): this app.
    asset_origin: str = ""

    def __post_init__(self) -> None:
        if self.phase2_registry is None:
            object.__setattr__(self, "phase2_registry", self.environment == "development")

    @property
    def production(self) -> bool:
        return self.environment == "production"

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def show_docs(self) -> bool:
        return (not self.production) if self.docs_enabled is None else self.docs_enabled


def load_settings(env: dict[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env
    environment = env.get("LIVERSIRA_ENV", "development")
    secret = env.get("LIVERSIRA_JWT_SECRET", "")
    if not secret:
        if environment == "production":
            raise RuntimeError("LIVERSIRA_JWT_SECRET must be set when LIVERSIRA_ENV=production")
        secret = secrets.token_urlsafe(32)
        log.warning("LIVERSIRA_JWT_SECRET is not set: using a random secret, so logins end when the server restarts")
    elif environment == "production" and len(secret) < 32:
        raise RuntimeError("LIVERSIRA_JWT_SECRET must be at least 32 characters in production")
    defaults = Settings()
    return Settings(
        environment=environment,
        database_url=env.get("LIVERSIRA_DATABASE_URL", defaults.database_url),
        jwt_secret=secret,
        token_minutes=int(env.get("LIVERSIRA_TOKEN_MINUTES", defaults.token_minutes)),
        remember_days=int(env.get("LIVERSIRA_REMEMBER_DAYS", defaults.remember_days)),
        cors_origins=_list(env["LIVERSIRA_CORS_ORIGINS"]) if "LIVERSIRA_CORS_ORIGINS" in env else defaults.cors_origins,
        max_upload_mb=float(env.get("LIVERSIRA_MAX_UPLOAD_MB", defaults.max_upload_mb)),
        max_report_chars=int(env.get("LIVERSIRA_MAX_REPORT_CHARS", defaults.max_report_chars)),
        nlp_device=env.get("LIVERSIRA_NLP_DEVICE") or None,
        image_device=env.get("LIVERSIRA_IMAGE_DEVICE") or None,
        ml_root=Path(env.get("LIVERSIRA_ML_ROOT", DEFAULT_ML_ROOT)),
        static_dir=Path(env["LIVERSIRA_STATIC_DIR"]) if env.get("LIVERSIRA_STATIC_DIR") else None,
        legacy_predictions_enabled=_bool(env.get("LIVERSIRA_LEGACY_PREDICTIONS_ENABLED"), False),
        demo_retention_days=int(env.get("LIVERSIRA_DEMO_RETENTION_DAYS") or 0),
        registration_open=_bool(env.get("LIVERSIRA_REGISTRATION_OPEN"), True),
        docs_enabled=_bool(env["LIVERSIRA_DOCS_ENABLED"], False) if env.get("LIVERSIRA_DOCS_ENABLED") else None,
        auth_rate_limit_per_minute=int(env.get("LIVERSIRA_AUTH_RATE_LIMIT_PER_MINUTE") or
                                       defaults.auth_rate_limit_per_minute),
        reverify_on_credential_change=_bool(env.get("LIVERSIRA_REVERIFY_ON_CREDENTIAL_CHANGE"), True),
        phase2_registry=_bool(env["LIVERSIRA_PHASE2_REGISTRY"], False) if env.get("LIVERSIRA_PHASE2_REGISTRY")
        else None,
        google_client_id=env.get("LIVERSIRA_GOOGLE_CLIENT_ID", "").strip(),
        google_client_secret=env.get("LIVERSIRA_GOOGLE_CLIENT_SECRET", "").strip(),
        public_url=env.get("LIVERSIRA_PUBLIC_URL", "").strip().rstrip("/"),
        google_return_schemes=_list(env["LIVERSIRA_GOOGLE_RETURN_SCHEMES"]) if env.get("LIVERSIRA_GOOGLE_RETURN_SCHEMES")
        else defaults.google_return_schemes,
        latency_window=int(env.get("LIVERSIRA_LATENCY_WINDOW") or defaults.latency_window),
        tracing_enabled=_bool(env.get("LIVERSIRA_TRACING"), False),
        tracing_exporter=(env.get("LIVERSIRA_TRACING_EXPORTER") or defaults.tracing_exporter).strip().lower(),
        tracing_sample_ratio=min(max(float(env.get("LIVERSIRA_TRACING_SAMPLE_RATIO") or
                                           defaults.tracing_sample_ratio), 0.0), 1.0),
        analysis_workers=int(env.get("LIVERSIRA_ANALYSIS_WORKERS") or defaults.analysis_workers),
        analysis_queue=int(env.get("LIVERSIRA_ANALYSIS_QUEUE") or defaults.analysis_queue),
        analysis_timeout_seconds=int(env.get("LIVERSIRA_ANALYSIS_TIMEOUT_SECONDS") or
                                     defaults.analysis_timeout_seconds),
        cache_mode=(env.get("LIVERSIRA_CACHE") or defaults.cache_mode).strip().lower(),
        redis_url=(env.get("REDIS_URL") or "").strip(),
        cache_ttl_seconds=float(env.get("LIVERSIRA_CACHE_TTL_SECONDS") or defaults.cache_ttl_seconds),
        cache_max_items=int(env.get("LIVERSIRA_CACHE_MAX_ITEMS") or defaults.cache_max_items),
        asset_origin=asset_origin(env.get("ASSET_BASE_URL")),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings()
