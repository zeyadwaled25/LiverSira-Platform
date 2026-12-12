"""Slice 6: clinical review, decisions, patient reports and the patient-safe projection."""

import json

import pytest

pytest.importorskip("fastapi")

from sqlalchemy import select  # noqa: E402
from test_care_links import PATIENT, claim, verified_doctor  # noqa: E402
from test_cases import C4, FakeModels, SECRET, image_bytes  # noqa: E402
from test_identity import admin_client, sign_up  # noqa: E402

from liversira_api.ai import contracts  # noqa: E402
from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import ClinicalReview, ImmutableRecordError, ReportRevision  # noqa: E402


def world(models=None, phase2=True):
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, phase2_registry=phase2),
                     models or FakeModels())
    admin = admin_client(app)
    doctor = verified_doctor(app, admin)
    inv = doctor.post("/api/patients", json=PATIENT).json()
    patient, r = claim(app, inv["invite_token"])
    assert r.status_code == 201, r.text
    return app, admin, doctor, patient, inv["patient"]["id"]


def new_case(client, patient_id=None, report=C4):
    data = {"same_exam": "true", "liver_confirmed": "true", "deidentified_confirmed": "true"}
    if report:
        data["report_text"] = report
    if patient_id is not None:
        data["patient_id"] = str(patient_id)
    return client.post("/api/cases", files={"image": ("scan.png", image_bytes(), "image/png")}, data=data)


def review(client, case_id, flags, action="follow_up"):
    return client.post(f"/api/cases/{case_id}/reviews",
                       json={"acknowledged_flags": flags, "interpretation": "Synthetic review", "next_action": action})


def test_a_private_research_case_can_be_reviewed_without_phase2():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, phase2_registry=False), FakeModels())
    doctor = sign_up(app, "doc@example.com")
    case = new_case(doctor).json()
    state = doctor.get(f"/api/cases/{case['id']}/review").json()
    assert state["review_state"] == "NOT_STARTED" and state["flag_codes"]  # C4 + HCC disagree
    assert review(doctor, case["id"], ["no-such-flag"]).status_code == 422
    r = review(doctor, case["id"], state["flag_codes"])
    assert r.status_code == 201 and r.json()["review_state"] == "REVIEWED"
    assert doctor.get(f"/api/cases/{case['id']}").json()["review_state"] == "REVIEWED"
    r = doctor.post(f"/api/cases/{case['id']}/decisions", json={"kind": "FOLLOW_UP", "rationale": "Synthetic"})
    assert r.status_code == 201 and r.json()["decisions"][0]["kind"] == "FOLLOW_UP"
    # no patient report on a research case, and the Phase 2 routes are hidden
    assert doctor.post(f"/api/cases/{case['id']}/patient-report/revisions", json={"body": "x"}).status_code == 404
    other = sign_up(app, "other@example.com")
    assert other.get(f"/api/cases/{case['id']}/review").status_code == 404
    assert review(other, case["id"], []).status_code == 404
    with app.state.database.sessions() as db:
        row = db.scalars(select(ClinicalReview)).first()
        row.interpretation = "changed"
        with pytest.raises(ImmutableRecordError):
            db.commit()


def test_a_patient_case_needs_care_access_and_research_cases_take_no_patient():
    app, admin, doctor, patient, pid = world()
    other = verified_doctor(app, admin, "other@example.com")
    assert new_case(other, pid).status_code == 404  # no care link
    r = new_case(doctor, pid)
    assert r.status_code == 201 and r.json()["patient_id"] == pid
    case = r.json()
    assert case["case_type"] == "patient" and case["expires_at"] is None
    assert doctor.delete(f"/api/cases/{case['id']}").status_code == 403  # a clinical record
    # once the patient withdraws consent, the doctor loses the case (404 and out of the list)
    patient.post("/api/me/consents", json={"status": "WITHDRAWN"})
    assert doctor.get(f"/api/cases/{case['id']}").status_code == 404
    assert doctor.get(f"/api/cases/{case['id']}/review").status_code == 404
    assert all(c["id"] != case["id"] for c in doctor.get("/api/cases").json()["items"])
    assert new_case(doctor, pid).status_code == 404
    patient.post("/api/me/consents", json={"status": "GRANTED"})
    assert doctor.get(f"/api/cases/{case['id']}").status_code == 200


def test_publishing_needs_a_review_that_acknowledges_every_flag_and_patients_see_only_releases():
    app, admin, doctor, patient, pid = world()
    case = new_case(doctor, pid).json()
    cid = case["id"]
    # research cases of the same doctor never reach the patient
    research = new_case(doctor).json()
    assert [e["id"] for e in patient.get("/api/me/examinations").json()] == [cid]
    assert patient.get(f"/api/me/examinations/{research['id']}").status_code == 404

    assert doctor.post(f"/api/cases/{cid}/patient-report/publish").status_code == 409  # nothing written
    r = doctor.post(f"/api/cases/{cid}/patient-report/revisions", json={"body": "Draft text for the patient."})
    assert r.status_code == 201 and r.json()["patient_report"]["status"] == "DRAFT"
    exam = patient.get(f"/api/me/examinations/{cid}").json()
    assert exam["status"] == "IN_PROGRESS" and exam["report"] is None  # drafts are invisible

    r = doctor.post(f"/api/cases/{cid}/patient-report/publish")
    assert r.status_code == 409 and "review_missing" in r.json()["detail"]["blockers"]
    review(doctor, cid, [])  # did not acknowledge the flag
    r = doctor.post(f"/api/cases/{cid}/patient-report/publish")
    assert r.status_code == 409 and r.json()["detail"]["blockers"] == ["flags_not_acknowledged"]
    flags = doctor.get(f"/api/cases/{cid}/review").json()["flag_codes"]
    review(doctor, cid, flags)
    r = doctor.post(f"/api/cases/{cid}/patient-report/publish")
    assert r.status_code == 200 and r.json()["review_state"] == "RELEASED"
    exam = patient.get(f"/api/me/examinations/{cid}").json()
    assert exam["status"] == "REPORT_AVAILABLE"
    assert exam["report"] == {**exam["report"], "body": "Draft text for the patient.", "revision_no": 1,
                              "corrected": False}

    # a correction is a new revision, needs a reason, and shows only once published
    r = doctor.post(f"/api/cases/{cid}/patient-report/revisions", json={"body": "Corrected text."})
    assert r.status_code == 422
    r = doctor.post(f"/api/cases/{cid}/patient-report/revisions",
                    json={"body": "Corrected text.", "reason": "Typo in the segment"})
    assert r.status_code == 201 and len(r.json()["patient_report"]["revisions"]) == 2
    assert patient.get(f"/api/me/examinations/{cid}").json()["report"]["body"] == "Draft text for the patient."
    doctor.post(f"/api/cases/{cid}/patient-report/publish")
    report = patient.get(f"/api/me/examinations/{cid}").json()["report"]
    assert report["body"] == "Corrected text." and report["corrected"] is True
    with app.state.database.sessions() as db:
        rev = db.scalars(select(ReportRevision)).first()
        rev.body = "rewritten"
        with pytest.raises(ImmutableRecordError):
            db.commit()


def test_publish_is_blocked_when_the_image_model_gave_no_result_unless_manual_review_is_recorded():
    app, admin, doctor, patient, pid = world(FakeModels(status="colored"))
    case = new_case(doctor, pid, report=None).json()
    cid = case["id"]
    doctor.post(f"/api/cases/{cid}/patient-report/revisions", json={"body": "Text."})
    review(doctor, cid, doctor.get(f"/api/cases/{cid}/review").json()["flag_codes"])
    r = doctor.post(f"/api/cases/{cid}/patient-report/publish")
    assert r.status_code == 409 and r.json()["detail"]["blockers"] == ["ai_result_unusable_without_manual_review"]
    doctor.post(f"/api/cases/{cid}/decisions",
                json={"kind": "MANUAL_REVIEW", "rationale": "Reviewed the image without the model"})
    assert doctor.post(f"/api/cases/{cid}/patient-report/publish").status_code == 200


# Every key of the AI contract and of the doctor's case view: none may appear in a patient answer.
AI_WORDS = {"label", "decision", "p_hcc", "probability", "probabilities", "threshold", "calibration",
            "model", "model_details", "model_version", "inference", "inferences", "flags", "flag_codes",
            "colored_fraction", "lesion_mentioned", "lesion_count", "pipeline", "pipeline_code", "evidence",
            "image", "output", "provenance", "confidence", "warning", "compared", "notes", "review_state",
            "interpretation", "acknowledged_flags", "next_action", "rationale"}


def _keys(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from _keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from _keys(v)


def _without_times(value):
    if isinstance(value, dict):
        return {k: _without_times(v) for k, v in value.items() if not k.endswith("_at")}
    if isinstance(value, list):
        return [_without_times(v) for v in value]
    return value


def test_patient_answers_contain_no_ai_field_names_or_results():
    app, admin, doctor, patient, pid = world()
    cid = new_case(doctor, pid).json()["id"]
    flags = doctor.get(f"/api/cases/{cid}/review").json()["flag_codes"]
    review(doctor, cid, flags)
    doctor.post(f"/api/cases/{cid}/patient-report/revisions", json={"body": "Your scan was reviewed."})
    doctor.post(f"/api/cases/{cid}/patient-report/publish")
    contract_words = {w for w in dir(contracts) if not w.startswith("_")}
    for path in ("/api/me/examinations", f"/api/me/examinations/{cid}", "/api/me/care-links", "/api/me/consents"):
        body = patient.get(path).json()
        keys = set(_keys(body))
        assert not keys & AI_WORDS, (path, keys & AI_WORDS)
        assert not keys & contract_words, (path, keys & contract_words)
        # Timestamps are left out: their fractions of a second can contain "0.9" (for example 17:32:50.912).
        text = json.dumps(_without_times(body)).lower()
        for word in ("hcc", "hemangioma", "p_hcc", "0.9", "seed", "flag"):
            assert word not in text, (path, word)
    # and the patient cannot reach the doctor's views of the same case
    for path in (f"/api/cases/{cid}", f"/api/cases/{cid}/review", f"/api/cases/{cid}/inferences",
                 f"/api/cases/{cid}/image"):
        assert patient.get(path).status_code in (403, 404), path


def test_history_filters_match_the_dashboard_review_count():
    """"Waiting for your review" on the dashboard and History's review filters count the same cases."""
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET, phase2_registry=False), FakeModels())
    doctor = sign_up(app, "doc@example.com")
    first, second = new_case(doctor).json(), new_case(doctor).json()
    state = doctor.get(f"/api/cases/{first['id']}/review").json()
    assert review(doctor, first["id"], state["flag_codes"]).status_code == 201

    dash = doctor.get("/api/dashboard").json()
    pending = doctor.get("/api/cases", params={"review": "pending"}).json()
    done = doctor.get("/api/cases", params={"review": "done"}).json()
    assert dash["cases_to_review"] == pending["total"] == 1
    assert [c["id"] for c in pending["items"]] == [second["id"]]
    assert [c["id"] for c in done["items"]] == [first["id"]] and done["items"][0]["review_state"] == "REVIEWED"
    week = doctor.get("/api/cases", params={"days": 7}).json()
    assert week["total"] == dash["cases_this_week"] == 2
    assert doctor.get("/api/cases", params={"review": "maybe"}).status_code == 422
