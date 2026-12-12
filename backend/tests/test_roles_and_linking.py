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
