"""Patients, invitations, care links and consent (audit Slice 5, Phase 2).

Everything here is behind ``LIVERSIRA_PHASE2_REGISTRY`` (off by default: every route answers 404)
and accepts synthetic patients only: using it with real patients is PENDING_APPROVAL (decisions
D-01, D-04). A doctor reaches a patient only through an ACTIVE CareLink with consent
(``policies.patients``); a patient manages their own links and consent.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from liversira_api import audit
from liversira_api.deps import ActorDep, DbDep, SettingsDep
from liversira_api.identity.patients import (
    LinkTransitionError, aware, doctor_link, expire_if_due, find_invitation, invite, new_public_ref, now,
    record_consent, transition, with_patient_and_consents)
from liversira_api.models import CareLink, PatientProfile, User
from liversira_api.policies import ACTIVE, DOCTOR, PATIENT, forbidden, not_found, require
from liversira_api.policies.patients import (
    CARE_LINK_ACCESS, CONSENT_PURPOSES, CONSENT_VERSION, GRANTED, LINK_ACTIVE, can_invite_patient,
    consent_is_current, current_consent, has_care_access, is_own_patient_record)
from liversira_api.schemas import RegisterRequest, TokenOut
from liversira_api.security import hash_password


def phase2_enabled(settings: SettingsDep) -> None:
    if not settings.phase2_registry:
        raise not_found()


router = APIRouter(prefix="/api", tags=["patients and care links (Phase 2)"], dependencies=[Depends(phase2_enabled)])


# ---- schemas --------------------------------------------------------------------------------------

class PatientIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(..., min_length=1, max_length=120,
                              description="A synthetic name or pseudonym. Never a real patient while Phase 2 is gated.")
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    sex: Literal["female", "male", "other"] | None = None
    synthetic: bool = Field(..., description="Must be true: real patients are PENDING_APPROVAL (D-01, D-04)")

    @field_validator("display_name")
    @classmethod
    def strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name is empty")
        return value

    @field_validator("synthetic")
    @classmethod
    def only_synthetic(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("only synthetic patients are allowed until Phase 2 is approved")
        return value


class CareLinkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    created_at: datetime
    invite_expires_at: datetime | None = None
    accepted_at: datetime | None = None
    ended_at: datetime | None = None
    end_reason: str | None = None


class PatientOut(BaseModel):
    id: int
    public_ref: str
    display_name: str
    birth_year: int | None = None
    sex: str | None = None
    synthetic: bool
    has_account: bool
    consent: str | None = Field(None, description="Newest care_link_access consent: GRANTED, WITHDRAWN or none")
    access: bool = Field(..., description="Whether the doctor may open this patient's record now")
    link: CareLinkOut


class InvitationOut(BaseModel):
    patient: PatientOut
    invite_token: str = Field(..., description="Shown once. Give it to the patient; only a hash is stored.")
    invite_expires_at: datetime


class EndLinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)


class AcceptIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=8, max_length=128)
    consent: bool = Field(..., description="Must be true: the patient agrees to the inviting doctor's access")
    consent_version: str = Field(..., description=f"The consent text version shown, currently {CONSENT_VERSION}")


class ClaimIn(RegisterRequest):
    token: str = Field(..., min_length=8, max_length=128)
    consent: bool = Field(..., description="Must be true: the patient agrees to the inviting doctor's access")
    consent_version: str = Field(..., description=f"The consent text version shown, currently {CONSENT_VERSION}")


class DeclineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=8, max_length=128)


class InvitationPreview(BaseModel):
    doctor_name: str
    patient_display_name: str
    invite_expires_at: datetime
    consent_version: str


class MyCareLinkOut(CareLinkOut):
    doctor_name: str
    doctor_specialty: str | None = None
    doctor_institution: str | None = None
    doctor_verified: bool = False


class LinkByEmailIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class AnswerLinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent: bool = Field(..., description="Must be true: the patient agrees to this doctor's access")
    consent_version: str = Field(..., description=f"The consent text version shown, currently {CONSENT_VERSION}")


class MyPatientOut(BaseModel):
    public_ref: str
    display_name: str
    birth_year: int | None = None
    sex: str | None = None


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    purpose: str
    version: str
    status: str
    method: str
    created_at: datetime


class MyConsentsOut(BaseModel):
    current: dict[str, str | None]
    history: list[ConsentOut]
    version: str = CONSENT_VERSION


class ConsentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purpose: Literal["care_link_access"] = CARE_LINK_ACCESS
    status: Literal["GRANTED", "WITHDRAWN"]
    version: str = CONSENT_VERSION


# ---- doctor ---------------------------------------------------------------------------------------

def _patient_out(actor, patient: PatientProfile, link: CareLink) -> PatientOut:
    return PatientOut(id=patient.id, public_ref=patient.public_ref, display_name=patient.display_name,
                      birth_year=patient.birth_year, sex=patient.sex, synthetic=patient.synthetic,
                      has_account=patient.user_id is not None, consent=current_consent(patient),
                      access=has_care_access(actor, patient, link), link=CareLinkOut.model_validate(link))


def _require_inviter(actor) -> None:
    require(actor.is_(DOCTOR), forbidden("Only a doctor can add patients"))
    require(can_invite_patient(actor), forbidden("Your doctor verification must be approved first"))


@router.post("/patients", response_model=InvitationOut, status_code=status.HTTP_201_CREATED)
def create_patient(body: PatientIn, actor: ActorDep, request: Request, db: DbDep) -> InvitationOut:
    """A verified doctor adds a (synthetic) patient and gets a one-time invitation token (7 days)."""
    _require_inviter(actor)
    patient = PatientProfile(public_ref=new_public_ref(db), display_name=body.display_name,
                             birth_year=body.birth_year, sex=body.sex, synthetic=True,
                             created_by_user_id=actor.user_id)
    db.add(patient)
    link, token = invite(db, patient, actor.user_id)
    db.flush()
    audit.record(db, "patient.create", actor=actor, target_type="patient", target_id=patient.id, request=request,
                 details={"care_link_id": link.id, "synthetic": True})
    db.commit()
    return InvitationOut(patient=_patient_out(actor, patient, link), invite_token=token,
                         invite_expires_at=aware(link.invite_expires_at))


@router.get("/patients", response_model=list[PatientOut])
def list_patients(actor: ActorDep, db: DbDep) -> list[PatientOut]:
    """The doctor's patients: one row per patient, with the newest link and whether access is open now."""
    require(actor.is_(DOCTOR), forbidden("Only a doctor has patients"))
    links = db.scalars(select(CareLink).where(CareLink.doctor_user_id == actor.user_id)
                       .order_by(CareLink.id.desc()).options(with_patient_and_consents())).all()
    newest: dict[int, CareLink] = {}
    for link in links:
        newest.setdefault(link.patient_id, link)
    if any(expire_if_due(link) for link in newest.values()):
        db.commit()
    return [_patient_out(actor, link.patient, link) for link in newest.values()]


def accessible_patient(db, actor, patient_id: int) -> tuple[PatientProfile, CareLink]:
    """The patient and the doctor's link, or a non-disclosing 404 when access is not open now."""
    patient = db.get(PatientProfile, patient_id)
    link = doctor_link(db, actor.user_id, patient_id) if patient is not None and actor.is_(DOCTOR) else None
    require(patient is not None and has_care_access(actor, patient, link), not_found("Patient not found"))
    return patient, link


@router.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: int, actor: ActorDep, request: Request, db: DbDep) -> PatientOut:
    """One patient, only through an ACTIVE link with consent (else 404, and the refusal is audited)."""
    try:
        patient, link = accessible_patient(db, actor, patient_id)
    except HTTPException:
        audit.record(db, "patient.read", actor=actor, target_type="patient", target_id=patient_id,
                     outcome=audit.DENIED, request=request, commit=True)
        raise
    return _patient_out(actor, patient, link)


def _own_link(db, actor, link_id: int) -> CareLink:
    link = db.get(CareLink, link_id)
    require(link is not None and actor.is_(DOCTOR) and link.doctor_user_id == actor.user_id,
            not_found("Care link not found"))
    return link


def _move(db, actor, request, link: CareLink, event: str, reason: str | None = None) -> CareLink:
    expire_if_due(link)
    before = link.status
    try:
        transition(link, event, actor.user_id, reason)
    except LinkTransitionError as exc:
        db.commit()  # keep a lazy expiry
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc))
    audit.record(db, f"care_link.{event}", actor=actor, target_type="care_link", target_id=link.id, request=request,
                 details={"from": before, "to": link.status, "patient_id": link.patient_id})
    db.commit()
    return link


@router.post("/care-links/{link_id}/cancel", response_model=CareLinkOut)
def cancel_invitation(link_id: int, actor: ActorDep, request: Request, db: DbDep) -> CareLink:
    """The doctor withdraws an invitation that was not answered yet."""
    return _move(db, actor, request, _own_link(db, actor, link_id), "cancel")


@router.post("/care-links/{link_id}/end", response_model=CareLinkOut)
def end_link(link_id: int, body: EndLinkIn, actor: ActorDep, request: Request, db: DbDep) -> CareLink:
    """The doctor ends care: access stops at once."""
    return _move(db, actor, request, _own_link(db, actor, link_id), "end", body.reason)


@router.post("/patients/{patient_id}/invitation", response_model=InvitationOut)
def reinvite(patient_id: int, actor: ActorDep, request: Request, db: DbDep) -> InvitationOut:
    """A new invitation for a patient whose last link from this doctor is no longer open (declined,
    cancelled, expired, ended or revoked). The patient accepts it again, with consent."""
    _require_inviter(actor)
    patient = db.get(PatientProfile, patient_id)
    link = doctor_link(db, actor.user_id, patient_id) if patient is not None else None
    require(link is not None, not_found("Patient not found"))
    expire_if_due(link)
    if link.status in ("INVITED", LINK_ACTIVE):
        db.commit()
        raise HTTPException(status.HTTP_409_CONFLICT, f"The care link is already {link.status}")
    new, token = invite(db, patient, actor.user_id)
    db.flush()
    audit.record(db, "care_link.invite", actor=actor, target_type="care_link", target_id=new.id, request=request,
                 details={"patient_id": patient.id})
    db.commit()
    return InvitationOut(patient=_patient_out(actor, patient, new), invite_token=token,
                         invite_expires_at=aware(new.invite_expires_at))


@router.post("/patients/link", response_model=PatientOut, status_code=status.HTTP_201_CREATED,
             responses={404: {"description": "No patient account with this e-mail"},
                        409: {"description": "Already linked or invited"}})
def link_by_email(body: LinkByEmailIn, actor: ActorDep, request: Request, db: DbDep) -> PatientOut:
    """A verified doctor asks to link to a patient who already has an account, by the patient's
    e-mail. The link starts INVITED: the patient sees the request under My care and accepts it with
    consent (``/api/me/care-links/{id}/accept``) or declines it. No access before that."""
    _require_inviter(actor)
    _limit(request, db, "patient_link")  # the answer says whether a patient account exists: rate limited
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    patient = (db.scalar(select(PatientProfile).where(PatientProfile.user_id == user.id))
               if user is not None and user.primary_role == PATIENT and user.account_status == ACTIVE else None)
    if patient is None:
        audit.record(db, "care_link.request", actor=actor, outcome=audit.DENIED, request=request,
                     details={"reason": "no_patient_account"}, commit=True)
        raise not_found("No patient account uses this e-mail. Send the patient an invitation link instead.")
    link = doctor_link(db, actor.user_id, patient.id)
    if link is not None:
        expire_if_due(link)
        if link.status in ("INVITED", LINK_ACTIVE):
            db.commit()
            raise HTTPException(status.HTTP_409_CONFLICT,
                                "This patient is already linked to you" if link.status == LINK_ACTIVE
                                else "A request to this patient is already waiting for their answer")
    link, _token = invite(db, patient, actor.user_id)
    # The patient answers signed in to their own account, so no token is needed: none is kept, and none
    # can be used. The request still expires after the invitation lifetime (7 days).
    link.invite_token_hash = None
    db.flush()
    audit.record(db, "care_link.request", actor=actor, target_type="care_link", target_id=link.id, request=request,
                 details={"patient_id": patient.id})
    db.commit()
    return _patient_out(actor, patient, link)


# ---- invitations (no sign-in: the token is the credential) ----------------------------------------

def _limit(request: Request, db, route: str) -> None:
    from liversira_api.routers.auth import _limit as limit

    limit(request, db, route)


def _consent_given(body) -> None:
    if body.consent is not True or body.consent_version != CONSENT_VERSION:
        raise HTTPException(422,
                            f"Accepting needs the consent, version {CONSENT_VERSION}")


def _invitation(db, request, token: str, route: str) -> CareLink:
    link = find_invitation(db, token)
    if link is None:
        db.commit()  # keep a lazy expiry
        audit.record(db, f"care_invitation.{route}", outcome=audit.DENIED, request=request,
                     details={"reason": "unknown_or_expired"}, commit=True)
        raise not_found("This invitation is not valid. Ask your doctor for a new one.")
    return link


@router.post("/care/invitations/preview", response_model=InvitationPreview)
def preview_invitation(body: DeclineIn, request: Request, db: DbDep) -> InvitationPreview:
    """What the invitation is (the doctor's name and the consent version), before the patient answers."""
    _limit(request, db, "invitation")
    link = _invitation(db, request, body.token, "preview")
    doctor = db.get(User, link.doctor_user_id)
    return InvitationPreview(doctor_name=doctor.full_name, patient_display_name=link.patient.display_name,
                             invite_expires_at=aware(link.invite_expires_at), consent_version=CONSENT_VERSION)


@router.post("/care/invitations/claim", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def claim_invitation(body: ClaimIn, request: Request, db: DbDep, settings: SettingsDep) -> TokenOut:
    """The patient accepts: a PATIENT account is created for the invited profile, the link becomes
    ACTIVE and the consent is recorded (method ``portal``). One account per patient profile."""
    from liversira_api.routers.auth import _token

    _limit(request, db, "invitation")
    _consent_given(body)
    link = _invitation(db, request, body.token, "claim")
    patient = link.patient
    if patient.user_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This patient already has an account. Sign in to accept.")
    email = body.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this e-mail already exists")
    user = User(email=email, full_name=body.full_name, password_hash=hash_password(body.password),
                primary_role=PATIENT, account_status=ACTIVE, token_version=0, last_login_at=now())
    db.add(user)
    db.flush()
    patient.user_id = user.id
    transition(link, "accept", user.id)
    record_consent(db, patient, CARE_LINK_ACCESS, GRANTED, "portal", user.id)
    audit.record(db, "care_invitation.claim", actor=user, target_type="care_link", target_id=link.id,
                 request=request, details={"patient_id": patient.id, "consent_version": CONSENT_VERSION})
    db.commit()
    db.refresh(user)
    return _token(user, settings)


@router.post("/care/invitations/accept", response_model=CareLinkOut)
def accept_invitation(body: AcceptIn, actor: ActorDep, request: Request, db: DbDep) -> CareLink:
    """A signed-in patient accepts a new invitation to their own profile (after a revocation, say)."""
    _consent_given(body)
    patient = my_patient(db, actor)
    link = _invitation(db, request, body.token, "accept")
    require(link.patient_id == patient.id, not_found("This invitation is not valid. Ask your doctor for a new one."))
    transition(link, "accept", actor.user_id)
    if not consent_is_current(patient):
        record_consent(db, patient, CARE_LINK_ACCESS, GRANTED, "portal", actor.user_id)
    audit.record(db, "care_invitation.accept", actor=actor, target_type="care_link", target_id=link.id,
                 request=request, details={"patient_id": patient.id, "consent_version": CONSENT_VERSION})
    db.commit()
    return link


@router.post("/care/invitations/decline", status_code=status.HTTP_204_NO_CONTENT)
def decline_invitation(body: DeclineIn, request: Request, db: DbDep) -> Response:
    """The patient refuses the invitation; no account is created."""
    _limit(request, db, "invitation")
    link = _invitation(db, request, body.token, "decline")
    transition(link, "decline", None)
    audit.record(db, "care_invitation.decline", target_type="care_link", target_id=link.id, request=request,
                 details={"patient_id": link.patient_id})
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---- the patient ----------------------------------------------------------------------------------

def my_patient(db, actor) -> PatientProfile:
    require(actor.is_(PATIENT), forbidden("Only a patient's account has care links"))
    patient = db.scalar(select(PatientProfile).where(PatientProfile.user_id == actor.user_id))
    require(is_own_patient_record(actor, patient), not_found("No patient record for this account"))
    return patient


@router.get("/me/care-links", response_model=list[MyCareLinkOut])
def my_care_links(actor: ActorDep, db: DbDep) -> list[MyCareLinkOut]:
    patient = my_patient(db, actor)
    if any(expire_if_due(link) for link in patient.care_links):
        db.commit()
    # Every doctor with their profile in one query, not two per link.
    ids = {link.doctor_user_id for link in patient.care_links}
    doctors = {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids))
                                           .options(selectinload(User.doctor_profile)))} if ids else {}
    out = []
    for link in sorted(patient.care_links, key=lambda x: x.id, reverse=True):
        doctor = doctors[link.doctor_user_id]
        profile = doctor.doctor_profile
        out.append(MyCareLinkOut(**CareLinkOut.model_validate(link).model_dump(), doctor_name=doctor.full_name,
                                 doctor_specialty=profile.specialty if profile else None,
                                 doctor_institution=profile.institution if profile else None,
                                 doctor_verified=bool(profile and profile.verification_status == "APPROVED")))
    return out


@router.get("/me/patient", response_model=MyPatientOut)
def my_patient_record(actor: ActorDep, db: DbDep) -> MyPatientOut:
    """The signed-in patient's own record: the reference a doctor sees, and the minimal fields."""
    patient = my_patient(db, actor)
    return MyPatientOut(public_ref=patient.public_ref, display_name=patient.display_name,
                        birth_year=patient.birth_year, sex=patient.sex)


def _my_invited_link(db, actor, link_id: int) -> tuple[PatientProfile, CareLink]:
    patient = my_patient(db, actor)
    link = db.get(CareLink, link_id)
    require(link is not None and link.patient_id == patient.id, not_found("Care link not found"))
    return patient, link


@router.post("/me/care-links/{link_id}/accept", response_model=CareLinkOut)
def accept_link(link_id: int, body: AnswerLinkIn, actor: ActorDep, request: Request, db: DbDep) -> CareLink:
    """The patient accepts a doctor's request, with consent: the link becomes ACTIVE."""
    _consent_given(body)
    patient, link = _my_invited_link(db, actor, link_id)
    link = _move(db, actor, request, link, "accept")
    if not consent_is_current(patient):
        record_consent(db, patient, CARE_LINK_ACCESS, GRANTED, "portal", actor.user_id)
        audit.record(db, "consent.grant", actor=actor, target_type="patient", target_id=patient.id, request=request,
                     details={"purpose": CARE_LINK_ACCESS, "version": CONSENT_VERSION})
        db.commit()
    return link


@router.post("/me/care-links/{link_id}/decline", response_model=CareLinkOut)
def decline_link(link_id: int, actor: ActorDep, request: Request, db: DbDep) -> CareLink:
    """The patient declines a doctor's request: nothing is shared."""
    _patient, link = _my_invited_link(db, actor, link_id)
    return _move(db, actor, request, link, "decline")


@router.post("/me/care-links/{link_id}/revoke", response_model=CareLinkOut)
def revoke_link(link_id: int, body: EndLinkIn, actor: ActorDep, request: Request, db: DbDep) -> CareLink:
    """The patient withdraws a doctor's access: it stops at once."""
    patient = my_patient(db, actor)
    link = db.get(CareLink, link_id)
    require(link is not None and link.patient_id == patient.id, not_found("Care link not found"))
    return _move(db, actor, request, link, "revoke", body.reason)


@router.get("/me/consents", response_model=MyConsentsOut)
def my_consents(actor: ActorDep, db: DbDep) -> MyConsentsOut:
    patient = my_patient(db, actor)
    return MyConsentsOut(current={p: current_consent(patient, p) for p in CONSENT_PURPOSES},
                         history=[ConsentOut.model_validate(c) for c in patient.consents])


@router.post("/me/consents", response_model=MyConsentsOut, status_code=status.HTTP_201_CREATED)
def change_consent(body: ConsentIn, actor: ActorDep, request: Request, db: DbDep) -> MyConsentsOut:
    """Grant or withdraw a consent. A new row is added; nothing is edited. Withdrawing
    ``care_link_access`` closes every doctor's access to the record at once (links stay ACTIVE and
    reopen if the consent is granted again)."""
    patient = my_patient(db, actor)
    if body.version != CONSENT_VERSION:
        raise HTTPException(status.HTTP_409_CONFLICT, f"The current consent text is version {CONSENT_VERSION}")
    if current_consent(patient, body.purpose) == body.status and (body.status != GRANTED
                                                                     or consent_is_current(patient)):
        raise HTTPException(status.HTTP_409_CONFLICT, f"The consent is already {body.status}")
    record_consent(db, patient, body.purpose, body.status, "portal", actor.user_id)
    audit.record(db, "consent." + ("grant" if body.status == GRANTED else "withdraw"), actor=actor,
                 target_type="patient", target_id=patient.id, request=request,
                 details={"purpose": body.purpose, "version": CONSENT_VERSION})
    db.commit()
    db.refresh(patient)
    return my_consents(actor, db)

