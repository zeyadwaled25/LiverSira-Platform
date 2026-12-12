"""Slice 4: doctor profiles and the verification state machine (synthetic data)."""

import pytest

pytest.importorskip("fastapi")

from sqlalchemy import select  # noqa: E402
from test_identity import admin_client, sign_up  # noqa: E402
from test_cases import FakeModels, SECRET  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.identity.doctor import TRANSITIONS, TransitionError, transition  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import DoctorProfile, DoctorVerification, ImmutableRecordError  # noqa: E402

PROFILE = {"license_number": "EMS-123456", "license_authority": "Egyptian Medical Syndicate",
           "specialty": "Hepatology", "institution": "Synthetic Liver Centre"}


def setup(**settings):
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, **settings), FakeModels())
    doctor = sign_up(app, "doc@example.com", "Dr Synthetic")
    admin = admin_client(app)
    return app, doctor, admin, doctor.get("/api/auth/me").json()["id"]


def test_full_verification_flow_is_recorded():
    app, doctor, admin, doctor_id = setup()
    assert doctor.get("/api/doctor/profile").json()["verification_status"] == "NOT_SUBMITTED"
    assert doctor.post("/api/doctor/profile/submit").status_code == 409  # nothing to submit yet
    assert doctor.put("/api/doctor/profile", json=PROFILE).status_code == 200
    r = doctor.post("/api/doctor/profile/submit")
    assert r.json()["verification_status"] == "PENDING"
    queue = admin.get("/api/admin/verifications").json()
    assert queue["total"] == 1 and queue["items"][0]["full_name"] == "Dr Synthetic"

    r = admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "approve", "reason": "ok"})
    assert r.status_code == 422  # reason too short
    r = admin.post(f"/api/admin/verifications/{doctor_id}/decision",
                   json={"decision": "approve", "reason": "Synthetic licence checked"})
    assert r.status_code == 200 and r.json()["verification_status"] == "APPROVED"
    me = doctor.get("/api/auth/me").json()
    assert me["verification_status"] == "APPROVED"
    history = doctor.get("/api/doctor/profile").json()["history"]
    assert [(h["event"], h["to_status"]) for h in history] == [("submit", "PENDING"), ("approve", "APPROVED")]
    assert history[1]["reason"] == "Synthetic licence checked"
    trail = admin.get("/api/admin/audit?action=doctor.verification_approve").json()
    assert trail["total"] == 1


def test_only_an_admin_decides_and_never_about_themselves():
    app, doctor, admin, doctor_id = setup()
    doctor.put("/api/doctor/profile", json=PROFILE)
    doctor.post("/api/doctor/profile/submit")
    body = {"decision": "approve", "reason": "self approval"}
    assert doctor.post(f"/api/admin/verifications/{doctor_id}/decision", json=body).status_code == 403
    assert doctor.get("/api/admin/verifications").status_code == 403
    admin_id = admin.get("/api/auth/me").json()["id"]
    assert admin.post(f"/api/admin/verifications/{admin_id}/decision", json=body).status_code in (403, 409)
    assert admin.get("/api/doctor/profile").status_code == 403  # admins have no doctor profile


def test_rejected_then_resubmitted_and_wrong_transitions_are_refused():
    app, doctor, admin, doctor_id = setup()
    doctor.put("/api/doctor/profile", json=PROFILE)
    assert admin.post(f"/api/admin/verifications/{doctor_id}/decision",
                      json={"decision": "approve", "reason": "not pending yet"}).status_code == 409
    doctor.post("/api/doctor/profile/submit")
    admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "reject", "reason": "unreadable"})
    assert doctor.get("/api/auth/me").json()["verification_status"] == "REJECTED"
    assert doctor.post("/api/doctor/profile/submit").json()["verification_status"] == "PENDING"


def test_changing_credentials_sends_an_approved_doctor_back_to_review():
    app, doctor, admin, doctor_id = setup()
    doctor.put("/api/doctor/profile", json=PROFILE)
    doctor.post("/api/doctor/profile/submit")
    admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "approve", "reason": "fine"})
    r = doctor.put("/api/doctor/profile", json={**PROFILE, "institution": "Another synthetic centre"})
    assert r.json()["verification_status"] == "APPROVED"  # not a credential
    r = doctor.put("/api/doctor/profile", json={**PROFILE, "license_number": "EMS-999999"})
    assert r.json()["verification_status"] == "PENDING"
    assert r.json()["history"][-1]["event"] == "credential_change"


def test_reverification_can_be_turned_off():
    app, doctor, admin, doctor_id = setup(reverify_on_credential_change=False)
    doctor.put("/api/doctor/profile", json=PROFILE)
    doctor.post("/api/doctor/profile/submit")
    admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "approve", "reason": "fine"})
    r = doctor.put("/api/doctor/profile", json={**PROFILE, "license_number": "EMS-999999"})
    assert r.json()["verification_status"] == "APPROVED"


def test_revoke_and_state_machine_table():
    app, doctor, admin, doctor_id = setup()
    doctor.put("/api/doctor/profile", json=PROFILE)
    doctor.post("/api/doctor/profile/submit")
    admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "approve", "reason": "fine"})
    r = admin.post(f"/api/admin/verifications/{doctor_id}/decision", json={"decision": "revoke", "reason": "expired"})
    assert r.json()["verification_status"] == "REVOKED"
    profile = DoctorProfile(license_number="x", license_authority="y", specialty="z", verification_status="APPROVED")
    with pytest.raises(TransitionError):
        transition(profile, "approve", 1)
    assert set(TRANSITIONS) == {"submit", "approve", "reject", "revoke", "credential_change"}


def test_verification_history_is_append_only():
    app, doctor, admin, doctor_id = setup()
    doctor.put("/api/doctor/profile", json=PROFILE)
    doctor.post("/api/doctor/profile/submit")
    with app.state.database.sessions() as db:
        row = db.scalar(select(DoctorVerification))
        row.reason = "edited"
        with pytest.raises(ImmutableRecordError):
            db.commit()


def test_profile_input_is_validated():
    app, doctor, admin, doctor_id = setup()
    assert doctor.put("/api/doctor/profile", json={**PROFILE, "verification_status": "APPROVED"}).status_code == 422
    assert doctor.put("/api/doctor/profile", json={**PROFILE, "license_number": "1"}).status_code == 422
