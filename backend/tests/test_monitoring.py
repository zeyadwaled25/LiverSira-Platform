"""Model monitoring for the administrator: aggregates beside the AI's Validation baseline, no text."""

import json
import re
import sys

import pytest

pytest.importorskip("fastapi")

from test_care_links import verified_doctor  # noqa: E402
from test_cases import C1, C2, C4, SECRET, FakeModels, post_case  # noqa: E402
from test_identity import admin_client  # noqa: E402

from liversira_api import monitoring  # noqa: E402
from liversira_api.ai import registry  # noqa: E402
from liversira_api.ai.adapter import extract_liver_text, liver_filter_stats  # noqa: E402
from liversira_api.config import DEFAULT_ML_ROOT, Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402

ML_ROOT = DEFAULT_ML_ROOT
# A full abdominal report: the lesion sentence after the lymph-node sentence names no organ, and the
# filter drops it with the node (the loss Amendment 10, section 4.1 describes). Synthetic.
NODE_THEN_LESION = ("FINDINGS: Enlarged periportal lymph node measuring 1.2 cm. A 2.3 cm hypoechoic lesion in "
                    "segment VI. The liver is normal in size. Simple cyst in the right kidney.")


def test_the_measures_are_the_ai_monitoring_scripts_on_the_same_records():
    """Same names and counts as LiverSira-AI's ``scripts/nlp/monitor.py`` on its 20 fixed records."""
    sys.path.insert(0, str(ML_ROOT))
    try:
        from scripts.nlp.monitor import summarize
    finally:
        sys.path.remove(str(ML_ROOT))
    from liversira_ai.nlp.schemas.pipeline_schema import PipelineRecord

    lines = (ML_ROOT / "tests" / "fixtures" / "pipeline_expected.jsonl").read_text(encoding="utf-8").splitlines()
    records = [PipelineRecord.model_validate_json(line) for line in lines if line.strip()]
    # What the Platform stores of each record (``ai_inferences.output``): the same fields, flattened.
    outputs = [{**r.model_dump(mode="json"), "has_lesion": r.liver_lesions.has_lesion} for r in records]
    assert monitoring.nlp_summary(outputs) == summarize(records)


def test_the_baseline_is_the_ai_validation_run():
    baseline = registry.nlp_monitor_baseline(ML_ROOT)
    assert baseline["reports"] == 1389 and baseline["rates"]["needs_review"] == 20
    rows = {r["measure"]: r for r in monitoring.measures(monitoring.nlp_summary([]), baseline)}
    assert rows["p1_lesion"]["baseline_rate"] == pytest.approx(220 / 1389) and rows["p1_lesion"]["rate"] is None
    assert all(rows[k]["watch"] for k in ("count_from_c3_above_0", "empty_input", "not_ready_field_with_value"))


def test_filter_counts_say_what_was_dropped_and_never_the_text():
    stats = liver_filter_stats(NODE_THEN_LESION, extract_liver_text(NODE_THEN_LESION))
    assert stats["dropped_sentences"] == 3 and stats["dropped_lesion_sentences"] == 1  # the kidney cyst is meant to go
    assert 0 < stats["kept_share"] < 0.5 and stats["empty_output"] is False
    assert all(isinstance(v, (int, float, bool, type(None))) or k == "version" for k, v in stats.items())
    whole = liver_filter_stats(C1, extract_liver_text(C1))
    assert whole["dropped_lesion_sentences"] == 0
    empty = "FINDINGS: The kidneys are normal. The spleen is normal."
    assert liver_filter_stats(empty, extract_liver_text(empty))["empty_output"] is True


def test_the_admin_sees_aggregates_beside_the_baseline_and_no_text():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels(p1=True, c3_count="1"))
    admin = admin_client(app)
    doctor = verified_doctor(app, admin)
    for report in (C1, C2, C4, NODE_THEN_LESION, None):
        assert post_case(doctor, report, same_exam=False).status_code == 201

    assert doctor.get("/api/admin/monitoring").status_code == 403
    r = admin.get("/api/admin/monitoring")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["nlp"]["reports"] == 4 and body["nlp"]["failed"] == 0 and body["cv"]["images"] == 5
    rows = {m["measure"]: m for m in body["nlp"]["measures"]}
    assert rows["flag presence_count_conflict"]["count"] == 1  # C4 with P1 saying lesion
    assert rows["flag presence_count_conflict"]["watch"] and rows["needs_review"]["baseline_count"] == 20
    assert body["nlp"]["baseline"]["reports"] == 1389
    flt = body["liver_filter"]
    assert flt["measured"] == 4 and flt["not_measured"] == 0 and flt["dropped_lesion_sentence"] == 1
    assert body["review_order"]["critical"] == 1 and sum(body["review_order"].values()) == 5
    assert any(v.startswith("release 1.0.0") or v == "unknown" for v in body["nlp"]["model_versions"])

    # Aggregates only: no sentence of any report, no case or user id. Response times name route templates
    # ("/api/cases/{case_id}"), whose placeholders are names, never a value.
    assert all(not re.search(r"/\d", r["route"]) for r in body["latency"]["routes"])
    text = json.dumps({k: v for k, v in body.items() if k != "latency"})
    for report in (C1, C2, C4, NODE_THEN_LESION):
        for sentence in report.replace("\n", " ").split(". "):
            words = sentence.strip()
            if len(words) > 25:
                assert words not in text
    assert "case_id" not in text and "user_id" not in text and "dana" not in text.lower()
    assert admin.get("/api/admin/monitoring?days=1").json()["nlp"]["reports"] == 4


def test_the_filter_counts_are_stored_with_the_record_and_not_in_its_output():
    app = create_app(Settings(database_url="sqlite://", jwt_secret=SECRET), FakeModels())
    admin = admin_client(app)
    doctor = verified_doctor(app, admin)
    case = post_case(doctor, NODE_THEN_LESION, same_exam=False).json()
    from liversira_api.models import AIInference

    with app.state.database.sessions() as db:
        rows = db.query(AIInference).filter(AIInference.case_id == case["id"], AIInference.kind == "nlp").all()
        assert len(rows) == 1
        run = rows[0].upstream_preprocessing["liver_text_filter"]["run"]
        assert run["dropped_lesion_sentences"] == 1 and "liver_filter" not in rows[0].output
