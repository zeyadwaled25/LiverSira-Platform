"""Sign up, sign in and the current user."""

from typing import Annotated

import io
import json
import zipfile
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select

from liversira_api.deps import DbDep, SettingsDep, UserDep
from liversira_api.models import Case, Prediction, User
from liversira_api.schemas import DeleteAccountRequest, LoginRequest, RegisterRequest, TokenOut, UserOut
from liversira_api.security import create_token, hash_password, verify_password
from liversira_api.storage import get_storage

router = APIRouter(prefix="/api/auth", tags=["auth"])

# Checked against when the e-mail is unknown, so both failures take the same time.
_DUMMY_HASH = hash_password("not-a-real-password-1")


def _token(user: User, settings) -> TokenOut:
    token, seconds = create_token(user.id, settings.jwt_secret, settings.token_minutes, settings.jwt_algorithm)
    return TokenOut(access_token=token, expires_in=seconds, user=UserOut.model_validate(user))


def _authenticate(db, email: str, password: str) -> User:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    ok = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong e-mail or password")
    return user


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED,
             responses={409: {"description": "E-mail already registered"}})
def register(body: RegisterRequest, db: DbDep, settings: SettingsDep) -> TokenOut:
    """Create an account and sign in. 403 when sign-up is closed (``LIVERSIRA_REGISTRATION_OPEN``)."""
    if not settings.registration_open:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Sign-up is closed on this server. Ask the team for an account.")
    email = body.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this e-mail already exists")
    user = User(email=email, full_name=body.full_name, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return _token(user, settings)


@router.post("/login", response_model=TokenOut, responses={401: {"description": "Wrong e-mail or password"}})
def login(body: LoginRequest, db: DbDep, settings: SettingsDep) -> TokenOut:
    """Sign in with e-mail and password (JSON). Send the token as ``Authorization: Bearer <token>``."""
    return _token(_authenticate(db, body.email, body.password), settings)


@router.post("/token", response_model=TokenOut, include_in_schema=True)
def token(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbDep, settings: SettingsDep) -> TokenOut:
    """The same sign-in as a form (``username`` = e-mail), used by the Authorize button of /docs."""
    return _token(_authenticate(db, form.username, form.password), settings)


@router.get("/me", response_model=UserOut)
def me(user: UserDep) -> User:
    return user


def _json(value) -> bytes:
    return json.dumps(value, indent=2, ensure_ascii=False, default=str).encode("utf-8")


@router.get("/me/export", response_class=Response,
            responses={200: {"content": {"application/zip": {}}, "description": "A zip of the user's own data"}})
def export_me(user: UserDep, db: DbDep) -> Response:
    """Everything stored for the signed-in user, as a zip: the account, each case (its review content,
    report, inference records and image) and the legacy predictions. Only the user's own data."""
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
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="liversira-export-{stamp}.zip"',
                             "Cache-Control": "private, no-store"})


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT,
               responses={401: {"description": "Wrong password"}})
def delete_me(body: DeleteAccountRequest, user: UserDep, db: DbDep) -> Response:
    """Delete the signed-in account with all its cases, images, reports, inference records and
    predictions. The password is asked again. This cannot be undone."""
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong password")
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
