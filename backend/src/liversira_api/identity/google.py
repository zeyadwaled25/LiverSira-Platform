"""Google sign-in: the OAuth 2.0 authorization code flow of OpenID Connect, run by the server.

One flow serves the web app, the phone app's web version and the Android/iPhone app:

1. The app makes a random ``verifier`` and opens ``GET /api/auth/google/start`` in a browser with its
   SHA-256 ``challenge``, the account type, "remember me" and where to come back (``return_to``).
2. The server keeps those in a signed, HttpOnly cookie with a random ``state`` and ``nonce``, and
   sends the browser to Google.
3. Google sends the browser back to ``/api/auth/google/callback`` with a code. The server checks the
   state against the cookie, trades the code for an ID token with the client secret (straight from
   Google over TLS, OpenID Connect Core 3.1.3.7), checks the token's claims, and signs the user in or
   up. It then sends the browser back to ``return_to`` with a one-time ``ticket`` (2 minutes).
4. The app trades the ticket and its ``verifier`` for the usual access token at
   ``POST /api/auth/google/exchange``. Only the app that started the sign-in knows the verifier, so
   a ticket caught on the way (another app on the phone that claims the same link) is useless.

No Google library: the token request is one HTTPS POST (``urllib``), and the claims are read with PyJWT.
"""

import base64
import hashlib
import json
import logging
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

log = logging.getLogger(__name__)

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
STATE_COOKIE = "liversira_google"
STATE_MINUTES = 10
TICKET_SECONDS = 120
_STATE_AUDIENCE = "liversira-google-state"
_TICKET_AUDIENCE = "liversira-google-ticket"
_ISSUER = "liversira-api"


class GoogleError(Exception):
    """A Google sign-in that cannot finish. ``code`` goes back to the app, which shows its own words."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str
    email: str
    name: str


def challenge_of(verifier: str) -> str:
    """The PKCE S256 challenge of ``verifier`` (RFC 7636): base64url of its SHA-256, without padding."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _sign(claims: dict[str, Any], secret: str, audience: str, seconds: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({**claims, "iat": now, "exp": now + timedelta(seconds=seconds), "iss": _ISSUER,
                       "aud": audience}, secret, algorithm="HS256")


def _read(token: str, secret: str, audience: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, secret, algorithms=["HS256"], audience=audience, issuer=_ISSUER,
                          options={"require": ["exp", "aud", "iss"]})
    except jwt.PyJWTError:
        return None


# ── step 2: the state cookie ────────────────────────────────────────────────────────────────────────

def make_state(secret: str, *, role: str, remember: bool, return_to: str, challenge: str) -> tuple[str, str, str]:
    """A new sign-in: (state, nonce, the signed cookie value that remembers the rest)."""
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    cookie = _sign({"state": state, "nonce": nonce, "role": role, "remember": remember, "return_to": return_to,
                    "challenge": challenge}, secret, _STATE_AUDIENCE, STATE_MINUTES * 60)
    return state, nonce, cookie


def read_state(cookie: str | None, secret: str) -> dict[str, Any] | None:
    return _read(cookie, secret, _STATE_AUDIENCE) if cookie else None


def authorize_url(client_id: str, redirect_uri: str, state: str, nonce: str) -> str:
    query = {"client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
             "scope": "openid email profile", "state": state, "nonce": nonce, "prompt": "select_account",
             "access_type": "online", "include_granted_scopes": "true"}
    return f"{AUTHORIZE_URL}?{urllib.parse.urlencode(query)}"


# ── step 3: the code, the ID token and its claims ───────────────────────────────────────────────────

# Each try waits at most TRY_SECONDS for Google. A failure that may pass and left the code unused (no
# connection, 429 or 5xx) is tried again after an exponential pause with full jitter, within
# TOTAL_SECONDS overall (the 15 s the single request had before). Google's refusal of the code (4xx) is
# final, and so is a request that went out and timed out: Google may have used the code, and a second
# try would only get "invalid_grant".
TRY_SECONDS = 5.0
TOTAL_SECONDS = 15.0
TRIES = 3
BACKOFF_SECONDS = 0.25
RETRY_STATUSES = {429, 500, 502, 503, 504}


def backoff(attempt: int, rand=secrets.SystemRandom().random) -> float:
    """Full jitter (a random pause between 0 and 0.25 s, 0.5 s, 1 s, ...): clients that failed together do
    not all try again at the same moment."""
    return rand() * BACKOFF_SECONDS * 2 ** attempt


def exchange_code(code: str, *, client_id: str, client_secret: str, redirect_uri: str,
                  opener=urllib.request.urlopen, sleep=time.sleep, clock=time.monotonic) -> dict[str, Any]:
    """Google's answer to the code (with ``id_token``). Replaced by a fake in the tests."""
    body = urllib.parse.urlencode({"code": code, "client_id": client_id, "client_secret": client_secret,
                                   "redirect_uri": redirect_uri, "grant_type": "authorization_code"}).encode()
    deadline = clock() + TOTAL_SECONDS
    for attempt in range(TRIES):
        request = urllib.request.Request(TOKEN_URL, data=body, method="POST",
                                         headers={"Content-Type": "application/x-www-form-urlencoded",
                                                  "Accept": "application/json"})
        timeout = min(TRY_SECONDS, deadline - clock())
        try:
            with opener(request, timeout=timeout) as response:  # noqa: S310 (fixed https URL)
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            error = GoogleError("google_refused", f"Google refused the code ({e.code})")
            error.__cause__ = e
            if e.code not in RETRY_STATUSES:
                raise error
        except TimeoutError as e:
            # No answer after the request went out: Google may have used the code, so no second try.
            raise GoogleError("google_unreachable", "Google did not answer in time") from e
        except OSError as e:  # URLError: no connection (name, refused, connect timeout): nothing was sent
            error = GoogleError("google_unreachable", "Cannot reach Google")
            error.__cause__ = e
        except ValueError as e:
            raise GoogleError("google_unreachable", "Cannot reach Google") from e
        pause = backoff(attempt)
        if attempt == TRIES - 1 or clock() + pause + 1.0 > deadline:
            raise error
        sleep(pause)
    raise AssertionError("unreachable")


def identity_from(answer: dict[str, Any], *, client_id: str, nonce: str, now: float | None = None) -> GoogleIdentity:
    """The checked identity in Google's token answer.

    The ID token came straight from Google's token endpoint over TLS, so its signature need not be
    checked again (OpenID Connect Core 3.1.3.7, point 6); every claim that matters is."""
    token = answer.get("id_token")
    if not isinstance(token, str):
        raise GoogleError("google_refused", "Google sent no ID token")
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError as e:
        raise GoogleError("google_refused", "Unreadable ID token") from e
    now = time.time() if now is None else now
    audience = claims.get("aud")
    audiences = audience if isinstance(audience, list) else [audience]
    if claims.get("iss") not in ISSUERS or client_id not in audiences:
        raise GoogleError("google_refused", "The ID token is not for this app")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] < now - 60:
        raise GoogleError("google_refused", "The ID token has expired")
    if not nonce or claims.get("nonce") != nonce:
        raise GoogleError("google_refused", "The ID token does not answer this sign-in")
    sub, email = claims.get("sub"), claims.get("email")
    if not isinstance(sub, str) or not sub or not isinstance(email, str) or "@" not in email:
        raise GoogleError("google_refused", "The ID token has no account or e-mail")
    if claims.get("email_verified") not in (True, "true"):
        raise GoogleError("email_unverified", "Google has not verified this e-mail address")
    name = claims.get("name") if isinstance(claims.get("name"), str) else ""
    name = " ".join(name.split())[:120] or email.split("@")[0][:120]
    return GoogleIdentity(sub=sub, email=email.strip().lower(), name=name)


# ── step 4: the one-time ticket ─────────────────────────────────────────────────────────────────────

class _UsedTickets:
    """Tickets already traded, until they expire anyway. One API process serves the demo (see
    ``ratelimit.py``); behind several without Redis, a ticket could be traded once per process within its
    2 minutes, and still only by the holder of the verifier. With REDIS_URL, ``SharedTickets``."""

    def __init__(self):
        self._used: dict[str, float] = {}
        self._lock = threading.Lock()

    def claim(self, jti: str, expires: float) -> bool:
        now = time.time()
        with self._lock:
            for key in [k for k, exp in self._used.items() if exp < now]:
                del self._used[key]
            if jti in self._used:
                return False
            self._used[jti] = expires
            return True


used_tickets = _UsedTickets()


class SharedTickets:
    """Tickets already traded, in Redis, so each is traded once across every instance (``SET NX`` that
    expires with the ticket). A Redis error falls back to this process's own list."""

    PREFIX = "liversira:google-ticket:"

    def __init__(self, client):
        self.client, self.local = client, _UsedTickets()

    def claim(self, jti: str, expires: float) -> bool:
        try:
            return bool(self.client.set(self.PREFIX + jti, "1", nx=True, pxat=max(int(expires * 1000), 1)))
        except Exception as exc:
            log.warning("google tickets: Redis failed (%s): checking in this process", type(exc).__name__)
            return self.local.claim(jti, expires)


def make_ticket(secret: str, *, user_id: int, token_version: int, remember: bool, challenge: str) -> str:
    return _sign({"sub": str(user_id), "ver": token_version, "remember": remember, "challenge": challenge,
                  "jti": secrets.token_urlsafe(16)}, secret, _TICKET_AUDIENCE, TICKET_SECONDS)


def redeem_ticket(ticket: str, verifier: str, secret: str, used=None) -> dict[str, Any]:
    """The ticket's claims, once: raises GoogleError when it is invalid, expired, used or not the caller's."""
    claims = _read(ticket, secret, _TICKET_AUDIENCE)
    if claims is None or not isinstance(claims.get("jti"), str):
        raise GoogleError("ticket_invalid", "This sign-in link has expired. Try again.")
    if not secrets.compare_digest(challenge_of(verifier), str(claims.get("challenge", ""))):
        raise GoogleError("ticket_invalid", "This sign-in was started somewhere else. Try again.")
    if not (used or used_tickets).claim(claims["jti"], float(claims["exp"])):
        raise GoogleError("ticket_invalid", "This sign-in link was already used. Try again.")
    return claims
