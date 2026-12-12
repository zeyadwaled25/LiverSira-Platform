"""Role-aware sign-in, patient sign-up, linking a doctor to a patient's account, and the doctor's dashboard."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from test_care_links import VERSION, linked, setup, verified_doctor  # noqa: E402
from test_cases import C1, FakeModels, SECRET, post_case  # noqa: E402
from test_identity import PASSWORD, actions, sign_up  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402


def patient_sign_up(app, email="pat@example.com", name="Synthetic Patient B"):
    client = TestClient(app)
    r = client.post("/api/auth/register", json={"email": email, "full_name": name, "password": PASSWORD,
                                                "role": "PATIENT"})
    assert r.status_code == 201, r.text
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


def login(app, email, role=None):
    body = {"email": email, "password": PASSWORD} | ({"role": role} if role else {})
    return TestClient(app).post("/api/auth/login", json=body)


def test_each_account_type_signs_in_through_its_own_door():
    app, admin, doctor = setup()
    patient_sign_up(app)
    assert login(app, "doc@example.com", "DOCTOR").status_code == 200
    assert login(app, "pat@example.com", "PATIENT").json()["user"]["role"] == "PATIENT"
    assert login(app, "admin@example.com", "SYSTEM_ADMIN").status_code == 200
    assert login(app, "doc@example.com").status_code == 200  # no choice: any type (API clients)
    r = login(app, "pat@example.com", "DOCTOR")
    assert r.status_code == 403
    assert r.json()["detail"]["code"] == "wrong_role" and r.json()["detail"]["role"] == "PATIENT"
    assert login(app, "doc@example.com", "SYSTEM_ADMIN").json()["detail"]["role"] == "DOCTOR"
    # A wrong password says nothing about the account's type.
    r = TestClient(app).post("/api/auth/login", json={"email": "pat@example.com", "password": "nope12345",
                                                      "role": "DOCTOR"})
    assert r.status_code == 401
    assert ("auth.login", "denied") in actions(admin)


def test_a_patient_signs_up_with_a_record_and_no_case_screens():
    app, admin, doctor = setup()
    patient = patient_sign_up(app)
    me = patient.get("/api/auth/me").json()
    assert me["role"] == "PATIENT" and "cases:create_research" not in me["capabilities"]
    record = patient.get("/api/me/patient").json()
    assert record["public_ref"].startswith("P-") and record["display_name"] == "Synthetic Patient B"
    assert patient.get("/api/me/care-links").json() == []
    assert patient.get("/api/cases").status_code == 403 and patient.get("/api/dashboard").status_code == 403
    # Nobody signs up as an administrator.
    r = TestClient(app).post("/api/auth/register", json={"email": "x@example.com", "full_name": "X",
                                                         "password": PASSWORD, "role": "SYSTEM_ADMIN"})
    assert r.status_code == 422


def test_patient_sign_up_is_closed_when_the_patient_features_are_off():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, phase2_registry=False), FakeModels())
    r = TestClient(app).post("/api/auth/register", json={"email": "p@example.com", "full_name": "P",
                                                         "password": PASSWORD, "role": "PATIENT"})
    assert r.status_code == 403


def test_a_doctor_links_to_a_patient_account_and_the_patient_accepts():
    app, admin, doctor = setup()
    patient = patient_sign_up(app)
    assert doctor.post("/api/patients/link", json={"email": "nobody@example.com"}).status_code == 404
    assert doctor.post("/api/patients/link", json={"email": "doc@example.com"}).status_code == 404  # not a patient
    r = doctor.post("/api/patients/link", json={"email": "PAT@example.com"})
    assert r.status_code == 201, r.text
    row = r.json()
    assert row["link"]["status"] == "INVITED" and row["access"] is False and row["has_account"] is True
    assert doctor.post("/api/patients/link", json={"email": "pat@example.com"}).status_code == 409
    assert doctor.get(f"/api/patients/{row['id']}").status_code == 404  # no access before the answer

    links = patient.get("/api/me/care-links").json()
    assert [(link["status"], link["doctor_name"], link["doctor_verified"]) for link in links] == [
        ("INVITED", "Dr doc", True)]
    link_id = links[0]["id"]
    bad = patient.post(f"/api/me/care-links/{link_id}/accept", json={"consent": False, "consent_version": VERSION})
    assert bad.status_code == 422
    r = patient.post(f"/api/me/care-links/{link_id}/accept", json={"consent": True, "consent_version": VERSION})
    assert r.status_code == 200 and r.json()["status"] == "ACTIVE"
    assert patient.get("/api/me/consents").json()["current"]["care_link_access"] == "GRANTED"
    assert doctor.get(f"/api/patients/{row['id']}").json()["access"] is True
    assert doctor.post("/api/patients/link", json={"email": "pat@example.com"}).status_code == 409

    # The doctor files a case for the patient and finds it under the patient.
    r = doctor.post("/api/cases", files={"image": ("a.png", _scan(), "image/png")},
                    data={"patient_id": str(row["id"]), "report_text": C1, "same_exam": "true"})
    assert r.status_code == 201, r.text
    research = post_case(doctor, None).json()
    only = doctor.get(f"/api/cases?patient_id={row['id']}").json()
    assert [c["id"] for c in only["items"]] == [r.json()["id"]] and research["id"] != r.json()["id"]


def test_a_patient_declines_a_request_and_another_doctor_is_separate():
    app, admin, doctor = setup()
    patient = patient_sign_up(app)
    other = verified_doctor(app, admin, "other@example.com")
    doctor.post("/api/patients/link", json={"email": "pat@example.com"})
    other.post("/api/patients/link", json={"email": "pat@example.com"})
    links = {link["doctor_name"]: link["id"] for link in patient.get("/api/me/care-links").json()}
    assert patient.post(f"/api/me/care-links/{links['Dr doc']}/decline").json()["status"] == "DECLINED"
    assert patient.post(f"/api/me/care-links/{links['Dr doc']}/decline").status_code == 409
    # A patient cannot answer someone else's link.
    stranger = patient_sign_up(app, "stranger@example.com")
    assert stranger.post(f"/api/me/care-links/{links['Dr other']}/decline").status_code == 404
    # The declined doctor may ask again.
    assert doctor.post("/api/patients/link", json={"email": "pat@example.com"}).status_code == 201


def test_unverified_doctors_cannot_link():
    app, admin, doctor = setup()
    patient_sign_up(app)
    r = sign_up(app, "new@example.com").post("/api/patients/link", json={"email": "pat@example.com"})
    assert r.status_code == 403


def test_the_dashboard_counts_only_what_the_doctor_may_open():
    app, admin, doctor = setup()
    empty = doctor.get("/api/dashboard").json()
    assert empty["cases_total"] == 0 and empty["recent"] == [] and empty["verification_status"] == "APPROVED"
    post_case(doctor, C1)
    post_case(doctor, "FINDINGS: No focal liver lesion is seen.\nIMPRESSION: Normal liver ultrasound.")
    patient_id, link_id, patient = linked(app, doctor)
    doctor.post("/api/patients", json={"display_name": "Synthetic C", "synthetic": True})  # waiting invitation
    other = sign_up(app, "other@example.com")
    post_case(other, C1)
    d = doctor.get("/api/dashboard").json()
    assert d["cases_total"] == 2 and d["cases_this_week"] == 2 and d["cases_flagged"] == 1
    assert d["cases_to_review"] == 2 and d["patients_linked"] == 1 and d["requests_waiting"] == 1
    assert len(d["recent"]) == 2
    case_id = d["recent"][0]["id"]
    flags = doctor.get(f"/api/cases/{case_id}/review").json()["flag_codes"]
    doctor.post(f"/api/cases/{case_id}/reviews", json={"acknowledged_flags": flags, "interpretation": "Synthetic",
                                                       "next_action": "none"})
    assert doctor.get("/api/dashboard").json()["cases_to_review"] == 1
    assert other.get("/api/dashboard").json()["cases_total"] == 1
    assert admin.get("/api/dashboard").status_code == 403


def _scan():
    from test_cases import scan_bytes

    return scan_bytes()


# ── review follow-ups: the environment default, CareLink guarantees, re-verification ──

def test_patient_features_are_on_in_development_and_off_in_production_unless_set():
    from liversira_api.config import load_settings

    prod = {"LIVERSIRA_ENV": "production", "LIVERSIRA_JWT_SECRET": "x" * 40}
    assert Settings().phase2_registry is True and Settings(environment="production").phase2_registry is False
    assert load_settings({"LIVERSIRA_JWT_SECRET": "x" * 40}).phase2_registry is True
    assert load_settings(prod).phase2_registry is False
    assert load_settings(prod | {"LIVERSIRA_PHASE2_REGISTRY": "true"}).phase2_registry is True
    assert load_settings({"LIVERSIRA_PHASE2_REGISTRY": "false"}).phase2_registry is False


def _linked_by_email(app, doctor, email="pat@example.com"):
    patient = patient_sign_up(app, email)
    row = doctor.post("/api/patients/link", json={"email": email}).json()
    link_id = patient.get("/api/me/care-links").json()[0]["id"]
    r = patient.post(f"/api/me/care-links/{link_id}/accept", json={"consent": True, "consent_version": VERSION})
    assert r.status_code == 200, r.text
    return patient, row["id"], link_id


def test_an_email_request_keeps_no_token_and_expires():
    from datetime import timedelta

    from liversira_api.identity.patients import now
    from liversira_api.models import CareLink

    app, admin, doctor = setup()
    patient = patient_sign_up(app)
    doctor.post("/api/patients/link", json={"email": "pat@example.com"})
    with app.state.database.sessions() as db:
        link = db.scalars(__import__("sqlalchemy").select(CareLink)).one()
        assert link.invite_token_hash is None and link.status == "INVITED"
        link.invite_expires_at = now() - timedelta(minutes=1)
        db.commit()
        link_id = link.id
    r = patient.post(f"/api/me/care-links/{link_id}/accept", json={"consent": True, "consent_version": VERSION})
    assert r.status_code == 409
    assert patient.get("/api/me/care-links").json()[0]["status"] == "EXPIRED"


def test_revoking_stops_access_to_the_patient_and_their_cases_at_once():
    app, admin, doctor = setup()
    patient, patient_id, link_id = _linked_by_email(app, doctor)
    case = doctor.post("/api/cases", files={"image": ("a.png", _scan(), "image/png")},
                       data={"patient_id": str(patient_id)}).json()
    assert doctor.get(f"/api/cases/{case['id']}").status_code == 200
    assert patient.post(f"/api/me/care-links/{link_id}/revoke", json={}).json()["status"] == "REVOKED"
    assert doctor.get(f"/api/patients/{patient_id}").status_code == 404
    assert doctor.get(f"/api/cases/{case['id']}").status_code == 404
    assert doctor.get("/api/cases").json()["total"] == 0
    assert doctor.get("/api/dashboard").json()["patients_linked"] == 0
    r = doctor.post("/api/cases", files={"image": ("a.png", _scan(), "image/png")},
                    data={"patient_id": str(patient_id)})
    assert r.status_code == 404  # no new case for them either


def test_every_linked_doctor_reads_the_patients_whole_history_but_only_the_filer_changes_a_case():
    """Decision of 2026-12-12: a patient's history follows the patient to each doctor they link to, with
    consent (v2). The case stays the filing doctor's: the others read it, they do not review or delete it."""
    app, admin, doctor = setup()
    other = verified_doctor(app, admin, "other@example.com")
    patient, patient_id, link_id = _linked_by_email(app, doctor)
    case = doctor.post("/api/cases", files={"image": ("a.png", _scan(), "image/png")},
                       data={"patient_id": str(patient_id)}).json()
    assert case["doctor_name"] and case["doctor_user_id"]
    # Before the patient accepts the second doctor: nothing.
    other.post("/api/patients/link", json={"email": "pat@example.com"})
    assert other.get(f"/api/cases/{case['id']}").status_code == 404
    second = [link for link in patient.get("/api/me/care-links").json() if link["id"] != link_id][0]
    patient.post(f"/api/me/care-links/{second['id']}/accept", json={"consent": True, "consent_version": VERSION})

    # Accepted: the whole history, read only.
    shown = other.get(f"/api/cases/{case['id']}")
    assert shown.status_code == 200 and shown.json()["doctor_user_id"] == case["doctor_user_id"]
    assert other.get(f"/api/cases/{case['id']}/image").status_code == 200
    assert other.get(f"/api/cases/{case['id']}/review").status_code == 200
    history = other.get(f"/api/cases?patient_id={patient_id}").json()
    assert [c["id"] for c in history["items"]] == [case["id"]]
    assert other.get("/api/cases").json()["total"] == 0  # not in their own History or counts
    assert other.get("/api/dashboard").json()["cases_total"] == 0
    review = {"acknowledged_flags": [], "interpretation": "Synthetic", "next_action": "follow_up"}
    assert other.post(f"/api/cases/{case['id']}/reviews", json=review).status_code == 404
    assert other.delete(f"/api/cases/{case['id']}").status_code == 404
    assert ("case.view_shared", "success") in actions(other)

    # A case the second doctor files is visible to the first one the same way.
    mine = other.post("/api/cases", files={"image": ("b.png", _scan(), "image/png")},
                      data={"patient_id": str(patient_id)}).json()
    assert doctor.get(f"/api/cases/{mine['id']}").status_code == 200

    # The patient revokes the second doctor: the history closes to them at once; the case stays the first doctor's.
    assert patient.post(f"/api/me/care-links/{second['id']}/revoke", json={}).status_code == 200
    assert other.get(f"/api/cases/{case['id']}").status_code == 404
    assert other.get(f"/api/cases?patient_id={patient_id}").json()["total"] == 0
    assert doctor.get(f"/api/cases/{case['id']}").status_code == 200


def test_a_consent_given_on_the_old_text_does_not_share_the_history_until_given_again():
    from liversira_api.models import ConsentRecord, PatientProfile

    app, admin, doctor = setup()
    other = verified_doctor(app, admin, "other@example.com")
    patient, patient_id, link_id = _linked_by_email(app, doctor)
    case = doctor.post("/api/cases", files={"image": ("a.png", _scan(), "image/png")},
                       data={"patient_id": str(patient_id)}).json()
    other.post("/api/patients/link", json={"email": "pat@example.com"})
    second = [link for link in patient.get("/api/me/care-links").json() if link["id"] != link_id][0]
    # The patient's newest consent is on v1, which did not mention other doctors.
    with app.state.database.sessions() as db:
        profile = db.get(PatientProfile, patient_id)
        db.add(ConsentRecord(patient=profile, purpose="care_link_access", version="v1-draft", status="GRANTED",
                             method="portal", recorded_by_user_id=profile.user_id))
        db.commit()
    with app.state.database.sessions() as db:
        from liversira_api.policies.patients import shares_history

        assert not shares_history(db.get(PatientProfile, patient_id))
    # Accepting asks the current text again, and records it: the history is then shared.
    r = patient.post(f"/api/me/care-links/{second['id']}/accept", json={"consent": True, "consent_version": VERSION})
    assert r.status_code == 200, r.text
    assert other.get(f"/api/cases/{case['id']}").status_code == 200


def test_a_doctor_cannot_verify_themselves_and_credential_changes_go_back_to_review():
    app, admin, doctor = setup()
    patient, patient_id, _ = _linked_by_email(app, doctor)
    profile = doctor.get("/api/doctor/profile").json()
    fields = {k: profile[k] for k in ("license_number", "license_authority", "specialty", "institution")}
    assert doctor.put("/api/doctor/profile", json=fields | {"verification_status": "APPROVED"}).status_code == 422
    me = doctor.get("/api/auth/me").json()
    assert doctor.post(f"/api/admin/verifications/{me['id']}/decision",
                       json={"decision": "approve", "reason": "approving myself"}).status_code == 403
    # A new licence number: back to PENDING, and patient access pauses until an admin approves again.
    r = doctor.put("/api/doctor/profile", json=fields | {"license_number": "EG-99999"})
    assert r.status_code == 200 and r.json()["verification_status"] == "PENDING"
    assert doctor.get(f"/api/patients/{patient_id}").status_code == 404
    assert "patients:invite" not in doctor.get("/api/auth/me").json()["capabilities"]
    assert doctor.post("/api/doctor/profile/submit").status_code == 409  # already waiting: no shortcut
    admin.post(f"/api/admin/verifications/{me['id']}/decision", json={"decision": "approve", "reason": "re-checked licence"})
    assert doctor.get(f"/api/patients/{patient_id}").json()["access"] is True
