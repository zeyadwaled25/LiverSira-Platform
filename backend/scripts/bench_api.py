"""Measure the list endpoints: SQL statements per request, response size and latency percentiles.

    cd backend
    python scripts/bench_api.py                       # SQLite in memory, 1 / 20 / 100 rows
    python scripts/bench_api.py --db postgresql://liversira:liversira@localhost:5432/liversira_bench
    python scripts/bench_api.py --rows 20 --runs 300 --json /tmp/after.json

Runs in process (FastAPI's TestClient, the fake models from the tests): the numbers compare code
changes on one machine, they are not production latencies. Seeds synthetic accounts, patients and
cases only. With ``--db``, the database's tables are DROPPED and created again: use a scratch database.
"""

import argparse
import json
import statistics
import sys
import time
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tests"))  # the fake models and sign-up helpers of the tests

import bcrypt  # noqa: E402

_gensalt = bcrypt.gensalt
bcrypt.gensalt = lambda rounds=4, prefix=b"2b": _gensalt(4, prefix)  # seeding speed only: 4 rounds, not 12

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402

from test_cases import C1, C2, FakeModels, SECRET, post_case  # noqa: E402
from test_care_links import PATIENT, claim, verified_doctor  # noqa: E402
from test_identity import admin_client  # noqa: E402


class Counter:
    def __init__(self, engine):
        self.n = 0
        event.listen(engine, "before_cursor_execute", self._hit)

    def _hit(self, *args, **kwargs):
        self.n += 1

    @contextmanager
    def count(self):
        start = self.n
        box = {}
        yield box
        box["queries"] = self.n - start


def fresh_database(url: str) -> None:
    from sqlalchemy import create_engine, text

    from liversira_api.db import normalize_url

    engine = create_engine(normalize_url(url))
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()


def seed(app, rows: int) -> dict:
    """``rows`` research cases, ``rows`` linked patients, and one patient shared by min(rows, 20) doctors."""
    admin = admin_client(app)
    doctor = verified_doctor(app, admin, "doc@example.com")
    for i in range(rows):
        r = post_case(doctor, C1 if i % 2 else C2, name=f"scan-{i}.png")
        assert r.status_code == 201, r.text
    patients = []
    for i in range(rows):
        inv = doctor.post("/api/patients", json={**PATIENT, "display_name": f"Synthetic {i}"}).json()
        client, r = claim(app, inv["invite_token"], email=f"p{i}@example.com")
        assert r.status_code == 201, r.text
        patients.append((inv["patient"]["id"], client))
    shared_id, shared = patients[0]
    for i in range(min(rows, 20)):
        other = verified_doctor(app, admin, f"other{i}@example.com")
        r = other.post("/api/patients/link", json={"email": "p0@example.com"})
        assert r.status_code == 201, r.text
        link = [x for x in shared.get("/api/me/care-links").json() if x["status"] == "INVITED"][0]
        r = shared.post(f"/api/me/care-links/{link['id']}/accept",
                        json={"consent": True, "consent_version": "v2-draft"})
        assert r.status_code == 200, r.text
        r = other.post("/api/cases", files={"image": ("o.png", _image(), "image/png")},
                       data={"report_text": C1, "same_exam": "true", "patient_id": str(shared_id)})
        assert r.status_code == 201, r.text
    case_id = doctor.get("/api/cases?limit=1").json()["items"][0]["id"]
    return {"admin": admin, "doctor": doctor, "patient": shared, "patient_id": shared_id, "case_id": case_id}


def _image():
    from test_cases import image_bytes

    return image_bytes()


def endpoints(s: dict) -> list[tuple[str, TestClient, str]]:
    return [
        ("GET /api/cases (20)", s["doctor"], "/api/cases?limit=20"),
        ("GET /api/cases (100)", s["doctor"], "/api/cases?limit=100"),
        ("GET /api/cases?patient_id", s["doctor"], f"/api/cases?patient_id={s['patient_id']}&limit=100"),
        ("GET /api/dashboard", s["doctor"], "/api/dashboard"),
        ("GET /api/patients", s["doctor"], "/api/patients"),
        ("GET /api/patients/{id}/record", s["doctor"], f"/api/patients/{s['patient_id']}/record"),
        ("GET /api/cases/{id}", s["doctor"], f"/api/cases/{s['case_id']}"),
        ("GET /api/me/care-links", s["patient"], "/api/me/care-links"),
        ("GET /api/me/examinations", s["patient"], "/api/me/examinations"),
        ("GET /api/admin/users", s["admin"], "/api/admin/users?limit=100"),
        ("GET /api/admin/verifications", s["admin"], "/api/admin/verifications?status=APPROVED&limit=100"),
        ("GET /api/admin/monitoring", s["admin"], "/api/admin/monitoring"),
    ]


def pct(values: list[float], p: float) -> float:
    values = sorted(values)
    k = (len(values) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def measure(app, s: dict, runs: int) -> dict:
    counter = Counter(app.state.database.engine)
    out = {}
    for name, client, url in endpoints(s):
        with counter.count() as box:
            r = client.get(url)
        assert r.status_code == 200, (name, r.status_code, r.text[:200])
        gz = client.get(url, headers={"Accept-Encoding": "gzip, br"})
        times = []
        for _ in range(runs):
            t = time.perf_counter()
            client.get(url, headers={"Accept-Encoding": "gzip, br"})
            times.append((time.perf_counter() - t) * 1000)
        out[name] = {"queries": box["queries"], "bytes": len(r.content), "wire_bytes": gz.num_bytes_downloaded,
                     "encoding": gz.headers.get("content-encoding", "identity"),
                     "p50_ms": round(statistics.median(times), 2), "p95_ms": round(pct(times, 0.95), 2),
                     "p99_ms": round(pct(times, 0.99), 2)}
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default="sqlite://", help="database URL (default: SQLite in memory)")
    parser.add_argument("--rows", type=int, nargs="+", default=[1, 20, 100])
    parser.add_argument("--runs", type=int, default=100, help="timed requests per endpoint")
    parser.add_argument("--json", type=Path, help="write the results here")
    args = parser.parse_args()
    results = {}
    for rows in args.rows:
        if args.db != "sqlite://":
            fresh_database(args.db)
        settings = Settings(database_url=args.db, jwt_secret=SECRET, phase2_registry=True, max_upload_mb=2,
                            auth_rate_limit_per_minute=0)
        app = create_app(settings, FakeModels())
        s = seed(app, rows)
        results[rows] = measure(app, s, args.runs)
        app.state.database.engine.dispose()
    print(f"{'endpoint':34} {'rows':>4} {'SQL':>4} {'bytes':>8} {'wire':>8} {'enc':>8} "
          f"{'p50 ms':>7} {'p95 ms':>7} {'p99 ms':>7}")
    for rows, res in results.items():
        for name, m in res.items():
            print(f"{name:34} {rows:>4} {m['queries']:>4} {m['bytes']:>8} {m['wire_bytes']:>8} {m['encoding']:>8} "
                  f"{m['p50_ms']:>7} {m['p95_ms']:>7} {m['p99_ms']:>7}")
    if args.json:
        args.json.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
