"""Sign up, sign in, sign out, the current user, and the user's own data (export, deletion)."""

import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select

from liversira_api import audit
from liversira_api.deps import ActorDep, DbDep, SettingsDep, UserDep
from liversira_api.identity import actor_of
from liversira_api.identity.patients import new_public_ref
from liversira_api.models import Case, LabResult, MedicalHistoryEntry, PatientProfile, Prediction, User
from liversira_api.policies import ACTIVE, DOCTOR, PATIENT, SYSTEM_ADMIN
from liversira_api.policies.capabilities import capabilities, feature_flags
from liversira_api.schemas import DeleteAccountRequest, LoginRequest, MeOut, RegisterRequest, TokenOut, UserOut
from liversira_api.security import create_token, hash_password, verify_password
from liversira_api.storage import get_storage

router = APIRouter(prefix="/api/auth", tags=["auth"])
public = APIRouter(prefix="/api", tags=["auth"])

# Checked against when the e-mail is unknown, so both failures take the same time.
_DUMMY_HASH = hash_password("not-a-real-password-1")
TOO_MANY = "Too many attempts. Wait a minute and try again."


def _token(user: User, settings, remember: bool = False) -> TokenOut:
    """A token for ``user``. "Remember me" makes it last days instead of hours; signing out everywhere
    (``/logout``) still ends it at once, as it does every other token of the account."""
    minutes = settings.remember_days * 24 * 60 if remember and settings.remember_days > 0 else settings.token_minutes
    token, seconds = create_token(user.id, settings.jwt_secret, minutes, settings.jwt_algorithm,
                                  version=user.token_version)
    return TokenOut(access_token=token, expires_in=seconds, user=UserOut.model_validate(user))


def _limit(request: Request, db, route: str) -> None:
    """Rate-limit sign-in and sign-up per client address (audit F-11); refusals are audited."""
    limiter = request.app.state.auth_limiter
    host = request.client.host if request.client else "unknown"
    wait = limiter.hit(f"{route}:{host}")
    if wait is not None:
        audit.record(db, f"auth.{route}", outcome=audit.DENIED, request=request, details={"reason": "rate_limited"},
                     commit=True)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TOO_MANY, headers={"Retry-After": str(int(wait))})


ROLE_NAMES = {DOCTOR: "doctor", PATIENT: "patient", SYSTEM_ADMIN: "administrator"}


def _authenticate(request: Request, db, email: str, password: str, role: str | None = None) -> User:
    _limit(request, db, "login")
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not ok:
        # The e-mail is not stored for unknown accounts: an audit trail of typos is personal data.
        audit.record(db, "auth.login", actor=user, outcome=audit.FAILURE, request=request,
                     details={"reason": "wrong_credentials"}, commit=True)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong e-mail or password")
    if user.account_status != ACTIVE:
        audit.record(db, "auth.login", actor=user, outcome=audit.DENIED, request=request,
                     details={"reason": "account_" + user.account_status.lower()}, commit=True)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is suspended")
    if role is not None and user.primary_role != role:
        # Checked after the password, so it tells nothing to someone who does not know it.
        audit.record(db, "auth.login", actor=user, outcome=audit.DENIED, request=request,
                     details={"reason": "wrong_role", "chosen": role}, commit=True)
        actual = ROLE_NAMES.get(user.primary_role, user.primary_role.lower())
        raise HTTPException(status.HTTP_403_FORBIDDEN, {
            "code": "wrong_role", "role": user.primary_role,
            "message": f"This is a {actual} account. Choose “{actual.capitalize()}” to sign in."})
    user.last_login_at = datetime.now(timezone.utc)
    audit.record(db, "auth.login", actor=user, request=request)
    db.commit()
    return user


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED,
             responses={409: {"description": "E-mail already registered"}, 403: {"description": "Sign-up closed"},
                        429: {"description": "Too many attempts"}})
def register(body: RegisterRequest, request: Request, db: DbDep, settings: SettingsDep) -> TokenOut:
    """Create a DOCTOR (default) or PATIENT account and sign in. SYSTEM_ADMIN is provisioned out of
    band. 403 when sign-up is closed (``LIVERSIRA_REGISTRATION_OPEN``), or for a patient when the
    patient features are off (``LIVERSIRA_PHASE2_REGISTRY``). A doctor's verification starts as
    NOT_SUBMITTED; a patient gets an empty patient record that doctors can then ask to link to."""
    if not settings.registration_open:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sign-up is closed on this server. Ask the team for an account.")
    if body.role == PATIENT and not settings.phase2_registry:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Patient accounts are not enabled on this server.")
    _limit(request, db, "register")
    email = body.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this e-mail already exists")
    user = User(email=email, full_name=body.full_name, password_hash=hash_password(body.password),
                primary_role=body.role, account_status=ACTIVE, token_version=0,
                last_login_at=datetime.now(timezone.utc))
    db.add(user)
    db.flush()
    if body.role == PATIENT:
        # Demo data only while Phase 2 is gated: the record is marked synthetic (D-01, D-04).
        db.add(PatientProfile(public_ref=new_public_ref(db), user_id=user.id, display_name=body.full_name,
                              synthetic=True, created_by_user_id=user.id))
    audit.record(db, "auth.register", actor=user, target_type="user", target_id=user.id, request=request,
                 details={"role": body.role})
    db.commit()
    db.refresh(user)
    return _token(user, settings, body.remember)


@router.post("/login", response_model=TokenOut,
             responses={401: {"description": "Wrong e-mail or password"}, 403: {"description": "Account suspended"},
                        429: {"description": "Too many attempts"}})
def login(body: LoginRequest, request: Request, db: DbDep, settings: SettingsDep) -> TokenOut:
    """Sign in with e-mail and password (JSON). Send the token as ``Authorization: Bearer <token>``."""
    return _token(_authenticate(request, db, body.email, body.password, body.role), settings, body.remember)


@router.post("/token", response_model=TokenOut, include_in_schema=True)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request, db: DbDep,
          settings: SettingsDep) -> TokenOut:
    """The same sign-in as a form (``username`` = e-mail), used by the Authorize button of /docs."""
    return _token(_authenticate(request, db, form.username, form.password), settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: UserDep, request: Request, db: DbDep) -> Response:
    """Sign out everywhere: every token of this account stops working at once."""
    user.token_version += 1
    audit.record(db, "auth.logout", actor=user, target_type="user", target_id=user.id, request=request)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=MeOut)
def me(user: UserDep, actor: ActorDep, settings: SettingsDep) -> MeOut:
    """The signed-in user, role, account status, doctor verification status and capabilities."""
    return MeOut(**UserOut.model_validate(user).model_dump(), verification_status=actor.verification,
                 capabilities=capabilities(actor, settings), features=feature_flags(settings))


@public.get("/capabilities")
def get_capabilities(user: UserDep, settings: SettingsDep) -> dict:
    """The server's feature flags and what the signed-in actor may do (so the web app hard-codes no gate)."""
    actor = actor_of(user)
    return {"features": feature_flags(settings), "capabilities": capabilities(actor, settings)}


def _json(value) -> bytes:
    return json.dumps(value, indent=2, ensure_ascii=False, default=str).encode("utf-8")


@router.get("/me/export", response_class=Response,
            responses={200: {"content": {"application/zip": {}}, "description": "A zip of the user's own data"}})
def export_me(user: UserDep, request: Request, db: DbDep) -> Response:
    """Everything stored for the signed-in user, as a zip: the account, each case (its review content,
    report, inference records and image) and the legacy predictions; for a patient, the medical record
    their doctors keep (history, medicines, lab results). Only the user's own data."""
    storage = get_storage()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("account.json", _json(UserOut.model_validate(user).model_dump(mode="json")))
        for case in db.scalars(select(Case).where(Case.user_id == user.id).order_by(Case.id)):
            inferences = [{c.name: getattr(i, c.name) for c in i.__table__.columns} for i in case.inferences]
            z.writestr(f"cases/{case.id}/case.json", _json({
                "id": case.id, "created_at": case.created_at, "image_name": case.image_name,
                "image_sha256": case.image_sha256, "report_text": case.report_text, "same_exam": case.same_exam,
                "liver_confirmed": case.liver_confirmed, "data_attestation": case.data_attestation,
                "expires_at": case.expires_at, "content": case.content, "inferences": inferences}))
            image = storage.load(case)
            if image is not None:
                ext = "png" if image.media_type == "image/png" else "jpg"
                z.writestr(f"cases/{case.id}/image.{ext}", image.data)
        predictions = [{c.name: getattr(p, c.name) for c in p.__table__.columns}
                       for p in db.scalars(select(Prediction).where(Prediction.user_id == user.id))]
        z.writestr("predictions.json", _json(predictions))
        patient = db.scalar(select(PatientProfile).where(PatientProfile.user_id == user.id))
        if patient is not None:
            # A patient's own medical record (history, medicines, labs) as their doctors recorded it.
            def rows(model):
                return [{c.name: getattr(r, c.name) for c in r.__table__.columns
                         if c.name not in ("patient_id", "removed_by_user_id")}
                        for r in db.scalars(select(model).where(model.patient_id == patient.id,
                                                                model.removed_at.is_(None)).order_by(model.id))]
            z.writestr("medical_record.json", _json({"history": rows(MedicalHistoryEntry), "labs": rows(LabResult)}))
    audit.record(db, "account.export", actor=user, target_type="user", target_id=user.id, request=request,
                 commit=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="liversira-export-{stamp}.zip"',
                             "Cache-Control": "private, no-store"})


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT,
               responses={401: {"description": "Wrong password"}})
def delete_me(body: DeleteAccountRequest, user: UserDep, request: Request, db: DbDep) -> Response:
    """Delete the signed-in account with all its cases, images, reports, inference records and
    predictions. The password is asked again. This cannot be undone. The audit trail keeps the
    account's number and the deletion, not its data."""
    if not verify_password(body.password, user.password_hash):
        audit.record(db, "account.delete", actor=user, outcome=audit.FAILURE, request=request,
                     details={"reason": "wrong_password"}, commit=True)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong password")
    audit.record(db, "account.delete", actor=user, target_type="user", target_id=user.id, request=request,
                 details={"cases": len(user.cases)})
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
