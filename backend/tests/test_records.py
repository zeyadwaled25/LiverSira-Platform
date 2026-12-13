"""The patient's whole record: medical history (procedures, medicines), lab results, comparisons of
examinations and labs, and the status summary (Phase 2, synthetic patients only)."""

from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")

from test_care_links import VERSION, setup, verified_doctor  # noqa: E402
from test_cases import C1, C4, FakeModels, scan_bytes  # noqa: E402
from test_identity import actions  # noqa: E402
from test_roles_and_linking import _linked_by_email  # noqa: E402

from liversira_api.records import compare_value, lab_status  # noqa: E402

TODAY = date.today()


def exam(doctor, patient_id, report=C1):
    data = {"patient_id": str(patient_id), "same_exam": "true"}
    if report:
        data["report_text"] = report
    r = doctor.post("/api/cases", files={"image": ("scan.png", scan_bytes(), "image/png")}, data=data)
    assert r.status_code == 201, r.text
    return r.json()


def labs(doctor, patient_id, days_ago, **values):
    r = doctor.post(f"/api/patients/{patient_id}/labs",
                    json={"taken_on": str(TODAY - timedelta(days=days_ago)), "results": values})
    assert r.status_code == 201, r.text
    return r.json()


def history(doctor, patient_id, **body):
    r = doctor.post(f"/api/patients/{patient_id}/history", json=body)
    assert r.status_code == 201, r.text
    return r.json()


# ---- pure logic -----------------------------------------------------------------------------------

def test_lab_values_are_marked_against_the_usual_range_and_their_trend():
    assert lab_status("alt", 30) == "normal" and lab_status("alt", 90) == "high" and lab_status("albumin", 2.8) == "low"
    assert compare_value("alt", 120, 60)["trend"] == "improved"  # closer to the range
    assert compare_value("alt", 40, 90)["trend"] == "worsened"  # out of the range
    assert compare_value("albumin", 3.4, 2.9)["trend"] == "worsened"  # further below
    assert compare_value("platelets", 200, 202)["trend"] == "stable"
    assert compare_value("platelets", 200, 300)["trend"] == "changed"  # moved inside the range
    row = compare_value("afp", 8, 40)
    assert row["delta"] == 32 and row["delta_percent"] == 400.0 and row["current_status"] == "high"
    assert compare_value("afp", None, 5)["trend"] == "new"


# ---- the API --------------------------------------------------------------------------------------

def test_the_doctor_records_procedures_and_medicines_and_stops_a_medicine():
    app, admin, doctor = setup()
    patient, pid, _link = _linked_by_email(app, doctor)
    mwa = history(doctor, pid, kind="procedure", name="Microwave ablation", detail="Segment VII, 2.5 cm, complete",
                  started_on=str(TODAY - timedelta(days=200)))
    med = history(doctor, pid, kind="medication", name="Sofosbuvir 400 mg", detail="Once daily",
                  started_on=str(TODAY - timedelta(days=60)))
    assert med["active"] is True and mwa["active"] is False and mwa["recorded_by_me"] is True

    record = doctor.get(f"/api/patients/{pid}/record").json()
    assert {e["name"] for e in record["history"]} == {"Microwave ablation", "Sofosbuvir 400 mg"}
    assert [i["kind"] for i in record["timeline"]] == ["medication_start", "procedure"]

    r = doctor.post(f"/api/patients/{pid}/history/{med['id']}/stop", json={"ended_on": str(TODAY)})
    assert r.status_code == 200 and r.json()["active"] is False
    assert doctor.post(f"/api/patients/{pid}/history/{med['id']}/stop",
                       json={"ended_on": str(TODAY)}).status_code == 409
    assert doctor.post(f"/api/patients/{pid}/history/{mwa['id']}/stop",
                       json={"ended_on": str(TODAY)}).status_code == 422  # a procedure does not stop

    # Bad input is refused.
    bad = [{"kind": "surgery", "name": "x"}, {"kind": "procedure", "name": "  "},
           {"kind": "procedure", "name": "RFA", "started_on": str(TODAY + timedelta(days=3))},
           {"kind": "procedure", "name": "RFA", "ended_on": str(TODAY)},
           {"kind": "medication", "name": "x", "started_on": str(TODAY), "ended_on": str(TODAY - timedelta(days=1))}]
    for body in bad:
        assert doctor.post(f"/api/patients/{pid}/history", json=body).status_code == 422, body
    assert ("patient.history_add", "success") in actions(doctor)


def test_only_the_recording_doctor_removes_an_entry_and_the_row_is_kept():
    from liversira_api.models import MedicalHistoryEntry

    app, admin, doctor = setup()
    other = verified_doctor(app, admin, "other@example.com")
    patient, pid, link_id = _linked_by_email(app, doctor)
    other.post("/api/patients/link", json={"email": "pat@example.com"})
    second = [x for x in patient.get("/api/me/care-links").json() if x["id"] != link_id][0]
    patient.post(f"/api/me/care-links/{second['id']}/accept", json={"consent": True, "consent_version": VERSION})

    entry = history(doctor, pid, kind="allergy", name="Penicillin")
    # The second doctor sees it (shared history), cannot remove it.
    assert [e["name"] for e in other.get(f"/api/patients/{pid}/record").json()["history"]] == ["Penicillin"]
    assert other.post(f"/api/patients/{pid}/history/{entry['id']}/remove",
                      json={"reason": "wrong patient"}).status_code == 403
    assert doctor.post(f"/api/patients/{pid}/history/{entry['id']}/remove", json={"reason": "x"}).status_code == 422
    assert doctor.post(f"/api/patients/{pid}/history/{entry['id']}/remove",
                       json={"reason": "wrong patient"}).status_code == 204
    assert doctor.get(f"/api/patients/{pid}/record").json()["history"] == []
    with app.state.database.sessions() as db:
        row = db.get(MedicalHistoryEntry, entry["id"])
        assert row.removed_reason == "wrong patient" and row.removed_at is not None


def test_no_access_without_an_active_link_and_nothing_with_phase2_off():
    app, admin, doctor = setup()
    stranger = verified_doctor(app, admin, "stranger@example.com")
    patient, pid, link_id = _linked_by_email(app, doctor)
    for path in ("record", "summary", "compare/labs", "compare/imaging"):
        assert stranger.get(f"/api/patients/{pid}/{path}").status_code == 404, path
    assert stranger.post(f"/api/patients/{pid}/labs", json={"taken_on": str(TODAY), "results": {"alt": 30}}).status_code == 404
    assert patient.get(f"/api/patients/{pid}/record").status_code == 403
    assert ("patient.record_read", "denied") in actions(stranger)
    patient.post(f"/api/me/care-links/{link_id}/revoke", json={})
    assert doctor.get(f"/api/patients/{pid}/summary").status_code == 404

    off, _admin, doctor_off = setup(phase2=False)
    assert doctor_off.get("/api/lab-tests").status_code == 404


def test_lab_results_are_validated_and_compared_side_by_side():
    app, admin, doctor = setup()
    patient, pid, _link = _linked_by_email(app, doctor)
    catalog = doctor.get("/api/lab-tests").json()
    assert {"alt", "afp", "albumin", "inr", "platelets"} <= {t["code"] for t in catalog}
    for results in ({}, {"cholesterol": 5}, {"alt": -1}, {"albumin": 400}):
        r = doctor.post(f"/api/patients/{pid}/labs", json={"taken_on": str(TODAY), "results": results})
        assert r.status_code == 422, results
    assert doctor.post(f"/api/patients/{pid}/labs", json={"taken_on": str(TODAY + timedelta(days=1)),
                                                          "results": {"alt": 30}}).status_code == 422

    # Nothing to compare yet.
    empty = doctor.get(f"/api/patients/{pid}/compare/labs").json()
    assert empty["current"] is None and empty["rows"] == []

    old = labs(doctor, pid, 120, alt=95, albumin=3.6, afp=6)
    new = labs(doctor, pid, 5, alt=48, albumin=3.1, afp=35, platelets=140)
    cmp = doctor.get(f"/api/patients/{pid}/compare/labs").json()
    assert cmp["previous"]["id"] == old["id"] and cmp["current"]["id"] == new["id"]
    trend = {r["code"]: r["trend"] for r in cmp["rows"]}
    assert trend == {"alt": "improved", "albumin": "worsened", "platelets": "new", "afp": "worsened"}
    # Any two, in any order: always older -> newer.
    swapped = doctor.get(f"/api/patients/{pid}/compare/labs?previous={new['id']}&current={old['id']}").json()
    assert swapped["previous"]["id"] == old["id"]
    assert doctor.get(f"/api/patients/{pid}/compare/labs?current=999").status_code == 404

    assert doctor.post(f"/api/patients/{pid}/labs/{new['id']}/remove", json={"reason": "typing error"}).status_code == 204
    assert [x["id"] for x in doctor.get(f"/api/patients/{pid}/record").json()["labs"]] == [old["id"]]


def test_two_examinations_are_compared_with_what_changed():
    app, admin, doctor = setup()
    patient, pid, _link = _linked_by_email(app, doctor)
    assert doctor.get(f"/api/patients/{pid}/compare/imaging").json()["rows"] == []
    first = exam(doctor, pid, report=C4)  # the report says there is no lesion
    app.state.models = FakeModels(decision="Hemangioma")
    second = exam(doctor, pid, report=C1)
    doctor.post(f"/api/cases/{second['id']}/reviews",
                json={"acknowledged_flags": [f["code"] for f in second["flags"]],
                      "interpretation": "Synthetic: new lesion since last scan", "next_action": "further_imaging"})
    cmp = doctor.get(f"/api/patients/{pid}/compare/imaging").json()
    assert cmp["previous"]["id"] == first["id"] and cmp["current"]["id"] == second["id"]
    assert cmp["current"]["interpretation"] == "Synthetic: new lesion since last scan"
    changed = {r["field"] for r in cmp["rows"] if r["changed"]}
    assert "lesion_mentioned" in changed and "next_action" in changed
    assert len(cmp["examinations"]) == 2


def test_the_summary_brings_imaging_labs_medicines_and_procedures_together():
    app, admin, doctor = setup()
    patient, pid, _link = _linked_by_email(app, doctor)
    s = doctor.get(f"/api/patients/{pid}/summary").json()
    assert s["examinations"] == 0 and {p["code"] for p in s["attention"]} == {"no_imaging", "no_labs"}

    exam(doctor, pid, report=C4)
    exam(doctor, pid, report=C1)
    labs(doctor, pid, 100, alt=40, afp=5)
    labs(doctor, pid, 95, alt=88, afp=60, albumin=3.0)
    history(doctor, pid, kind="procedure", name="Microwave ablation", started_on=str(TODAY - timedelta(days=300)))
    history(doctor, pid, kind="medication", name="Propranolol 40 mg", started_on=str(TODAY - timedelta(days=30)))
    old_med = history(doctor, pid, kind="medication", name="Ribavirin", started_on=str(TODAY - timedelta(days=400)),
                      ended_on=str(TODAY - timedelta(days=310)))
    history(doctor, pid, kind="condition", name="Hepatitis C")

    s = doctor.get(f"/api/patients/{pid}/summary").json()
    assert s["examinations"] == 2 and s["latest_examination"]["lesion_mentioned"] != s["previous_examination"]["lesion_mentioned"]
    assert s["labs_count"] == 2
    assert {a["code"]: a["status"] for a in s["abnormal"]} == {"alt": "high", "afp": "high", "albumin": "low"}
    assert [m["name"] for m in s["medications"]] == ["Propranolol 40 mg"]
    assert [m["id"] for m in s["past_medications"]] == [old_med["id"]]
    assert [p["name"] for p in s["procedures"]] == ["Microwave ablation"]
    assert [c["name"] for c in s["conditions"]] == ["Hepatitis C"]
    codes = {p["code"] for p in s["attention"]}
    assert {"unreviewed", "labs_outdated", "labs_worsened", "afp_high"} <= codes
    worse = next(p for p in s["attention"] if p["code"] == "labs_worsened")
    assert worse["n"] == 2 and worse["tests"] == "ALT, AFP"
    assert "no_imaging" not in codes and "no_labs" not in codes
    assert ("patient.summary_read", "success") in actions(doctor)


def test_on_an_older_consent_a_doctor_sees_only_what_they_recorded():
    from liversira_api.models import ConsentRecord, PatientProfile

    app, admin, doctor = setup()
    other = verified_doctor(app, admin, "other@example.com")
    patient, pid, link_id = _linked_by_email(app, doctor)
    other.post("/api/patients/link", json={"email": "pat@example.com"})
    second = [x for x in patient.get("/api/me/care-links").json() if x["id"] != link_id][0]
    patient.post(f"/api/me/care-links/{second['id']}/accept", json={"consent": True, "consent_version": VERSION})
    history(doctor, pid, kind="condition", name="Cirrhosis")
    labs(doctor, pid, 3, alt=30)
    with app.state.database.sessions() as db:
        profile = db.get(PatientProfile, pid)
        db.add(ConsentRecord(patient=profile, purpose="care_link_access", version="v1-draft", status="GRANTED",
                             method="portal", recorded_by_user_id=profile.user_id))
        db.commit()
    record = other.get(f"/api/patients/{pid}/record").json()
    assert record["shared_history"] is False and record["history"] == [] and record["labs"] == []
    assert len(doctor.get(f"/api/patients/{pid}/record").json()["history"]) == 1


def test_a_patient_export_includes_their_medical_record():
    import io
    import json
    import zipfile

    app, admin, doctor = setup()
    patient, pid, _link = _linked_by_email(app, doctor)
    history(doctor, pid, kind="medication", name="Entecavir 0.5 mg")
    labs(doctor, pid, 1, alt=30)
    data = zipfile.ZipFile(io.BytesIO(patient.get("/api/auth/me/export").content))
    record = json.loads(data.read("medical_record.json"))
    assert [h["name"] for h in record["history"]] == ["Entecavir 0.5 mg"] and record["labs"][0]["results"] == {"alt": 30}


