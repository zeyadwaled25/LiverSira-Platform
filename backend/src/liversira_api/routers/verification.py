"""Doctor profile and verification (Slice 4): the doctor's own application, and the admin queue.

Building and testing this needs only synthetic data. Verifying real doctors is PENDING_APPROVAL
until a named verifier is agreed (decision D-02).
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload, selectinload

from liversira_api import audit
from liversira_api.deps import ActorDep, DbDep, SettingsDep
from liversira_api.identity.doctor import TransitionError, transition, update_details
from liversira_api.models import DoctorProfile, User
from liversira_api.policies import DOCTOR, NOT_SUBMITTED, forbidden, not_found, require
from liversira_api.policies.admin import can_decide_verification

router = APIRouter(prefix="/api", tags=["doctor verification"])


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    license_number: str = Field(..., min_length=3, max_length=64, description="Medical licence or syndicate number")
    license_authority: str = Field(..., min_length=2, max_length=120,
                                   description="Who issued it, e.g. the Egyptian Medical Syndicate")
    specialty: str = Field(..., min_length=2, max_length=120)
    institution: str | None = Field(default=None, max_length=200)
    country: str = Field(default="EG", min_length=2, max_length=2)

    @field_validator("license_number", "license_authority", "specialty", "institution")
    @classmethod
    def strip(cls, value: str | None) -> str | None:
        return value.strip() if isinstance(value, str) else value


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: str
    to_status: str
    event: str
    actor_user_id: int | None
    reason: str | None
    created_at: datetime


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    license_number: str | None = None
    license_authority: str | None = None
    specialty: str | None = None
    institution: str | None = None
    country: str | None = None
    verification_status: str = NOT_SUBMITTED
    submitted_at: datetime | None = None
    decided_at: datetime | None = None
    history: list[HistoryOut] = Field(default_factory=list)


class QueueItem(ProfileOut):
    full_name: str
    email: str


class QueuePage(BaseModel):
    items: list[QueueItem]
    total: int


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject", "revoke"]
    reason: str = Field(..., min_length=3, max_length=1000, description="Always recorded with the decision")


def _doctor_only(actor) -> None:
    require(actor.is_(DOCTOR), forbidden("Only a doctor's account has a professional profile"))


def _profile_out(user: User) -> ProfileOut:
    if user.doctor_profile is None:
        return ProfileOut(user_id=user.id)
    return ProfileOut.model_validate(user.doctor_profile)


@router.get("/doctor/profile", response_model=ProfileOut)
def get_profile(actor: ActorDep, db: DbDep) -> ProfileOut:
    """The signed-in doctor's profile and verification history (NOT_SUBMITTED when there is none)."""
    _doctor_only(actor)
    return _profile_out(db.get(User, actor.user_id))


@router.put("/doctor/profile", response_model=ProfileOut)
def put_profile(body: ProfileIn, actor: ActorDep, request: Request, db: DbDep, settings: SettingsDep) -> ProfileOut:
    """Create or update the profile. An approved doctor who changes licence or specialty goes back to
    PENDING (``LIVERSIRA_REVERIFY_ON_CREDENTIAL_CHANGE``, decision D-07)."""
    _doctor_only(actor)
    user = db.get(User, actor.user_id)
    details = body.model_dump()
    if user.doctor_profile is None:
        user.doctor_profile = DoctorProfile(**details)
        reopened = False
    else:
        reopened = update_details(user.doctor_profile, details, actor.user_id, settings.reverify_on_credential_change)
    audit.record(db, "doctor.profile_update", actor=actor, target_type="user", target_id=user.id, request=request,
                 details={"reverification": reopened})
    db.commit()
    return _profile_out(user)


@router.post("/doctor/profile/submit", response_model=ProfileOut)
def submit_profile(actor: ActorDep, request: Request, db: DbDep) -> ProfileOut:
    """Ask for verification (NOT_SUBMITTED, REJECTED or REVOKED -> PENDING)."""
    _doctor_only(actor)
    user = db.get(User, actor.user_id)
    if user.doctor_profile is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Fill in the profile first")
    try:
        transition(user.doctor_profile, "submit", actor.user_id)
    except TransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    audit.record(db, "doctor.verification_submit", actor=actor, target_type="user", target_id=user.id,
                 request=request)
    db.commit()
    return _profile_out(user)


@router.get("/admin/verifications", response_model=QueuePage, tags=["admin"])
def list_verifications(actor: ActorDep, db: DbDep,
                       status_: Annotated[str | None, Query(alias="status")] = "PENDING",
                       limit: Annotated[int, Query(ge=1, le=100)] = 50,
                       offset: Annotated[int, Query(ge=0)] = 0) -> QueuePage:
    """SYSTEM_ADMIN: doctor profiles, by status (PENDING first in, first out)."""
    require(can_decide_verification(actor), forbidden("Only a system administrator can review doctors"))
    where = [DoctorProfile.verification_status == status_] if status_ else []
    total = db.scalar(select(func.count()).select_from(DoctorProfile).where(*where))
    rows = db.scalars(select(DoctorProfile).where(*where)
                      .order_by(DoctorProfile.submitted_at.asc(), DoctorProfile.id).limit(limit).offset(offset)
                      .options(joinedload(DoctorProfile.user), selectinload(DoctorProfile.history))).all()
    items = [QueueItem(**ProfileOut.model_validate(p).model_dump(), full_name=p.user.full_name, email=p.user.email)
             for p in rows]
    return QueuePage(items=items, total=total)


@router.post("/admin/verifications/{user_id}/decision", response_model=ProfileOut, tags=["admin"])
def decide(user_id: int, body: Decision, actor: ActorDep, request: Request, db: DbDep) -> ProfileOut:
    """SYSTEM_ADMIN: approve or reject a PENDING doctor, or revoke an APPROVED one, with a reason."""
    require(can_decide_verification(actor), forbidden("Only a system administrator can review doctors"))
    if user_id == actor.user_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot decide about your own account")
    user = db.get(User, user_id)
    require(user is not None and user.doctor_profile is not None, not_found("Doctor profile not found"))
    try:
        before = user.doctor_profile.verification_status
        after = transition(user.doctor_profile, body.decision, actor.user_id, body.reason)
    except TransitionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    audit.record(db, f"doctor.verification_{body.decision}", actor=actor, target_type="user", target_id=user_id,
                 request=request, details={"from": before, "to": after})
    db.commit()
    return _profile_out(user)
