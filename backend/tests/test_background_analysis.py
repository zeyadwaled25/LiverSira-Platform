"""Case analysis in the background (item 7): POST /api/cases with Prefer: respond-async answers 202 at
once, a worker runs the models, and the case, its inference records and its audit trail are the same
as when the request analyses in place."""

import threading
import time
from datetime import timedelta

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from test_cases import C1, FakeModels, SECRET, image_bytes, post_case, scan_bytes  # noqa: E402

from liversira_api import analysis  # noqa: E402
from liversira_api.config import Settings, load_settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.models import AIInference, AnalysisJob, AuditEvent, Case  # noqa: E402
from liversira_api.routers.cases import IMAGE_UNAVAILABLE  # noqa: E402

ASYNC = {"Prefer": "respond-async"}


def make(tmp_path, models=None, name="db", **overrides):
    # A database file (not SQLite in memory, whose one shared connection a worker thread cannot use).
    settings = Settings(database_url=f"sqlite:///{tmp_path / name}.sqlite", jwt_secret=SECRET, max_upload_mb=2,
                        **overrides)
    app = create_app(settings, models or FakeModels())
    client = TestClient(app)
    r = client.post("/api/auth/register", json={"email": f"{name}@example.com", "full_name": "Dana",
                                                "password": "secret123"})
    client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return client


def post_async(client, report=C1, **data):
    form = {"same_exam": "true", "deidentified_confirmed": "true", "report_text": report, **data}
    return client.post("/api/cases", files={"image": ("scan.png", image_bytes(), "image/png")}, data=form,
                       headers=ASYNC)


def wait(client, job_id, timeout=15.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        job = client.get(f"/api/cases/jobs/{job_id}").json()
        if job["status"] != "pending":
            return job
        time.sleep(0.02)
    raise AssertionError("the job is still pending")


def comparable(case: dict) -> dict:
    out = {k: v for k, v in case.items() if k not in ("id", "created_at", "expires_at", "inferences")}
    out["inferences"] = [{k: v for k, v in i.items() if k not in ("id", "created_at")} for i in case["inferences"]]
    return out


def trail(client):
    with client.app.state.database.sessions() as db:
        return [(e.action, e.outcome, e.target_type, sorted((e.details or {}).keys()))
                for e in db.scalars(select(AuditEvent).where(AuditEvent.action.like("case.%")).order_by(AuditEvent.id))]


def test_the_answer_is_202_at_once_and_the_case_is_the_same_as_in_place(tmp_path):
    sync, background = make(tmp_path, name="sync"), make(tmp_path, name="async")
    expected = post_case(sync, C1)
    assert expected.status_code == 201
    r = post_async(background)
    assert r.status_code == 202, r.text
    assert r.headers["preference-applied"] == "respond-async"
    job = r.json()
    assert job["status"] == "pending" and r.headers["location"] == f"/api/cases/jobs/{job['id']}"
    done = wait(background, job["id"])
    assert done["status"] == "done" and done["finished_at"]
    case = background.get(f"/api/cases/{done['case_id']}").json()
    assert comparable(case) == comparable(expected.json())
    with background.app.state.database.sessions() as db:
        assert db.scalar(select(AIInference.correlation_id).where(AIInference.case_id == case["id"]).limit(1))
    assert trail(background) == trail(sync) == [("case.create", "success", "case",
                                                 ["image_status", "inferences", "patient_id", "report_status"])]


def test_the_request_does_not_wait_for_the_models(tmp_path):
    release = threading.Event()

    class SlowModels(FakeModels):
        def predict_image(self, image):
            assert release.wait(10)
            return super().predict_image(image)

    client = make(tmp_path, SlowModels())
    start = time.perf_counter()
    r = post_async(client)
    assert r.status_code == 202 and time.perf_counter() - start < 2
    assert client.get(f"/api/cases/jobs/{r.json()['id']}").json()["status"] == "pending"
    assert client.get("/api/cases").json()["total"] == 0  # nothing half-made in the history
    release.set()
    assert wait(client, r.json()["id"])["status"] == "done"
    assert client.get("/api/cases").json()["total"] == 1


def test_checks_before_the_models_still_answer_the_request_itself(tmp_path):
    client = make(tmp_path)
    doppler = client.post("/api/cases", files={"image": ("d.png", scan_bytes(color=(220, 30, 30)), "image/png")},
                          headers=ASYNC)
    assert doppler.status_code == 422
    assert post_async(client, liver_confirmed="false").status_code == 422
    assert client.post("/api/cases", files={"image": ("x.gif", b"GIF89a", "image/gif")}, headers=ASYNC).status_code == 415
    with client.app.state.database.sessions() as db:
        assert db.scalars(select(AnalysisJob)).all() == []


def test_a_missing_image_model_fails_the_job_like_the_request(tmp_path):
    sync = make(tmp_path, FakeModels(image_available=False), name="sync")
    background = make(tmp_path, FakeModels(image_available=False), name="async")
    assert post_case(sync, C1).status_code == 503
    job = wait(background, post_async(background).json()["id"])
    assert job["status"] == "failed" and job["error_status"] == 503 and job["error_detail"] == IMAGE_UNAVAILABLE
    assert job["case_id"] is None and background.get("/api/cases").json()["total"] == 0
    assert trail(background) == trail(sync) == [("case.create", "failure", None, ["reason"])]


def test_an_unexpected_error_fails_the_job_without_its_message(tmp_path, caplog):
    class Broken(FakeModels):
        def predict_image(self, image):
            raise RuntimeError("Synthetic Patient Name in the message")

    client = make(tmp_path, Broken())
    job = wait(client, post_async(client).json()["id"])
    assert job == {**job, "status": "failed", "error_status": 500, "error_detail": "Internal server error"}
    assert "Synthetic Patient Name" not in caplog.text and "RuntimeError" in caplog.text
    with client.app.state.database.sessions() as db:
        assert db.scalars(select(Case)).all() == []


def test_only_the_uploader_sees_the_job(tmp_path):
    client = make(tmp_path)
    job_id = post_async(client).json()["id"]
    wait(client, job_id)
    other = TestClient(client.app)
    r = other.post("/api/auth/register", json={"email": "other@example.com", "full_name": "O", "password": "secret123"})
    other.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    assert other.get(f"/api/cases/jobs/{job_id}").status_code == 404
    assert client.get("/api/cases/jobs/" + "0" * 32).status_code == 404
    assert TestClient(client.app).get(f"/api/cases/jobs/{job_id}").status_code == 401


def test_a_job_left_pending_by_a_restart_fails_when_read(tmp_path):
    client = make(tmp_path)
    with client.app.state.database.sessions() as db:
        user_id = db.scalar(select(Case.user_id)) or 1
        job = AnalysisJob(id="a" * 32, user_id=user_id, status="pending",
                          created_at=analysis.now() - timedelta(seconds=601))
        db.add(job)
        db.commit()
    job = client.get("/api/cases/jobs/" + "a" * 32).json()
    assert job["status"] == "failed" and job["error_status"] == 503 and job["error_detail"] == analysis.INTERRUPTED


class HeldModels(FakeModels):
    """The image model waits until ``go`` is set, so a job keeps its place in the queue."""

    def __init__(self):
        super().__init__()
        self.started, self.go = threading.Event(), threading.Event()

    def predict_image(self, image):
        self.started.set()
        self.go.wait(10)
        return super().predict_image(image)


def test_a_full_queue_says_try_again(tmp_path):
    models = HeldModels()
    client = make(tmp_path, models, analysis_queue=1)
    first = post_async(client)
    assert first.status_code == 202 and models.started.wait(10)
    r = post_async(client)
    assert r.status_code == 503 and r.headers["retry-after"] == "10"
    models.go.set()
    assert wait(client, first.json()["id"])["status"] == "done"
    assert post_async(client).status_code == 202  # the place was given back


def test_queue_zero_turns_background_analysis_off(tmp_path):
    # LIVERSIRA_ANALYSIS_QUEUE=0: the header is ignored and the upload is analysed in its request.
    client = make(tmp_path, analysis_queue=0)
    r = post_async(client)
    assert r.status_code == 201, r.text
    assert r.json()["image"]["label"] and "preference-applied" not in r.headers
    with client.app.state.database.sessions() as db:
        assert db.scalars(select(AnalysisJob)).all() == []


def test_concurrent_uploads_never_take_more_places_than_the_queue_has():
    queue = analysis.AnalysisQueue(database=None, workers=1, max_waiting=8)
    barrier = threading.Barrier(50)
    taken = []

    def take():
        barrier.wait()
        taken.append(queue.reserve())

    threads = [threading.Thread(target=take) for _ in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert taken.count(True) == 8 and queue._queued == 8
    queue.release()
    assert queue.reserve() and not queue.reserve()
    queue.executor.shutdown()


def test_a_job_that_cannot_be_created_gives_its_place_back(tmp_path, monkeypatch):
    client = make(tmp_path, analysis_queue=1)
    queue = client.app.state.analysis

    def broken(db, user_id):
        raise RuntimeError("database write failed")

    monkeypatch.setattr(queue, "new_job", broken)
    with pytest.raises(RuntimeError, match="database write failed"):
        post_async(client)
    assert queue._queued == 0


def test_without_the_header_the_request_analyses_in_place(tmp_path):
    # The phone app, and every copy of it already installed, sends no Prefer header.
    client = make(tmp_path)
    r = post_case(client, C1)
    assert r.status_code == 201 and r.json()["image"]["label"]


def test_analysis_time_is_on_the_response_times_table(tmp_path):
    client = make(tmp_path)
    wait(client, post_async(client).json()["id"])
    rows = {r["route"]: r for r in client.app.state.latency.snapshot()}
    assert rows[analysis.LATENCY_ROUTE]["count"] == 1 and rows[analysis.LATENCY_ROUTE]["errors"] == 0


def test_deleting_the_account_deletes_its_jobs(tmp_path):
    client = make(tmp_path)
    wait(client, post_async(client).json()["id"])
    assert client.request("DELETE", "/api/auth/me", json={"password": "secret123"}).status_code == 204
    with client.app.state.database.sessions() as db:
        assert db.scalars(select(AnalysisJob)).all() == []


def test_settings():
    s = load_settings({"LIVERSIRA_ANALYSIS_WORKERS": "2", "LIVERSIRA_ANALYSIS_QUEUE": "3",
                       "LIVERSIRA_ANALYSIS_TIMEOUT_SECONDS": "60"})
    assert (s.analysis_workers, s.analysis_queue, s.analysis_timeout_seconds) == (2, 3, 60)
    assert (Settings().analysis_workers, Settings().analysis_queue) == (1, 8)
