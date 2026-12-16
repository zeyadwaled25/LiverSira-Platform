"""Sign up, sign in (password or Google), sign out, the current user, the password, and the user's own
data (export, deletion)."""

import io
import json
import zipfile
import secrets
import urllib.parse
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from liversira_api import audit
from liversira_api.deps import ActorDep, DbDep, SettingsDep, UserDep
from liversira_api.identity import actor_of
from liversira_api.identity import google
from liversira_api.identity.patients import new_public_ref
from liversira_api.models import AnalysisJob, Case, LabResult, MedicalHistoryEntry, PatientProfile, Prediction, User
from liversira_api.policies import ACTIVE, DOCTOR, PATIENT, SYSTEM_ADMIN
from liversira_api.policies.capabilities import capabilities, feature_flags
from liversira_api.schemas import (AuthConfigOut, DeleteAccountRequest, GoogleExchangeRequest, LoginRequest, MeOut,
                                   PasswordChangeRequest, RegisterRequest, TokenOut, UserOut)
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


def _limit(request: Request, db, route: str, account: str | None = None) -> None:
    """Rate-limit sign-in and sign-up per client address (audit F-11) and, with ``account``, per e-mail
    too, so guesses spread over many addresses still stop; refusals are audited."""
    limiter = request.app.state.auth_limiter
    host = request.client.host if request.client else "unknown"
    wait = limiter.hit(f"{route}:{host}")
    if wait is None and account:
        wait = limiter.hit(f"{route}-account:{account.lower()}")
    if wait is not None:
        audit.record(db, f"auth.{route}", outcome=audit.DENIED, request=request, details={"reason": "rate_limited"},
                     commit=True)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TOO_MANY, headers={"Retry-After": str(int(wait))})


ROLE_NAMES = {DOCTOR: "doctor", PATIENT: "patient", SYSTEM_ADMIN: "administrator"}


def _authenticate(request: Request, db, email: str, password: str, role: str | None = None) -> User:
    _limit(request, db, "login", email)
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is not None and not user.has_password:
        # Made with Google and no password set: say so, instead of a "wrong password" that cannot be right.
        verify_password(password, _DUMMY_HASH)
        audit.record(db, "auth.login", actor=user, outcome=audit.FAILURE, request=request,
                     details={"reason": "no_password"}, commit=True)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, {
            "code": "use_google", "message": "This account signs in with Google. Choose “Continue with Google”."})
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
    user = _new_account(db, request, email=email, full_name=body.full_name,
                        password_hash=hash_password(body.password), role=body.role)
    db.commit()
    db.refresh(user)
    return _token(user, settings, body.remember)


def _new_account(db, request: Request, *, email: str, full_name: str, password_hash: str, role: str,
                 google_sub: str | None = None) -> User:
    """A new DOCTOR or PATIENT account (not committed). A patient gets an empty patient record."""
    user = User(email=email, full_name=full_name, password_hash=password_hash, google_sub=google_sub,
                primary_role=role, account_status=ACTIVE, token_version=0, last_login_at=datetime.now(timezone.utc))
    db.add(user)
    db.flush()
    if role == PATIENT:
        # Demo data only while Phase 2 is gated: the record is marked synthetic (D-01, D-04).
        db.add(PatientProfile(public_ref=new_public_ref(db), user_id=user.id, display_name=full_name,
                              synthetic=True, created_by_user_id=user.id))
    audit.record(db, "auth.register", actor=user, target_type="user", target_id=user.id, request=request,
                 details={"role": role, "method": "google" if google_sub else "password"})
    return user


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


@router.get("/config", response_model=AuthConfigOut)
def auth_config(settings: SettingsDep) -> AuthConfigOut:
    """What the sign-in screens may offer on this server (no sign-in needed)."""
    return AuthConfigOut(google=settings.google_enabled, registration_open=settings.registration_open,
                         patient_signup=settings.registration_open and bool(settings.phase2_registry),
                         remember_days=settings.remember_days)


@router.post("/password", response_model=TokenOut,
             responses={401: {"description": "Wrong current password"}, 429: {"description": "Too many attempts"}})
def change_password(body: PasswordChangeRequest, user: UserDep, request: Request, db: DbDep,
                    settings: SettingsDep) -> TokenOut:
    """Change the password, or set one on an account made with Google. Every other session of the
    account ends; the answer is a new token for this one."""
    _limit(request, db, "password", user.email)
    if user.has_password and not (body.current_password and verify_password(body.current_password,
                                                                              user.password_hash)):
        audit.record(db, "account.password", actor=user, outcome=audit.FAILURE, request=request,
                     details={"reason": "wrong_password"}, commit=True)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong current password")
    first = not user.has_password
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    audit.record(db, "account.password", actor=user, target_type="user", target_id=user.id, request=request,
                 details={"first_password": first})
    db.commit()
    db.refresh(user)
    return _token(user, settings, body.remember)


# ── Google sign-in (see identity/google.py for the whole flow) ──────────────────────────────────────

GOOGLE_PATH = "/api/auth/google"


def _origin(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower()


def _server_url(request: Request, settings) -> str:
    return settings.public_url or str(request.base_url).rstrip("/")


def _redirect_uri(request: Request, settings) -> str:
    return f"{_server_url(request, settings)}{GOOGLE_PATH}/callback"


def _safe_return(return_to: str, request: Request, settings) -> str | None:
    """``return_to`` as an absolute address when the sign-in may go back there, else None: a path on
    this server, a web app origin allowed by CORS, or the phone app's own scheme."""
    if return_to.startswith("/") and not return_to.startswith("//") and "\\" not in return_to:
        return _server_url(request, settings) + return_to
    parts = urllib.parse.urlsplit(return_to)
    if parts.scheme in ("http", "https"):
        allowed = {_origin(o) for o in settings.cors_origins} | {_origin(_server_url(request, settings))}
        return return_to if parts.netloc and _origin(return_to) in allowed else None
    schemes = set(settings.google_return_schemes) | (set() if settings.production else {"exp", "exps"})
    return return_to if parts.scheme in schemes else None


def _back(return_to: str, **params) -> RedirectResponse:
    """Send the browser back to the app. A web page gets the answer after ``#`` (never sent to a server
    or kept in its logs); the phone app's link gets it as a query."""
    values = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
    if urllib.parse.urlsplit(return_to).scheme in ("http", "https"):
        url = f"{return_to.split('#')[0]}#{values}"
    else:
        url = f"{return_to}{'&' if '?' in return_to else '?'}{values}"
    response = RedirectResponse(url, status_code=status.HTTP_302_FOUND,
                                headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    response.delete_cookie(google.STATE_COOKIE, path=GOOGLE_PATH)
    return response


@router.get("/google/start", response_class=RedirectResponse, status_code=status.HTTP_302_FOUND,
            responses={400: {"description": "return_to is not an address of this app"}})
def google_start(request: Request, db: DbDep, settings: SettingsDep,
                 return_to: Annotated[str, Query(max_length=2048, description="Where to come back")],
                 challenge: Annotated[str, Query(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]+$",
                                                 description="base64url SHA-256 of the app's verifier")],
                 role: Literal["DOCTOR", "PATIENT"] = "DOCTOR", remember: bool = False) -> RedirectResponse:
    """Open in a browser to sign in or sign up with Google. ``role``: the account type of the screen,
    used for a new account and checked for an existing one. Comes back to ``return_to`` with
    ``ticket`` (trade it at ``/exchange``) or ``error``."""
    target = _safe_return(return_to, request, settings)
    if target is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "return_to is not an address of this app")
    if not settings.google_enabled:
        return _back(target, error="google_off")
    _limit(request, db, "google")
    state, nonce, cookie = google.make_state(settings.jwt_secret, role=role, remember=remember, return_to=target,
                                             challenge=challenge)
    response = RedirectResponse(google.authorize_url(settings.google_client_id, _redirect_uri(request, settings),
                                                     state, nonce),
                                status_code=status.HTTP_302_FOUND, headers={"Cache-Control": "no-store"})
    response.set_cookie(google.STATE_COOKIE, cookie, max_age=google.STATE_MINUTES * 60, path=GOOGLE_PATH,
                        httponly=True, samesite="lax", secure=request.url.scheme == "https")
    return response


@router.get("/google/callback", include_in_schema=False)
def google_callback(request: Request, db: DbDep, settings: SettingsDep, code: str | None = None,
                    state: str | None = None, error: str | None = None) -> RedirectResponse:
    """Where Google sends the browser back. Never called by the apps themselves."""
    saved = google.read_state(request.cookies.get(google.STATE_COOKIE), settings.jwt_secret)
    if saved is None:
        # No (or an expired) sign-in started in this browser: back to the web app's sign-in page.
        return _back(_server_url(request, settings) + "/login", error="expired")
    target = saved["return_to"]
    if error:
        return _back(target, error="cancelled" if error == "access_denied" else "google_refused")
    if not code or not state or not secrets.compare_digest(state, saved["state"]):
        audit.record(db, "auth.google", outcome=audit.DENIED, request=request, details={"reason": "bad_state"},
                     commit=True)
        return _back(target, error="expired")
    try:
        answer = google.exchange_code(code, client_id=settings.google_client_id,
                                      client_secret=settings.google_client_secret,
                                      redirect_uri=_redirect_uri(request, settings))
        identity = google.identity_from(answer, client_id=settings.google_client_id, nonce=saved["nonce"])
        user = _google_user(db, request, settings, identity, saved["role"])
    except google.GoogleError as e:
        audit.record(db, "auth.google", outcome=audit.FAILURE, request=request, details={"reason": e.code},
                     commit=True)
        return _back(target, error=e.code)
    except _WrongRole as e:
        return _back(target, error="wrong_role", role=e.role)
    ticket = google.make_ticket(settings.jwt_secret, user_id=user.id, token_version=user.token_version,
                                remember=bool(saved["remember"]), challenge=saved["challenge"])
    return _back(target, ticket=ticket)


class _WrongRole(Exception):
    def __init__(self, role: str):
        self.role = role


def _google_user(db, request: Request, settings, identity: google.GoogleIdentity, role: str) -> User:
    """The account this Google account signs in to, linked by Google's account number, else by its
    (Google-verified) e-mail; a new one of ``role`` when there is none. Committed."""
    user = db.scalar(select(User).where(User.google_sub == identity.sub))
    if user is None:
        user = db.scalar(select(User).where(func.lower(User.email) == identity.email))
        if user is not None and user.google_sub is not None:
            raise google.GoogleError("email_taken", "Another Google account is linked to this e-mail")
    if user is None:
        if not settings.registration_open:
            raise google.GoogleError("signup_closed")
        if role == PATIENT and not settings.phase2_registry:
            raise google.GoogleError("patients_off")
        user = _new_account(db, request, email=identity.email, full_name=identity.name, password_hash="",
                            role=role, google_sub=identity.sub)
        db.commit()
        db.refresh(user)
        return user
    if user.account_status != ACTIVE:
        audit.record(db, "auth.login", actor=user, outcome=audit.DENIED, request=request,
                     details={"reason": "account_" + user.account_status.lower(), "method": "google"}, commit=True)
        raise google.GoogleError("suspended")
    if user.primary_role == SYSTEM_ADMIN:
        # Administrator accounts are made by the team and keep to their password.
        audit.record(db, "auth.login", actor=user, outcome=audit.DENIED, request=request,
                     details={"reason": "admin_google", "method": "google"}, commit=True)
        raise google.GoogleError("admin_password")
    if user.primary_role != role:
        audit.record(db, "auth.login", actor=user, outcome=audit.DENIED, request=request,
                     details={"reason": "wrong_role", "chosen": role, "method": "google"}, commit=True)
        raise _WrongRole(user.primary_role)
    if user.google_sub is None:
        user.google_sub = identity.sub
        audit.record(db, "account.google_link", actor=user, target_type="user", target_id=user.id, request=request)
    user.last_login_at = datetime.now(timezone.utc)
    audit.record(db, "auth.login", actor=user, request=request, details={"method": "google"})
    db.commit()
    return user


@router.post("/google/exchange", response_model=TokenOut,
             responses={400: {"description": "Invalid, expired or used ticket"},
                        403: {"description": "Account suspended"}, 429: {"description": "Too many attempts"}})
def google_exchange(body: GoogleExchangeRequest, request: Request, db: DbDep, settings: SettingsDep) -> TokenOut:
    """Trade the ticket a Google sign-in came back with, and the verifier that started it, for a token."""
    _limit(request, db, "google")
    try:
        claims = google.redeem_ticket(body.ticket, body.verifier, settings.jwt_secret,
                                      getattr(request.app.state, "used_tickets", None))
    except google.GoogleError as e:
        audit.record(db, "auth.google", outcome=audit.DENIED, request=request, details={"reason": e.code},
                     commit=True)
        raise HTTPException(status.HTTP_400_BAD_REQUEST, {"code": e.code, "message": str(e)}) from e
    user = db.get(User, int(claims["sub"]))
    if user is None or user.token_version != claims.get("ver"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            {"code": "ticket_invalid", "message": "This sign-in link has expired. Try again."})
    if user.account_status != ACTIVE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is suspended")
    return _token(user, settings, bool(claims.get("remember")))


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
        # Inference records in one query; images are read one case at a time (not all held in memory).
        for case in db.scalars(select(Case).where(Case.user_id == user.id).order_by(Case.id)
                               .options(selectinload(Case.inferences))):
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
               responses={401: {"description": "Wrong password or confirmation"}})
def delete_me(body: DeleteAccountRequest, user: UserDep, request: Request, db: DbDep) -> Response:
    """Delete the signed-in account with all its cases, images, reports, inference records and
    predictions. The password is asked again (an account made with Google and no password types its
    e-mail instead). This cannot be undone. The audit trail keeps the account's number and the
    deletion, not its data."""
    if user.has_password:
        confirmed = bool(body.password) and verify_password(body.password, user.password_hash)
        wrong = "Wrong password"
    else:
        confirmed = (body.confirm_email or "").strip().lower() == user.email.lower()
        wrong = "Type the account's e-mail address to confirm"
    if not confirmed:
        audit.record(db, "account.delete", actor=user, outcome=audit.FAILURE, request=request,
                     details={"reason": "wrong_password" if user.has_password else "wrong_confirmation"},
                     commit=True)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, wrong)
    audit.record(db, "account.delete", actor=user, target_type="user", target_id=user.id, request=request,
                 details={"cases": len(user.cases)})
    # Background analysis jobs (status rows only). PostgreSQL would cascade; SQLite does not enforce it.
    db.execute(sa_delete(AnalysisJob).where(AnalysisJob.user_id == user.id))
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
