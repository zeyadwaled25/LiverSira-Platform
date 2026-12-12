"""FastAPI dependencies: settings, database session, models and the signed-in user."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from liversira_api.config import Settings
from liversira_api.identity import actor_of
from liversira_api.models import User
from liversira_api.policies import ACTIVE, Actor
from liversira_api.security import read_claims
from liversira_api.services import Models

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    yield from request.app.state.database.session()


def get_models(request: Request) -> Models:
    return request.app.state.models


def get_correlation_id(request: Request) -> str | None:
    """The request's correlation ID (``X-Request-ID``), set by the middleware in ``main.py``."""
    return getattr(request.state, "correlation_id", None)


SettingsDep = Annotated[Settings, Depends(get_settings)]
DbDep = Annotated[Session, Depends(get_db)]
ModelsDep = Annotated[Models, Depends(get_models)]
CorrelationDep = Annotated[str | None, Depends(get_correlation_id)]


def current_user(db: DbDep, settings: SettingsDep, token: Annotated[str | None, Depends(oauth2)]) -> User:
    """The signed-in user, read from the database on every request (baseline §2.5): a token whose
    ``ver`` is not the account's ``token_version`` (signed out everywhere, suspended) is refused, and
    an account that is not ACTIVE gets 403."""
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in or the session has expired",
                                 headers={"WWW-Authenticate": "Bearer"})
    if not token:
        raise unauthorized
    claims = read_claims(token, settings.jwt_secret, settings.jwt_algorithm)
    user = db.get(User, claims["sub"]) if claims else None
    if user is None or claims["ver"] != user.token_version:
        raise unauthorized
    if user.account_status != ACTIVE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is suspended")
    return user


UserDep = Annotated[User, Depends(current_user)]


def current_actor(user: UserDep) -> Actor:
    return actor_of(user)


ActorDep = Annotated[Actor, Depends(current_actor)]
