"""Slice 5: patients, invitations, care links and consent (Phase 2, synthetic data only)."""

from datetime import timedelta

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from test_cases import FakeModels, SECRET  # noqa: E402
from test_identity import PASSWORD, actions, admin_client, sign_up  # noqa: E402
from test_verification import PROFILE  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.identity.patients import now  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import CareLink, ConsentRecord, ImmutableRecordError  # noqa: E402

PATIENT = {"display_name": "Synthetic Patient A", "birth_year": 1970, "sex": "female", "synthetic": True}
from liversira_api.policies.patients import CONSENT_VERSION as VERSION  # noqa: E402


def verified_doctor(app, admin, email="doc@example.com"):
    doctor = sign_up(app, email, "Dr " + email.split("@")[0])
    doctor_id = doctor.get("/api/auth/me").json()["id"]
    doctor.put("/api/doctor/profile", json=PROFILE)
    doctor.post("/api/doctor/profile/submit")
    r = admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "approve", "reason": "synthetic"})
    assert r.status_code == 200, r.text
    return doctor


def setup(phase2=True):
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, phase2_registry=phase2), FakeModels())
    admin = admin_client(app)
    return app, admin, verified_doctor(app, admin)


def claim(app, token, email="patient@example.com", **extra):
    client = TestClient(app)
    body = {"token": token, "email": email, "full_name": "Synthetic Patient A", "password": PASSWORD,
            "consent": True, "consent_version": VERSION, **extra}
    r = client.post("/api/care/invitations/claim", json=body)
    if r.status_code == 201:
        client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client, r


def invited(app, doctor):
    r = doctor.post("/api/patients", json=PATIENT)
    assert r.status_code == 201, r.text
    return r.json()


def linked(app, doctor):
    inv = invited(app, doctor)
    patient, r = claim(app, inv["invite_token"])
    assert r.status_code == 201, r.text
    return inv["patient"]["id"], inv["patient"]["link"]["id"], patient


def test_everything_is_hidden_while_phase2_is_off():
    app, admin, doctor = setup(phase2=False)
    assert doctor.post("/api/patients", json=PATIENT).status_code == 404
    assert doctor.get("/api/patients").status_code == 404
    assert TestClient(app).post("/api/care/invitations/claim", json={}).status_code == 404
    assert "patients:invite" not in doctor.get("/api/auth/me").json()["capabilities"]


def test_only_a_verified_doctor_invites_and_only_synthetic_patients():
    app, admin, doctor = setup()
    assert doctor.post("/api/patients", json={**PATIENT, "synthetic": False}).status_code == 422
    unverified = sign_up(app, "new@example.com")
    r = unverified.post("/api/patients", json=PATIENT)
    assert r.status_code == 403 and "verification" in r.json()["detail"]
    assert admin.post("/api/patients", json=PATIENT).status_code == 403
    inv = invited(app, doctor)
    assert inv["patient"]["public_ref"].startswith("P-") and inv["patient"]["link"]["status"] == "INVITED"
    assert inv["patient"]["access"] is False  # not before the patient accepts
    with app.state.database.sessions() as db:
        link = db.get(CareLink, inv["patient"]["link"]["id"])
        assert link.invite_token_hash and inv["invite_token"] not in link.invite_token_hash  # only the hash


def test_claim_creates_a_patient_account_with_consent_and_opens_access():
    app, admin, doctor = setup()
    inv = invited(app, doctor)
    preview = TestClient(app).post("/api/care/invitations/preview", json={"token": inv["invite_token"]}).json()
    assert preview["doctor_name"] == "Dr doc" and preview["consent_version"] == VERSION
    _, r = claim(app, inv["invite_token"], consent=False)
    assert r.status_code == 422
    patient, r = claim(app, inv["invite_token"])
    assert r.status_code == 201 and r.json()["user"]["role"] == "PATIENT"
    me = patient.get("/api/auth/me").json()
    assert "patient:manage_consent" in me["capabilities"]
    pid = inv["patient"]["id"]
    assert doctor.get(f"/api/patients/{pid}").json()["access"] is True
    assert doctor.get("/api/patients").json()[0]["consent"] == "GRANTED"
    links = patient.get("/api/me/care-links").json()
    assert links[0]["status"] == "ACTIVE" and links[0]["doctor_name"] == "Dr doc"
    # the token is used once
    _, again = claim(app, inv["invite_token"], email="other@example.com")
    assert again.status_code == 404
    assert ("care_invitation.claim", "success") in actions(doctor)


def test_cross_patient_and_cross_doctor_guessing_is_a_404():
    app, admin, doctor = setup()
    pid, _, patient = linked(app, doctor)
    other = verified_doctor(app, admin, "other@example.com")
    assert other.get(f"/api/patients/{pid}").status_code == 404
    assert other.get("/api/patients/99999").status_code == 404
    assert other.get("/api/patients").json() == []
    assert patient.get(f"/api/patients/{pid}").status_code == 404  # patients use /api/me
    assert admin.get(f"/api/patients/{pid}").status_code == 404  # admins see no patient content
    assert ("patient.read", "denied") in actions(doctor)
    # a second patient cannot see or revoke the first patient's links
    inv2 = invited(app, doctor)
    patient2, _ = claim(app, inv2["invite_token"], email="p2@example.com")
    link_id = patient.get("/api/me/care-links").json()[0]["id"]
    assert patient2.post(f"/api/me/care-links/{link_id}/revoke", json={}).status_code == 404
    assert other.post(f"/api/care-links/{link_id}/end", json={}).status_code == 404


def test_revoked_ended_and_expired_links_deny_at_once():
    app, admin, doctor = setup()
    pid, link_id, patient = linked(app, doctor)
    r = patient.post(f"/api/me/care-links/{link_id}/revoke", json={"reason": "second opinion"})
    assert r.status_code == 200 and r.json()["status"] == "REVOKED"
    assert doctor.get(f"/api/patients/{pid}").status_code == 404
    assert doctor.post(f"/api/care-links/{link_id}/end", json={}).status_code == 409

    # the doctor invites again; the signed-in patient accepts; then the doctor ends care
    r = doctor.post(f"/api/patients/{pid}/invitation")
    assert r.status_code == 200
    token = r.json()["invite_token"]
    assert doctor.post(f"/api/patients/{pid}/invitation").status_code == 409  # one open invitation
    r = patient.post("/api/care/invitations/accept", json={"token": token, "consent": True, "consent_version": VERSION})
    assert r.status_code == 200 and r.json()["status"] == "ACTIVE"
    assert doctor.get(f"/api/patients/{pid}").status_code == 200
    new_link = r.json()["id"]
    assert doctor.post(f"/api/care-links/{new_link}/end", json={"reason": "discharged"}).json()["status"] == "ENDED"
    assert doctor.get(f"/api/patients/{pid}").status_code == 404

    # an invitation past its date expires when read
    inv = invited(app, doctor)
    with app.state.database.sessions() as db:
        link = db.get(CareLink, inv["patient"]["link"]["id"])
        link.invite_expires_at = now() - timedelta(minutes=1)
        db.commit()
    _, r = claim(app, inv["invite_token"], email="late@example.com")
    assert r.status_code == 404
    with app.state.database.sessions() as db:
        assert db.get(CareLink, inv["patient"]["link"]["id"]).status == "EXPIRED"


def test_declined_and_cancelled_invitations():
    app, admin, doctor = setup()
    inv = invited(app, doctor)
    assert TestClient(app).post("/api/care/invitations/decline", json={"token": inv["invite_token"]}).status_code == 204
    _, r = claim(app, inv["invite_token"])
    assert r.status_code == 404
    inv2 = invited(app, doctor)
    link_id = inv2["patient"]["link"]["id"]
    assert doctor.post(f"/api/care-links/{link_id}/cancel").json()["status"] == "CANCELLED"
    _, r = claim(app, inv2["invite_token"])
    assert r.status_code == 404


def test_consent_withdrawal_stops_access_and_is_append_only():
    app, admin, doctor = setup()
    pid, _, patient = linked(app, doctor)
    r = patient.post("/api/me/consents", json={"status": "WITHDRAWN"})
    assert r.status_code == 201 and r.json()["current"]["care_link_access"] == "WITHDRAWN"
    assert doctor.get(f"/api/patients/{pid}").status_code == 404
    assert doctor.get("/api/patients").json()[0]["access"] is False
    assert patient.post("/api/me/consents", json={"status": "WITHDRAWN"}).status_code == 409
    assert patient.post("/api/me/consents", json={"status": "GRANTED", "version": "v0"}).status_code == 409
    assert patient.post("/api/me/consents", json={"status": "GRANTED"}).status_code == 201
    assert doctor.get(f"/api/patients/{pid}").status_code == 200
    history = patient.get("/api/me/consents").json()["history"]
    assert [h["status"] for h in history] == ["GRANTED", "WITHDRAWN", "GRANTED"]
    with app.state.database.sessions() as db:
        row = db.scalars(select(ConsentRecord)).first()
        row.status = "WITHDRAWN"
        with pytest.raises(ImmutableRecordError):
            db.commit()


def test_a_revoked_doctor_loses_access_and_a_doctor_cannot_use_patient_routes():
    app, admin, doctor = setup()
    pid, _, _ = linked(app, doctor)
    doctor_id = doctor.get("/api/auth/me").json()["id"]
    assert doctor.get("/api/me/care-links").status_code == 403
    admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "revoke", "reason": "synthetic test"})
    assert doctor.get(f"/api/patients/{pid}").status_code == 404
    assert doctor.post("/api/patients", json=PATIENT).status_code == 403
