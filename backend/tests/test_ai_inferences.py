"""Slice 1: the AI boundary, immutable inference records with provenance, and the related fixes
(server-side liver confirmation, retired legacy writes, no internal errors in public answers)."""

import json
import logging
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from sqlalchemy import select  # noqa: E402
from test_cases import C1, C4, FakeModels, client_for, post_case, scan_bytes  # noqa: E402

from liversira_api.ai import adapter, registry  # noqa: E402
from liversira_api.ai.contracts import COMPLETE, INFERENCE_STATUSES, InferenceRecord, cv_status  # noqa: E402
from liversira_api.config import DEFAULT_ML_ROOT  # noqa: E402
from liversira_api.models import AIInference, ImmutableRecordError, ModelVersion  # noqa: E402

ML_ROOT = DEFAULT_ML_ROOT
API_SRC = Path(__file__).resolve().parents[1] / "src" / "liversira_api"


class ProvenancedModels(FakeModels):
    """Fake models that report the real provenance of the checked-out AI package."""

    def provenance(self, kind):
        return {**registry.safe_metadata(kind, ML_ROOT), "runtime": registry.runtime("cpu")}


def db_of(client):
    return client.app.state.database.sessions()


# ── the boundary ────────────────────────────────────────────────

def test_only_the_adapter_imports_the_ai_package():
    def imports_ai(path):
        source = path.read_text(encoding="utf-8")
        return "import liversira_ai" in source or "from liversira_ai" in source

    importers = sorted(str(p.relative_to(API_SRC)) for p in API_SRC.rglob("*.py") if imports_ai(p))
    assert importers == ["ai/adapter.py", "ai/registry.py"]


def test_the_colour_check_is_the_image_models_own_function():
    from liversira_ai.cv import calipers

    from liversira_api import validation

    assert validation._ai_colored_fraction is calipers.colored_fraction
    assert validation.MAX_COLORED_FRACTION == calipers.MAX_COLORED_FRACTION


def test_v1_preprocessing_has_no_near_black_clamp_so_the_colour_values_agree():
    pytest.importorskip("torch")
    from liversira_ai.cv.data import preprocessing

    assert preprocessing.BLACK_CLAMP == 0 and preprocessing.PREPROCESSING_VERSION == "v1"


def test_contract_statuses():
    assert cv_status("ok") == "succeeded" and cv_status("rejected") == "rejected_input"
    assert cv_status(None) == "failed"
    assert set(INFERENCE_STATUSES) == {"succeeded", "rejected_input", "failed", "not_ready", "abstained"}


# ── provenance read from the AI package's frozen files ─────────────

def test_cv_metadata_comes_from_calibration_json_and_config_yaml():
    meta = registry.cv_metadata(ML_ROOT)
    calibration = json.loads((ML_ROOT / registry.CV_MODEL_DIR / "calibration.json").read_text())
    for name, sha in calibration["checkpoints"].items():
        assert meta["artifact_checksums"][name] == sha
    assert meta["artifact_checksums"]["calibration.json"] == registry.sha256_file(
        ML_ROOT / registry.CV_MODEL_DIR / "calibration.json")
    assert meta["preprocessing_version"] == "v1/square_224"
    assert meta["calibration_version"].startswith("sha256:")
    assert "image threshold 0.362" in meta["label"]
    assert meta["ai_repo_commit"] is None or len(meta["ai_repo_commit"]) == 40


def test_nlp_metadata_records_the_liver_text_filter_the_platform_runs():
    from liversira_ai.nlp.liver_text import LIVER_TEXT_VERSION
    from liversira_ai.nlp.pipeline import FROZEN_FILES

    meta = registry.nlp_metadata(ML_ROOT)
    assert set(FROZEN_FILES) <= set(meta["artifact_checksums"])
    assert all(meta["artifact_checksums"][f] for f in FROZEN_FILES)
    flt = meta["upstream_preprocessing"]["liver_text_filter"]
    assert flt["version"] == LIVER_TEXT_VERSION and flt["applied_by"] == "platform" and flt["module_sha256"]


def test_nlp_metadata_names_release_1_0_0_and_its_model_card():
    from liversira_ai.nlp.release import RELEASE, RELEASE_MANIFEST

    meta = registry.nlp_metadata(ML_ROOT)
    assert RELEASE == "1.0.0" and meta["release"] == RELEASE
    assert meta["model_version"].startswith(f"release {RELEASE} · ") and meta["label"].startswith("NLP release 1.0.0")
    assert meta["artifact_checksums"][RELEASE_MANIFEST] == registry.sha256_file(ML_ROOT / RELEASE_MANIFEST)
    assert registry.MODEL_CARDS["nlp"] == "ml/docs/nlp/model_card.md"
    assert (ML_ROOT.parent / registry.MODEL_CARDS["nlp"]).is_file()
    assert (ML_ROOT.parent / registry.MODEL_CARDS["cv"]).is_file()
    # The words the case screen shows say the same release (they are stored with each case).
    from liversira_api.cases import REPORT_MODEL_DETAILS

    assert f"NLP release {RELEASE}" in REPORT_MODEL_DETAILS and f"release {RELEASE}" in adapter.REPORT_MODEL["name"]


def test_the_release_code_files_match_the_release_manifest():
    """The release freeze check on the checked-out submodule, without the gitignored model files."""
    from liversira_ai.nlp.release import RELEASE_FILES, check_release

    code_problems = [p for p in check_release(ML_ROOT) if p.split(":")[0] in RELEASE_FILES]
    assert code_problems == []


def test_the_report_model_refuses_a_release_file_that_changed(tmp_path, monkeypatch):
    from liversira_ai.nlp import pipeline, release

    monkeypatch.setattr(pipeline.Pipeline, "load", classmethod(lambda cls, root=None, device=None: object()))
    (tmp_path / "src" / "liversira_ai").mkdir(parents=True)
    monkeypatch.setattr(release, "check_release", lambda root: ["src/liversira_ai/nlp/api.py: changed"])
    with pytest.raises(adapter.ReleaseMismatch, match="not NLP release 1.0.0"):
        adapter._load_nlp(tmp_path, None)
    monkeypatch.setattr(release, "check_release", lambda root: [])
    assert adapter._load_nlp(tmp_path, None) is not None


def test_model_info_has_versions_and_no_internal_error_text():
    service = adapter.ModelService(Path("/nonexistent/ml"))
    with pytest.raises(adapter.ModelUnavailable):
        service.predict_image(None)
    cv = next(m for m in service.info() if m["kind"] == "cv")
    assert cv["available"] is False and "nonexistent" not in (cv["detail"] or "")
    real = adapter.ModelService(ML_ROOT).info()
    assert all(m["version"] and m["validation_status"] == "RESEARCH_ONLY" for m in real)
    assert next(m for m in real if m["kind"] == "nlp")["release"] == "1.0.0"


def test_models_endpoint_does_not_leak_load_errors():
    client = client_for()
    client.app.state.models = adapter.ModelService(Path("/secret/path/ml"))
    try:
        client.app.state.models.predict_image(None)
    except adapter.ModelUnavailable:
        pass
    body = client.get("/api/models").text
    assert "/secret/path" not in body and "FileNotFoundError" not in body


# ── records ─────────────────────────────────────────────────────────

def test_every_new_case_has_complete_inference_records():
    client = client_for(ProvenancedModels("HCC"))
    r = post_case(client, C1)
    assert r.status_code == 201, r.text
    case = r.json()
    kinds = {i["kind"]: i for i in case["inferences"]}
    assert set(kinds) == {"cv", "nlp"}
    assert all(i["provenance_completeness"] == COMPLETE and i["status"] == "succeeded" for i in kinds.values())
    assert case["liver_confirmed"] is True and case["visibility_state"] == "PRIVATE"
    assert case["case_type"] == "research" and case["review_state"] == "NOT_STARTED"

    full = client.get(f"/api/cases/{case['id']}/inferences").json()
    cv = next(i for i in full if i["kind"] == "cv")
    assert cv["artifact_checksums"]["seed0.pt"] and cv["calibration_version"].startswith("sha256:")
    assert cv["input_validation"]["checks_version"] == "image_checks_v1"
    assert cv["input_validation"]["liver_confirmed"] is True
    assert cv["output"]["decision"] == "HCC" and "explanation" not in cv["output"]
    assert cv["runtime"]["device"] == "cpu" and cv["correlation_id"]
    assert len(cv["input_sha256"]) == 64
    nlp = next(i for i in full if i["kind"] == "nlp")
    # The AI record's own versions are kept as they are; the filter the Platform ran is recorded beside them.
    assert nlp["pipeline_versions"] == {"pipeline": "1.2.0"}
    assert nlp["upstream_preprocessing"]["liver_text_filter"]["applied_by"] == "platform"
    assert "lesion_statement" not in nlp["output"] and nlp["output"]["fields"]

    with db_of(client) as db:
        assert {v.kind for v in db.scalars(select(ModelVersion))} == {"cv", "nlp"}


def test_the_correlation_id_is_the_callers_request_id_when_it_is_a_plain_token():
    client = client_for(ProvenancedModels())
    client.headers["X-Request-ID"] = "demo-request-0001"
    r = post_case(client, None)
    assert r.headers["X-Request-ID"] == "demo-request-0001"
    full = client.get(f"/api/cases/{r.json()['id']}/inferences").json()
    assert full[0]["correlation_id"] == "demo-request-0001"
    client.headers["X-Request-ID"] = "<script>"
    assert client.get("/api/health").headers["X-Request-ID"] != "<script>"


def test_a_fake_without_provenance_gives_a_partial_record():
    r = post_case(client_for(FakeModels()), None)
    assert [i["provenance_completeness"] for i in r.json()["inferences"]] == ["partial"]


def test_rejected_image_and_failed_report_are_recorded_with_their_status():
    class Failing(ProvenancedModels):
        def analyze_report(self, text):
            raise RuntimeError("could not download the base checkpoint")

    r = post_case(client_for(Failing(status="rejected")), C4)
    statuses = {i["kind"]: i["status"] for i in r.json()["inferences"]}
    assert statuses == {"cv": "rejected_input", "nlp": "failed"}


def test_inference_records_cannot_be_changed():
    client = client_for(ProvenancedModels())
    case_id = post_case(client, None).json()["id"]
    with db_of(client) as db:
        row = db.scalar(select(AIInference).where(AIInference.case_id == case_id))
        row.status = "failed"
        with pytest.raises(ImmutableRecordError):
            db.commit()


def test_deleting_the_case_deletes_its_records():
    client = client_for(ProvenancedModels())
    case_id = post_case(client, C1).json()["id"]
    assert client.delete(f"/api/cases/{case_id}").status_code == 204
    with db_of(client) as db:
        assert db.scalars(select(AIInference)).all() == []


def test_inference_records_are_private():
    client = client_for(ProvenancedModels())
    case_id = post_case(client, None).json()["id"]
    other = client_for()
    assert other.get(f"/api/cases/{case_id}/inferences").status_code == 404


def test_record_completeness_rules():
    assert InferenceRecord("cv", "succeeded", {}, {"model_name": "x"}).completeness() == "partial"


# ── the liver confirmation is checked by the server ───────────────

def test_the_organ_check_is_automatic_and_a_refusal_is_kept():
    client = client_for()
    r = post_case(client, None, liver_confirmed=False)
    assert r.status_code == 422 and "liver" in r.json()["detail"]
    assert client.get("/api/cases").json()["total"] == 0
    # Nothing ticked: the automatic checks decide, and the record says so.
    r = client.post("/api/cases", files={"image": ("a.png", scan_bytes(), "image/png")})
    assert r.status_code == 201, r.text
    case = r.json()
    assert case["liver_confirmed"] is True and case["data_attestation"].startswith("report_rules_only:")
    record = client.get(f"/api/cases/{case['id']}/inferences").json()[0]
    assert record["input_validation"]["liver_check"] == "automatic"


# ── the legacy endpoints ────────────────────────────────────────────

def test_legacy_prediction_writes_are_retired_by_default_but_reads_remain():
    client = client_for()
    r = client.post("/api/predictions/image", files={"file": ("a.png", scan_bytes(), "image/png")})
    assert r.status_code == 410 and "/api/cases" in r.json()["detail"]
    assert client.post("/api/predictions/report", json={"text": "liver"}).status_code == 410
    assert client.get("/api/predictions").status_code == 200


# ── logs ────────────────────────────────────────────────────────────

def test_report_text_never_reaches_the_logs_when_the_reader_fails(caplog):
    secret = "Patient Zakaria Fathy, MRN 99812"

    class Failing(FakeModels):
        def analyze_report(self, text):
            raise RuntimeError(f"tokenizer choked on: {text}")

    caplog.set_level(logging.DEBUG)
    r = post_case(client_for(Failing()), f"{secret}. {C1}")
    assert r.status_code == 201
    assert secret not in caplog.text
    assert all(secret not in str(rec.exc_info) for rec in caplog.records)


def test_the_migration_backfills_legacy_cases(tmp_path):
    """A database at 0001 with a saved case: 0002 adds one legacy_partial record per model that ran."""
    import os

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    from liversira_api.cases import build_case
    from liversira_api.db import make_engine

    url = os.environ.get("LIVERSIRA_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'backfill.db'}"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configured_logging"] = True
    command.upgrade(config, "0001")
    models = FakeModels("HCC")
    content = build_case(models.predict_image(None), "a.png", C1, models.analyze_report(C1), True)
    engine = make_engine(url)
    try:
        with engine.begin() as c:
            c.execute(text("INSERT INTO users (id, email, full_name, password_hash, created_at) "
                           "VALUES (1, 'a@b.co', 'A', 'x', CURRENT_TIMESTAMP)"))
            c.execute(text("INSERT INTO cases (id, user_id, image_name, image_type, image_sha256, image_data, "
                           "report_text, same_exam, image_label, image_status, report_status, flag_count, "
                           "flag_fields, content, created_at) VALUES (1, 1, 'a.png', 'image/png', :sha, :data, "
                           ":report, true, 'HCC-like', 'ok', 'ok', 0, '[]', :content, CURRENT_TIMESTAMP)"),
                      {"sha": "a" * 64, "data": b"png", "report": C1, "content": json.dumps(content)})
        command.upgrade(config, "0002")
        with engine.connect() as c:
            rows = c.execute(text("SELECT kind, status, provenance_completeness, artifact_checksums, input_sha256 "
                                  "FROM ai_inferences ORDER BY kind")).all()
            visibility = c.execute(text("SELECT visibility_state, review_state FROM cases")).one()
        assert [(k, s, p) for k, s, p, _, _ in rows] == [("cv", "succeeded", "legacy_partial"),
                                                          ("nlp", "succeeded", "legacy_partial")]
        assert all(r[3] is None for r in rows)  # checksums were not recorded then: never invented
        assert rows[0][4] == "a" * 64
        assert tuple(visibility) == ("PRIVATE", "NOT_STARTED")
    finally:
        engine.dispose()
        command.downgrade(config, "base")
