"""System administration (SYSTEM_ADMIN only): account status, the audit trail (metadata only) and
model monitoring (aggregates only).

An admin never sees case content, images, reports or a single model output here (baseline §3.2):
the monitoring page counts outputs, it does not show one.
Doctor verification decisions are in ``routers/verification.py``.
"""

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from liversira_api import audit, monitoring
from liversira_api.ai import registry
from liversira_api.cache import Cache
from liversira_api.cases import REVIEW_PRIORITIES
from liversira_api.deps import ActorDep, DbDep, SettingsDep
from liversira_api.identity import actor_of
from liversira_api.models import AIInference, AuditEvent, Case, User
from liversira_api.policies import ACTIVE, forbidden, not_found, require
from liversira_api.policies.admin import can_manage_accounts, can_view_audit, can_view_monitoring

router = APIRouter(prefix="/api/admin", tags=["admin"])
ADMINS_ONLY = "Only a system administrator can do this"


class AccountOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    account_status: str
    verification_status: str
    created_at: datetime
    last_login_at: datetime | None


class AccountPage(BaseModel):
    items: list[AccountOut]
    total: int


class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ACTIVE", "SUSPENDED", "DISABLED"]
    reason: str = Field(..., min_length=3, max_length=500)


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    occurred_at: datetime
    actor_user_id: int | None
    actor_role: str | None
    action: str
    target_type: str | None
    target_id: str | None
    outcome: str
    correlation_id: str | None
    details: dict[str, Any] | None


class AuditPage(BaseModel):
    items: list[AuditOut]
    total: int


def account_out(user: User) -> AccountOut:
    return AccountOut(id=user.id, email=user.email, full_name=user.full_name, role=user.primary_role,
                      account_status=user.account_status, verification_status=actor_of(user).verification,
                      created_at=user.created_at, last_login_at=user.last_login_at)


@router.get("/users", response_model=AccountPage)
def list_users(actor: ActorDep, db: DbDep,
               q: Annotated[str | None, Query(max_length=120, description="E-mail or name")] = None,
               role: str | None = None, account_status: str | None = None,
               limit: Annotated[int, Query(ge=1, le=100)] = 50,
               offset: Annotated[int, Query(ge=0)] = 0) -> AccountPage:
    require(can_manage_accounts(actor), forbidden(ADMINS_ONLY))
    where = []
    if q:
        pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        where.append(func.lower(User.email).like(pattern.lower(), escape="\\") |
                     func.lower(User.full_name).like(pattern.lower(), escape="\\"))
    if role:
        where.append(User.primary_role == role)
    if account_status:
        where.append(User.account_status == account_status)
    total = db.scalar(select(func.count()).select_from(User).where(*where))
    rows = db.scalars(select(User).where(*where).order_by(User.id).limit(limit).offset(offset)
                      .options(selectinload(User.doctor_profile))).all()
    return AccountPage(items=[account_out(u) for u in rows], total=total)


@router.post("/users/{user_id}/status", response_model=AccountOut)
def set_status(user_id: int, body: StatusChange, actor: ActorDep, request: Request, db: DbDep) -> AccountOut:
    """Suspend, disable or reactivate an account, with a reason. Suspending ends its sessions at once."""
    require(can_manage_accounts(actor), forbidden(ADMINS_ONLY))
    if user_id == actor.user_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot change your own account status")
    user = db.get(User, user_id)
    require(user is not None, not_found("Account not found"))
    before = user.account_status
    user.account_status = body.status
    if body.status != ACTIVE:
        user.token_version += 1
    audit.record(db, "admin.account_status", actor=actor, target_type="user", target_id=user.id, request=request,
                 details={"from": before, "to": body.status, "reason": body.reason})
    db.commit()
    return account_out(user)


@router.get("/audit", response_model=AuditPage)
def list_audit(actor: ActorDep, db: DbDep, action: str | None = None, actor_user_id: int | None = None,
               target_type: str | None = None, target_id: str | None = None,
               limit: Annotated[int, Query(ge=1, le=200)] = 50,
               offset: Annotated[int, Query(ge=0)] = 0) -> AuditPage:
    """The audit trail, newest first: who did what to which record, and the outcome. No medical content."""
    require(can_view_audit(actor), forbidden(ADMINS_ONLY))
    where = []
    if action:
        where.append(AuditEvent.action == action)
    if actor_user_id is not None:
        where.append(AuditEvent.actor_user_id == actor_user_id)
    if target_type:
        where.append(AuditEvent.target_type == target_type)
    if target_id:
        where.append(AuditEvent.target_id == target_id)
    total = db.scalar(select(func.count()).select_from(AuditEvent).where(*where))
    rows = db.scalars(select(AuditEvent).where(*where).order_by(AuditEvent.id.desc()).limit(limit)
                      .offset(offset)).all()
    return AuditPage(items=rows, total=total)


# ── model monitoring ───────────────────────────────────────────

BASELINE_NOTE = ("Validation, 1,389 CT reports. P1 was trained on them, so the baseline's presence numbers are "
                 "optimistic. No report in it is an ultrasound report.")


class MeasureOut(BaseModel):
    measure: str
    count: int
    rate: float | None
    baseline_count: int | None
    baseline_rate: float | None
    watch: bool = Field(..., description="One of the measures the NLP model card says to watch first")
    must_be_zero: bool


class BaselineOut(BaseModel):
    reports: int
    source: str
    note: str
    versions: dict[str, int]


class NlpMonitoringOut(BaseModel):
    reports: int = Field(..., description="Report pipeline runs that gave a record")
    failed: int = Field(..., description="Runs where the report model could not run")
    measures: list[MeasureOut]
    versions: dict[str, int] = Field(..., description="Records per pipeline version line; more than one is a warning")
    model_versions: dict[str, int]
    baseline: BaselineOut | None


class LiverFilterOut(BaseModel):
    reports: int
    measured: int
    not_measured: int = Field(..., description="Saved before the Platform stored the filter's counts")
    empty_output: int = Field(..., description="The filter found no liver text in a non-empty report")
    dropped_any: int = Field(..., description="The filter dropped at least one sentence")
    dropped_lesion_sentence: int = Field(..., description="A dropped sentence names a lesion and no organ other "
                                                          "than the liver: a possible loss (Amendment 10, 4.1)")
    kept_share_median: float | None
    kept_share_under_half: int


class CvMonitoringOut(BaseModel):
    images: int
    statuses: dict[str, int]
    decisions: dict[str, int]
    versions: dict[str, int]


class RouteLatencyOut(BaseModel):
    route: str = Field(..., description="Method and route template, e.g. GET /api/cases/{case_id}; never a real id")
    count: int = Field(..., description="Requests since this process started")
    window: int = Field(..., description="How many of the newest requests the percentiles cover")
    errors: int = Field(..., description="Answers with a 5xx status since this process started")
    p50_ms: float
    p95_ms: float
    p99_ms: float
    max_ms: float


class LatencyOut(BaseModel):
    since: datetime = Field(..., description="When this process started counting (a restart starts again)")
    window: int = Field(..., description="The newest N requests per route are kept")
    routes: list[RouteLatencyOut] = Field(..., description="Slowest p95 first")


class MonitoringOut(BaseModel):
    generated_at: datetime
    days: int | None = Field(..., description="The window: the last N days, or null for everything stored")
    nlp: NlpMonitoringOut
    liver_filter: LiverFilterOut
    cv: CvMonitoringOut
    review_order: dict[str, int] = Field(..., description="Cases by review priority: critical, review, c3_count, none")
    latency: LatencyOut | None = Field(None, description="Response times per route in this process (not limited by "
                                                         "days); null when LIVERSIRA_LATENCY_WINDOW=0")


@router.get("/monitoring", response_model=MonitoringOut)
def model_monitoring(actor: ActorDep, db: DbDep, settings: SettingsDep, request: Request,
                     days: Annotated[int | None, Query(ge=1, le=3660, description="Only the last N days")] = None
                     ) -> MonitoringOut:
    """How the two models behave on this Platform: counts and rates over the stored inference records,
    beside the AI's Validation baseline (``monitor_validation.json``). Aggregates only: no report text,
    no image, no case, patient or user id."""
    require(can_view_monitoring(actor), forbidden(ADMINS_ONLY))
    # Aggregates only, the same for every admin: the optional cache may keep them (LIVERSIRA_CACHE or
    # REDIS_URL); a new case or model run makes them stale (monitoring.invalidate_on_writes). Response
    # times are per process and always live.
    cache = getattr(request.app.state, "cache", None)
    if cache is None:  # an app built without one (an empty MemoryCache is falsy: test for None)
        cache = Cache()
    data = cache.get_or_compute(monitoring.NAMESPACE, f"days={days}", settings.cache_ttl_seconds,
                                lambda: _monitoring(db, settings, days).model_dump(mode="json"))
    return MonitoringOut.model_validate({**data, "latency": _latency(request)})


def _monitoring(db, settings, days: int | None) -> MonitoringOut:
    now = datetime.now(timezone.utc)
    where = [AIInference.created_at >= now - timedelta(days=days)] if days else []
    rows = db.execute(select(AIInference.kind, AIInference.status, AIInference.output, AIInference.model_version,
                             AIInference.upstream_preprocessing).where(*where)).all()
    nlp_rows = [r for r in rows if r.kind == "nlp"]
    records = [r for r in nlp_rows if r.status == "succeeded" and r.output]
    summary = monitoring.nlp_summary(r.output for r in records)
    baseline = registry.nlp_monitor_baseline(settings.ml_root)
    nlp = NlpMonitoringOut(
        reports=summary["reports"], failed=sum(r.status == "failed" for r in nlp_rows),
        measures=monitoring.measures(summary, baseline), versions=summary["versions"],
        model_versions=dict(Counter(r.model_version or "unknown" for r in records)),
        baseline=BaselineOut(reports=baseline["reports"], source=registry.NLP_MONITOR_BASELINE.as_posix(),
                             note=BASELINE_NOTE, versions=baseline.get("versions") or {}) if baseline else None)
    filter_runs = [((r.upstream_preprocessing or {}).get("liver_text_filter") or {}).get("run") for r in records]

    case_where = [Case.created_at >= now - timedelta(days=days)] if days else []
    priorities = dict(db.execute(select(Case.review_priority, func.count()).where(*case_where)
                                 .group_by(Case.review_priority)).all())
    review_order = {name: priorities.get(p, 0) for p, name in REVIEW_PRIORITIES.items()}
    review_order["none"] = priorities.get(None, 0)
    return MonitoringOut(
        generated_at=now, days=days, nlp=nlp, liver_filter=monitoring.liver_filter_summary(filter_runs),
        cv=monitoring.cv_summary((r.status, r.output, r.model_version) for r in rows if r.kind == "cv"),
        review_order=review_order)


def _latency(request: Request) -> LatencyOut | None:
    window = getattr(request.app.state, "latency", None)
    if window is None:
        return None
    return LatencyOut(since=window.started_at, window=window.window, routes=window.snapshot())
