"""Password hashing (bcrypt) and access tokens (JWT, HS256)."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt

# bcrypt reads at most 72 bytes; longer passwords are refused at sign-up rather than cut silently.
MAX_PASSWORD_BYTES = 72
ISSUER = "liversira-api"
AUDIENCE = "liversira-web"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:
        return False


def create_token(user_id: int, secret: str, minutes: int, algorithm: str = "HS256",
                 version: int = 0) -> tuple[str, int]:
    """A signed token for ``user_id`` and its lifetime in seconds.

    It carries no role: the role and account status are read from the database on every request
    (baseline §2.5). ``ver`` must equal the account's ``token_version``, so bumping it ends every
    session of the account at once; ``jti`` names this one token in the logs.
    """
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=minutes), "iss": ISSUER,
               "aud": AUDIENCE, "ver": version, "jti": uuid.uuid4().hex}
    return jwt.encode(payload, secret, algorithm=algorithm), minutes * 60


def read_claims(token: str, secret: str, algorithm: str = "HS256") -> dict[str, Any] | None:
    """The claims of a valid, unexpired token of this API, else None."""
    try:
        payload = jwt.decode(token, secret, algorithms=[algorithm], audience=AUDIENCE, issuer=ISSUER,
                             options={"require": ["sub", "exp", "iss", "aud", "ver"]})
        return {**payload, "sub": int(payload["sub"]), "ver": int(payload["ver"])}
    except (jwt.PyJWTError, ValueError, KeyError, TypeError):
        return None


def read_token(token: str, secret: str, algorithm: str = "HS256") -> int | None:
    """The user id in a valid, unexpired token, else None."""
    claims = read_claims(token, secret, algorithm)
    return claims["sub"] if claims else None
