"""Slice 3: roles, account status, token revocation, rate limits, security headers, the audit trail,
the admin provisioning command and the admin endpoints."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from test_cases import C1, FakeModels, SECRET, client_for, post_case  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.identity.provision_admin import provision  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import AuditEvent, ImmutableRecordError, User  # noqa: E402
from liversira_api.security import create_token, read_claims  # noqa: E402

PASSWORD = "secret123"


def db_of(client):
    return client.app.state.database.sessions()


def sign_up(app, email, name="Someone"):
    client = TestClient(app)
    r = client.post("/api/auth/register", json={"email": email, "full_name": name, "password": PASSWORD})
    assert r.status_code == 201, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


def admin_client(app, email="admin@example.com"):
    with app.state.database.sessions() as db:
        provision(db, email, "Admin", PASSWORD)
    client = TestClient(app)
    r = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


def actions(client):
    with db_of(client) as db:
        return [(e.action, e.outcome) for e in db.scalars(select(AuditEvent).order_by(AuditEvent.id))]


def test_new_accounts_are_active_unverified_doctors_with_capabilities():
    client = client_for()
    me = client.get("/api/auth/me").json()
    assert me["role"] == "DOCTOR" and me["account_status"] == "ACTIVE"
    assert me["verification_status"] == "NOT_SUBMITTED"
    assert "cases:create_research" in me["capabilities"] and "admin:audit" not in me["capabilities"]
    assert me["features"]["phase2_registry"] is True and me["features"]["coordinator_workflow"] is False
    assert client.get("/api/capabilities").json()["capabilities"] == me["capabilities"]


@pytest.mark.parametrize("extra", [{"role": "SYSTEM_ADMIN"}, {"primary_role": "SYSTEM_ADMIN"},
                                   {"account_status": "ACTIVE"}])
def test_sign_up_cannot_choose_a_role(extra):
    client = TestClient(create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels()))
    r = client.post("/api/auth/register",
                    json={"email": "x@example.com", "full_name": "X", "password": PASSWORD, **extra})
    assert r.status_code == 422


def test_tokens_carry_no_role_and_a_version():
    claims = read_claims(create_token(5, SECRET, 10, version=3)[0], SECRET)
    assert claims["ver"] == 3 and claims["sub"] == 5 and "role" not in claims and claims["jti"]


def test_sign_out_everywhere_revokes_every_token():
    client = client_for()
    token = client.headers["Authorization"]
    second = TestClient(client.app)
    second.headers["Authorization"] = token
    assert client.post("/api/auth/logout").status_code == 204
    assert second.get("/api/auth/me").status_code == 401
    r = client.post("/api/auth/login", json={"email": "dana@example.com", "password": PASSWORD})
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    assert client.get("/api/auth/me").status_code == 200


def test_a_suspended_account_is_refused_on_its_next_request_and_at_sign_in():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels())
    doctor = sign_up(app, "doc@example.com")
    admin = admin_client(app)
    doctor_id = doctor.get("/api/auth/me").json()["id"]
    r = admin.post(f"/api/admin/users/{doctor_id}/status", json={"status": "SUSPENDED", "reason": "test account"})
    assert r.status_code == 200 and r.json()["account_status"] == "SUSPENDED"
    assert doctor.get("/api/cases").status_code == 401  # its tokens ended
    r = doctor.post("/api/auth/login", json={"email": "doc@example.com", "password": PASSWORD})
    assert r.status_code == 403
    admin.post(f"/api/admin/users/{doctor_id}/status", json={"status": "ACTIVE", "reason": "back"})
    assert doctor.post("/api/auth/login", json={"email": "doc@example.com", "password": PASSWORD}).status_code == 200
    assert ("admin.account_status", "success") in actions(admin)
    assert ("auth.login", "denied") in actions(admin)


def test_admins_cannot_lock_themselves_out_and_doctors_cannot_administer():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels())
    doctor = sign_up(app, "doc@example.com")
    admin = admin_client(app)
    admin_id = admin.get("/api/auth/me").json()["id"]
    assert admin.post(f"/api/admin/users/{admin_id}/status",
                      json={"status": "SUSPENDED", "reason": "oops"}).status_code == 409
    assert doctor.get("/api/admin/users").status_code == 403
    assert doctor.get("/api/admin/audit").status_code == 403
    assert doctor.post(f"/api/admin/users/{admin_id}/status",
                       json={"status": "SUSPENDED", "reason": "x" * 5}).status_code == 403


def test_an_admin_sees_metadata_but_no_case_content():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels())
    doctor = sign_up(app, "doc@example.com")
    case_id = post_case(doctor, C1).json()["id"]
    admin = admin_client(app)
    assert admin.get(f"/api/cases/{case_id}").status_code == 404
    assert admin.get(f"/api/cases/{case_id}/image").status_code == 404
    assert admin.get("/api/cases").status_code == 403
    assert post_case(admin, None).status_code == 403
    users = admin.get("/api/admin/users?q=doc").json()
    assert users["total"] == 1 and users["items"][0]["role"] == "DOCTOR"
    trail = admin.get("/api/admin/audit?action=case.create").json()
    assert trail["total"] == 1 and trail["items"][0]["target_id"] == str(case_id)
    body = admin.get("/api/admin/audit").text
    assert "lesion" not in body.lower() and "FINDINGS" not in body


def test_provisioning_promotes_an_existing_account_and_ends_its_sessions():
    client = client_for()
    with db_of(client) as db:
        user, created = provision(db, "Dana@Example.com", "Dana", "n3w-password")
        assert not created and user.primary_role == "SYSTEM_ADMIN"
    assert client.get("/api/auth/me").status_code == 401
    with db_of(client) as db:
        with pytest.raises(ValueError):
            provision(db, "short@example.com", "S", "short")


def test_sign_in_is_rate_limited_and_audited():
    client = client_for(auth_rate_limit_per_minute=3)
    for _ in range(3):
        assert client.post("/api/auth/login", json={"email": "dana@example.com", "password": "nope-123"}
                           ).status_code == 401
    r = client.post("/api/auth/login", json={"email": "dana@example.com", "password": PASSWORD})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    trail = actions(client)
    assert trail.count(("auth.login", "failure")) == 3 and ("auth.login", "denied") in trail


def test_case_actions_and_account_events_are_audited_without_content():
    client = client_for()
    case_id = post_case(client, C1).json()["id"]
    client.delete(f"/api/cases/{case_id}")
    trail = actions(client)
    assert ("auth.register", "success") in trail and ("case.create", "success") in trail
    assert ("case.delete", "success") in trail
    with db_of(client) as db:
        for event in db.scalars(select(AuditEvent)):
            assert "FINDINGS" not in str(event.details) and event.correlation_id
            assert event.client is None or len(event.client) == 16  # hashed, not the address


def test_audit_events_are_append_only():
    client = client_for()
    with db_of(client) as db:
        event = db.scalar(select(AuditEvent))
        event.outcome = "failure"
        with pytest.raises(ImmutableRecordError):
            db.commit()
    with db_of(client) as db:
        db.delete(db.scalar(select(AuditEvent)))
        with pytest.raises(ImmutableRecordError):
            db.commit()


def test_security_headers_and_docs_off_in_production(tmp_path):
    client = client_for()
    r = client.get("/api/health")
    assert "frame-ancestors" in r.headers["Content-Security-Policy"]
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["Referrer-Policy"] == "no-referrer"
    assert client.get("/docs").status_code == 200  # development
    prod = TestClient(create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, environment="development",
                                          docs_enabled=False), FakeModels()))
    assert prod.get("/docs").status_code == 404 and prod.get("/openapi.json").status_code == 404


def test_search_wildcards_are_plain_characters():
    client = client_for()
    post_case(client, None, name="scan.png")
    assert client.get("/api/cases?q=%25").json()["total"] == 0
    assert client.get("/api/cases?q=_").json()["total"] == 0
    assert client.get("/api/cases?q=scan").json()["total"] == 1


def test_old_tokens_without_a_version_are_refused():
    import jwt

    client = client_for()
    with db_of(client) as db:
        user_id = db.scalar(select(User.id))
    old = jwt.encode({"sub": str(user_id), "exp": 9999999999}, SECRET, algorithm="HS256")
    client.headers["Authorization"] = f"Bearer {old}"
    assert client.get("/api/auth/me").status_code == 401


def test_the_start_up_admin_is_created_once_and_never_changes_an_existing_account(tmp_path):
    from liversira_api.identity.provision_admin import ensure_admin
    from liversira_api.migrate import upgrade_database

    url = f"sqlite:///{tmp_path / 'boot.db'}"
    upgrade_database(url)
    assert ensure_admin(url, "admin@example.com", "admin", "short").startswith("not created")
    assert ensure_admin(url, "Admin@example.com", "admin", PASSWORD).startswith("created SYSTEM_ADMIN")
    # A restart with another password in the secret keeps the admin as it is.
    assert ensure_admin(url, "admin@example.com", "admin", "different-pass-9") == "admin exists"
    client = TestClient(create_app(Settings(database_url=url, jwt_secret=SECRET), FakeModels()))
    r = client.post("/api/auth/login", json={"email": "admin@example.com", "password": PASSWORD, "role": "SYSTEM_ADMIN"})
    assert r.status_code == 200, r.text
    # Someone who signed up with that e-mail first is not promoted.
    client.post("/api/auth/register", json={"email": "doc@example.com", "full_name": "Dana", "password": PASSWORD})
    assert ensure_admin(url, "doc@example.com", "admin", PASSWORD) == "not created: doc@example.com is already a DOCTOR account"


def test_a_demo_doctor_is_verified_at_start_up_without_a_licence(tmp_path):
    from liversira_api.identity.demo_verify import demo_verify_all
    from liversira_api.migrate import upgrade_database

    url = f"sqlite:///{tmp_path / 'demo.db'}"
    upgrade_database(url)
    client = TestClient(create_app(Settings(database_url=url, jwt_secret=SECRET), FakeModels()))
    assert "no doctor account" in demo_verify_all(url, "doc@example.com")[0]
    token = client.post("/api/auth/register", json={"email": "doc@example.com", "full_name": "Dana",
                                                     "password": PASSWORD}).json()["access_token"]
    client.post("/api/auth/register", json={"email": "pat@example.com", "full_name": "Pat", "password": PASSWORD,
                                            "role": "PATIENT"})
    assert demo_verify_all(url, " doc@example.com , pat@example.com") == [
        "doc@example.com: verified (demo)",
        "pat@example.com: no doctor account with this e-mail yet (sign up as a doctor, then restart)"]
    assert demo_verify_all(url, "doc@example.com") == ["doc@example.com: already verified"]
    profile = client.get("/api/doctor/profile", headers={"Authorization": f"Bearer {token}"}).json()
    assert profile["verification_status"] == "APPROVED" and profile["license_number"].startswith("DEMO-")
    assert [h["event"] for h in profile["history"]] == ["submit", "approve"]
