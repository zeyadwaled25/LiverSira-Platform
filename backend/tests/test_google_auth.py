"""Google sign-in (identity/google.py and the /api/auth/google routes), the password routes, and the
sign-in hardening that came with them. Google itself is faked: no network."""

import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse

import jwt
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from liversira_api.config import Settings, load_settings  # noqa: E402
from liversira_api.identity import google  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import AuditEvent, User  # noqa: E402

from test_api import PASSWORD, SECRET, FakeModels  # noqa: E402

CLIENT_ID = "1234-test.apps.googleusercontent.com"


def make_client(**overrides) -> TestClient:
    overrides.setdefault("google_client_id", CLIENT_ID)
    overrides.setdefault("google_client_secret", "test-client-secret")
    settings = Settings(database_url="sqlite://", jwt_secret=SECRET, **overrides)
    return TestClient(create_app(settings, FakeModels()))


@pytest.fixture
def client():
    return make_client()


def pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


class FakeGoogle:
    """Stands in for Google's token endpoint: answers a code with an ID token for ``claims``."""

    def __init__(self, monkeypatch):
        self.claims: dict = {}
        self.calls: list[dict] = []
        self.nonce: str | None = None
        monkeypatch.setattr(google, "exchange_code", self.exchange)

    def exchange(self, code, *, client_id, client_secret, redirect_uri):
        self.calls.append({"code": code, "client_id": client_id, "redirect_uri": redirect_uri})
        claims = {"iss": "https://accounts.google.com", "aud": CLIENT_ID, "exp": int(time.time()) + 3600,
                  "sub": "g-1001", "email": "Dana@Gmail.com", "email_verified": True, "name": "Dana  Doctor",
                  "nonce": self.nonce, **self.claims}
        return {"id_token": jwt.encode(claims, "google-test-key-" + "0" * 32, algorithm="HS256"), "access_token": "x"}


@pytest.fixture
def fake_google(monkeypatch):
    return FakeGoogle(monkeypatch)


def fragment(location: str) -> dict[str, str]:
    part = urllib.parse.urlsplit(location)
    return dict(urllib.parse.parse_qsl(part.fragment or part.query))


def google_sign_in(client, fake_google, *, role="DOCTOR", return_to="/auth/google", remember=False):
    """Run the browser's part of the flow; returns (where it came back to, its parameters, verifier)."""
    verifier, challenge = pkce()
    r = client.get("/api/auth/google/start", follow_redirects=False,
                   params={"role": role, "return_to": return_to, "challenge": challenge, "remember": remember})
    assert r.status_code == 302, r.text
    to_google = urllib.parse.urlsplit(r.headers["location"])
    assert to_google.netloc == "accounts.google.com"
    query = dict(urllib.parse.parse_qsl(to_google.query))
    assert query["client_id"] == CLIENT_ID and query["response_type"] == "code"
    assert query["redirect_uri"] == "http://testserver/api/auth/google/callback"
    assert "openid" in query["scope"] and "email" in query["scope"]
    fake_google.nonce = query["nonce"]
    back = client.get("/api/auth/google/callback", params={"code": "the-code", "state": query["state"]},
                      follow_redirects=False)
    assert back.status_code == 302
    location = back.headers["location"]
    return location, fragment(location), verifier


def exchange(client, ticket, verifier):
    return client.post("/api/auth/google/exchange", json={"ticket": ticket, "verifier": verifier})


def test_config_tells_the_apps_whether_google_is_on():
    assert make_client().get("/api/auth/config").json()["google"] is True
    off = make_client(google_client_id="", google_client_secret="").get("/api/auth/config").json()
    assert off == {"google": False, "registration_open": True, "patient_signup": True, "remember_days": 30}


def test_new_google_user_gets_a_doctor_account_and_a_token(client, fake_google):
    location, params, verifier = google_sign_in(client, fake_google)
    assert location.startswith("http://testserver/auth/google#ticket=")
    r = exchange(client, params["ticket"], verifier)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"]["email"] == "dana@gmail.com" and body["user"]["full_name"] == "Dana Doctor"
    assert body["user"]["role"] == "DOCTOR" and body["user"]["has_password"] is False
    assert body["user"]["google_linked"] is True
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "dana@gmail.com"
    assert fake_google.calls[0]["code"] == "the-code"


def test_a_patient_can_sign_up_with_google(client, fake_google):
    _, params, verifier = google_sign_in(client, fake_google, role="PATIENT")
    assert exchange(client, params["ticket"], verifier).json()["user"]["role"] == "PATIENT"


def test_the_same_google_account_signs_in_to_the_same_account(client, fake_google):
    _, params, verifier = google_sign_in(client, fake_google)
    first = exchange(client, params["ticket"], verifier).json()["user"]["id"]
    fake_google.claims = {"email": "renamed@gmail.com"}  # Google e-mail changed, same Google account
    _, params, verifier = google_sign_in(client, fake_google)
    assert exchange(client, params["ticket"], verifier).json()["user"]["id"] == first


def test_google_links_to_a_password_account_with_the_same_email(client, fake_google):
    made = client.post("/api/auth/register", json={"email": "dana@gmail.com", "full_name": "Dana",
                                                   "password": PASSWORD}).json()
    _, params, verifier = google_sign_in(client, fake_google)
    user = exchange(client, params["ticket"], verifier).json()["user"]
    assert user["id"] == made["user"]["id"] and user["has_password"] and user["google_linked"]
    # The password still works too.
    assert client.post("/api/auth/login", json={"email": "dana@gmail.com", "password": PASSWORD}).status_code == 200


def test_an_unverified_google_email_is_refused(client, fake_google):
    client.post("/api/auth/register", json={"email": "dana@gmail.com", "full_name": "Dana", "password": PASSWORD})
    fake_google.claims = {"email_verified": False}
    _, params, _ = google_sign_in(client, fake_google)
    assert params == {"error": "email_unverified"}


def test_the_wrong_door_is_refused_and_names_the_account_type(client, fake_google):
    _, params, verifier = google_sign_in(client, fake_google, role="PATIENT")
    exchange(client, params["ticket"], verifier)
    _, params, _ = google_sign_in(client, fake_google, role="DOCTOR")
    assert params == {"error": "wrong_role", "role": "PATIENT"}


def test_administrators_keep_to_their_password(client, fake_google):
    from liversira_api.policies import SYSTEM_ADMIN
    from liversira_api.security import hash_password

    with _session(client) as db:
        db.add(User(email="dana@gmail.com", full_name="Admin", password_hash=hash_password(PASSWORD),
                    primary_role=SYSTEM_ADMIN))
        db.commit()
    _, params, _ = google_sign_in(client, fake_google)
    assert params == {"error": "admin_password"}


def _session(client):
    import contextlib

    @contextlib.contextmanager
    def scope():
        gen = client.app.state.database.session()
        db = next(gen)
        try:
            yield db
        finally:
            gen.close()
    return scope()


def test_suspended_accounts_cannot_sign_in_with_google(client, fake_google):
    _, params, verifier = google_sign_in(client, fake_google)
    user_id = exchange(client, params["ticket"], verifier).json()["user"]["id"]
    with _session(client) as db:
        db.get(User, user_id).account_status = "SUSPENDED"
        db.commit()
    _, params, _ = google_sign_in(client, fake_google)
    assert params == {"error": "suspended"}


def test_closed_signup_and_patients_off_are_refused(fake_google):
    closed = make_client(registration_open=False)
    assert google_sign_in(closed, fake_google)[1] == {"error": "signup_closed"}
    no_patients = make_client(phase2_registry=False)
    assert google_sign_in(no_patients, fake_google, role="PATIENT")[1] == {"error": "patients_off"}


def test_a_ticket_works_once_and_only_with_its_verifier(client, fake_google):
    _, params, verifier = google_sign_in(client, fake_google)
    other, _ = pkce()
    wrong = exchange(client, params["ticket"], other)
    assert wrong.status_code == 400 and wrong.json()["detail"]["code"] == "ticket_invalid"
    assert exchange(client, params["ticket"], verifier).status_code == 200
    again = exchange(client, params["ticket"], verifier)
    assert again.status_code == 400 and again.json()["detail"]["code"] == "ticket_invalid"


def test_a_forged_or_expired_ticket_is_refused(client):
    verifier, challenge = pkce()
    forged = google.make_ticket("another-secret-" + "0" * 32, user_id=1, token_version=0, remember=False,
                                challenge=challenge)
    assert exchange(client, forged, verifier).status_code == 400
    now = time.time()
    old = jwt.encode({"sub": "1", "ver": 0, "remember": False, "challenge": challenge, "jti": "x",
                      "iat": now - 600, "exp": now - 300, "iss": "liversira-api",
                      "aud": "liversira-google-ticket"}, SECRET, algorithm="HS256")
    assert exchange(client, old, verifier).status_code == 400


def test_remember_me_makes_the_google_token_last_days(client, fake_google):
    _, params, verifier = google_sign_in(client, fake_google, remember=True)
    assert exchange(client, params["ticket"], verifier).json()["expires_in"] == 30 * 24 * 3600


def test_the_callback_refuses_a_state_that_is_not_this_browsers(client, fake_google):
    verifier, challenge = pkce()
    client.get("/api/auth/google/start", params={"return_to": "/auth/google", "challenge": challenge},
               follow_redirects=False)
    r = client.get("/api/auth/google/callback", params={"code": "c", "state": "forged"}, follow_redirects=False)
    assert fragment(r.headers["location"]) == {"error": "expired"} and not fake_google.calls


def test_a_callback_without_a_started_sign_in_goes_to_the_sign_in_page(client):
    r = client.get("/api/auth/google/callback", params={"code": "c", "state": "s"}, follow_redirects=False)
    assert r.headers["location"] == "http://testserver/login#error=expired"


def test_cancelling_at_google_comes_back_as_cancelled(client):
    verifier, challenge = pkce()
    client.get("/api/auth/google/start", params={"return_to": "/auth/google", "challenge": challenge},
               follow_redirects=False)
    r = client.get("/api/auth/google/callback", params={"error": "access_denied"}, follow_redirects=False)
    assert fragment(r.headers["location"]) == {"error": "cancelled"}


def test_a_google_id_token_for_another_app_or_sign_in_is_refused(client, fake_google):
    fake_google.claims = {"aud": "someone-else"}
    assert google_sign_in(client, fake_google)[1] == {"error": "google_refused"}
    fake_google.claims = {"iss": "https://evil.example"}
    assert google_sign_in(client, fake_google)[1] == {"error": "google_refused"}
    fake_google.claims = {"exp": int(time.time()) - 3600}
    assert google_sign_in(client, fake_google)[1] == {"error": "google_refused"}


def test_a_replayed_id_token_with_another_nonce_is_refused():
    token = jwt.encode({"iss": "accounts.google.com", "aud": CLIENT_ID, "exp": time.time() + 60, "sub": "1",
                        "email": "a@b.c", "email_verified": True, "nonce": "old"}, "k" * 32, algorithm="HS256")
    with pytest.raises(google.GoogleError):
        google.identity_from({"id_token": token}, client_id=CLIENT_ID, nonce="new")


@pytest.mark.parametrize("return_to,allowed", [
    ("/auth/google", True),
    ("/app/auth", True),
    ("liversira://auth", True),
    ("exp://192.168.1.5:8081/--/auth", True),
    ("http://localhost:5173/auth/google", True),   # a CORS origin (the Vite dev server)
    ("http://testserver/auth/google", True),
    ("https://evil.example/steal", False),
    ("//evil.example/steal", False),
    ("/\\evil.example", False),
    ("javascript:alert(1)", False),
    ("evilapp://auth", False),
])
def test_return_to_must_be_an_address_of_this_app(client, return_to, allowed):
    _, challenge = pkce()
    r = client.get("/api/auth/google/start", params={"return_to": return_to, "challenge": challenge},
                   follow_redirects=False)
    assert (r.status_code == 302) is allowed
    if not allowed:
        assert r.status_code == 400


def test_expo_go_links_are_refused_in_production():
    settings = Settings(environment="production", database_url="sqlite://", jwt_secret=SECRET,
                        google_client_id=CLIENT_ID, google_client_secret="s")
    from liversira_api.routers.auth import _safe_return

    class Req:
        base_url = "https://x.hf.space/"
    assert _safe_return("exp://1.2.3.4/--/auth", Req, settings) is None
    assert _safe_return("liversira://auth", Req, settings) == "liversira://auth"


def test_with_google_off_the_start_goes_back_with_an_error():
    off = make_client(google_client_id="")
    _, challenge = pkce()
    r = off.get("/api/auth/google/start", params={"return_to": "liversira://auth", "challenge": challenge},
                follow_redirects=False)
    assert r.headers["location"] == "liversira://auth?error=google_off"


def test_settings_read_google_from_the_environment():
    s = load_settings({"LIVERSIRA_GOOGLE_CLIENT_ID": " id ", "LIVERSIRA_GOOGLE_CLIENT_SECRET": "sec",
                       "LIVERSIRA_PUBLIC_URL": "https://x.hf.space/"})
    assert s.google_enabled and s.google_client_id == "id" and s.public_url == "https://x.hf.space"
    assert not load_settings({}).google_enabled


def test_the_redirect_uri_uses_the_public_url_when_set(fake_google):
    c = make_client(public_url="https://liversira.example")
    _, challenge = pkce()
    r = c.get("/api/auth/google/start", params={"return_to": "/auth/google", "challenge": challenge},
              follow_redirects=False)
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
    assert query["redirect_uri"] == "https://liversira.example/api/auth/google/callback"


# ── password routes and sign-in hardening ───────────────────────────────────────────────────────────

def google_only_account(client, fake_google) -> dict:
    _, params, verifier = google_sign_in(client, fake_google)
    return exchange(client, params["ticket"], verifier).json()


def test_password_sign_in_to_a_google_only_account_says_use_google(client, fake_google):
    google_only_account(client, fake_google)
    r = client.post("/api/auth/login", json={"email": "dana@gmail.com", "password": "anything1"})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "use_google"


def test_a_google_account_can_set_a_password_then_sign_in_with_it(client, fake_google):
    token = google_only_account(client, fake_google)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/api/auth/password", json={"new_password": "newpass123"}, headers=headers)
    assert r.status_code == 200 and r.json()["user"]["has_password"] is True
    assert client.get("/api/auth/me", headers=headers).status_code == 401  # other sessions end
    login = client.post("/api/auth/login", json={"email": "dana@gmail.com", "password": "newpass123"})
    assert login.status_code == 200


def test_changing_a_password_needs_the_current_one(client):
    made = client.post("/api/auth/register", json={"email": "a@example.com", "full_name": "A",
                                                   "password": PASSWORD}).json()
    headers = {"Authorization": f"Bearer {made['access_token']}"}
    assert client.post("/api/auth/password", json={"new_password": "other1234"}, headers=headers).status_code == 401
    assert client.post("/api/auth/password", json={"current_password": "nope", "new_password": "other1234"},
                       headers=headers).status_code == 401
    weak = client.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": "short"},
                       headers=headers)
    assert weak.status_code == 422
    ok = client.post("/api/auth/password", json={"current_password": PASSWORD, "new_password": "other1234"},
                     headers=headers)
    assert ok.status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PASSWORD}).status_code == 401


def test_a_google_only_account_is_deleted_by_typing_its_email(client, fake_google):
    token = google_only_account(client, fake_google)["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.request("DELETE", "/api/auth/me", json={"confirm_email": "x@y.z"}, headers=headers).status_code == 401
    r = client.request("DELETE", "/api/auth/me", json={"confirm_email": " Dana@gmail.com "}, headers=headers)
    assert r.status_code == 204


def test_the_401_of_a_signed_in_check_says_bearer_and_a_wrong_password_does_not(client):
    """The apps sign out only on the first kind (WWW-Authenticate), not when a typed password is wrong."""
    made = client.post("/api/auth/register", json={"email": "a@example.com", "full_name": "A",
                                                   "password": PASSWORD}).json()
    headers = {"Authorization": f"Bearer {made['access_token']}"}
    wrong = client.request("DELETE", "/api/auth/me", json={"password": "wrong"}, headers=headers)
    assert wrong.status_code == 401 and "www-authenticate" not in wrong.headers
    expired = client.get("/api/auth/me", headers={"Authorization": "Bearer nope"})
    assert expired.status_code == 401 and expired.headers["www-authenticate"] == "Bearer"


def test_sign_in_is_also_limited_per_account(client):
    """Guesses for one e-mail stop even when they come from many addresses."""
    client.post("/api/auth/register", json={"email": "a@example.com", "full_name": "A", "password": PASSWORD})
    limiter = client.app.state.auth_limiter
    for i in range(10):
        limiter.hit("login-account:a@example.com")
    r = client.post("/api/auth/login", json={"email": "A@example.com", "password": PASSWORD})
    assert r.status_code == 429


def test_google_events_are_audited(client, fake_google):
    google_only_account(client, fake_google)
    with _session(client) as db:
        actions = [e.action for e in db.query(AuditEvent).all()]
    assert "auth.register" in actions and "auth.login" not in actions
    google_sign_in(client, fake_google)
    with _session(client) as db:
        details = [e.details for e in db.query(AuditEvent).filter_by(action="auth.login").all()]
    assert details and details[-1]["method"] == "google"


def test_the_pkce_challenge_follows_rfc_7636():
    assert google.challenge_of("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == \
        "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


# ── Phase 5: timeouts and retries on the one outbound call ────────────────────────────────────────

class Clock:
    def __init__(self):
        self.now = 0.0
        self.pauses = []

    def sleep(self, seconds):
        self.pauses.append(seconds)
        self.now += seconds


class Answer:
    def __init__(self, body: bytes):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self.body


def opener_from(*outcomes, clock=None, took=0.0):
    """An urlopen that gives each outcome in turn (an exception to raise, or a JSON answer)."""
    calls = []

    def opener(request, timeout):
        calls.append(timeout)
        if clock:
            clock.now += took
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return Answer(json.dumps(outcome).encode())

    return opener, calls


def trade(opener, clock):
    return google.exchange_code("code", client_id="id", client_secret="secret", redirect_uri="https://x/cb",
                                opener=opener, sleep=clock.sleep, clock=lambda: clock.now)


def http_error(code):
    return urllib.error.HTTPError(google.TOKEN_URL, code, "error", {}, None)


def test_a_connection_failure_or_a_5xx_is_tried_again_after_a_jittered_pause():
    clock = Clock()
    opener, calls = opener_from(urllib.error.URLError("refused"), http_error(503), {"id_token": "t"})
    assert trade(opener, clock) == {"id_token": "t"}
    assert calls == [google.TRY_SECONDS] * 3  # every try has a timeout
    assert len(clock.pauses) == 2
    assert 0 <= clock.pauses[0] <= google.BACKOFF_SECONDS and 0 <= clock.pauses[1] <= 2 * google.BACKOFF_SECONDS


def test_the_pause_doubles_with_full_jitter():
    assert google.backoff(0, rand=lambda: 1.0) == google.BACKOFF_SECONDS
    assert google.backoff(2, rand=lambda: 1.0) == 4 * google.BACKOFF_SECONDS
    assert google.backoff(2, rand=lambda: 0.0) == 0
    assert {google.backoff(1) for _ in range(20)} != {google.backoff(1)}  # random, not fixed


@pytest.mark.parametrize("code", [400, 401, 403])
def test_googles_refusal_of_the_code_is_final(code):
    clock = Clock()
    opener, calls = opener_from(http_error(code))
    with pytest.raises(google.GoogleError) as e:
        trade(opener, clock)
    assert e.value.code == "google_refused" and len(calls) == 1 and clock.pauses == []


def test_a_request_that_timed_out_is_not_sent_again():
    clock = Clock()
    opener, calls = opener_from(TimeoutError("read timed out"))
    with pytest.raises(google.GoogleError) as e:
        trade(opener, clock)
    assert e.value.code == "google_unreachable" and len(calls) == 1


def test_it_gives_up_after_three_tries_or_the_overall_time():
    clock = Clock()
    opener, calls = opener_from(*[urllib.error.URLError("down")] * 3)
    with pytest.raises(google.GoogleError) as e:
        trade(opener, clock)
    assert e.value.code == "google_unreachable" and len(calls) == 3

    clock = Clock()
    opener, calls = opener_from(*[http_error(502)] * 3, clock=clock, took=7.0)  # each try takes 7 s
    with pytest.raises(google.GoogleError):
        trade(opener, clock)
    assert len(calls) == 2  # no third try that could not finish within the 15 s
    assert all(timeout <= google.TRY_SECONDS for timeout in calls)
