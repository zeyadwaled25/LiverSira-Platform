"""System administration (SYSTEM_ADMIN only): account status and the audit trail (metadata only).

An admin never sees case content, images, reports or model outputs here (baseline §3.2).
Doctor verification decisions are in ``routers/verification.py``.
"""

from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from liversira_api import audit
from liversira_api.deps import ActorDep, DbDep
from liversira_api.identity import actor_of
from liversira_api.models import AuditEvent, User
from liversira_api.policies import ACTIVE, forbidden, not_found, require
from liversira_api.policies.admin import can_manage_accounts, can_view_audit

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
    rows = db.scalars(select(User).where(*where).order_by(User.id).limit(limit).offset(offset)).all()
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
