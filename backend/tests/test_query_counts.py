"""SQL statements per request stay the same whether a list has 1 row or 20 (no N+1 queries).

Every list endpoint is called on two databases seeded the same way, one with 1 row of each kind and
one with 20, and the number of statements the request sends must be equal. ``count_queries`` counts
them with SQLAlchemy's ``before_cursor_execute`` event; ``scripts/bench_api.py`` uses the same seed.
"""

from contextlib import contextmanager

import bcrypt
import pytest

pytest.importorskip("fastapi")

from sqlalchemy import event  # noqa: E402
from test_cases import C1, C2, FakeModels, SECRET, image_bytes, post_case  # noqa: E402
from test_care_links import PATIENT, claim, verified_doctor  # noqa: E402
from test_identity import admin_client  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.policies.patients import CONSENT_VERSION  # noqa: E402


@contextmanager
def count_queries(engine):
    """``with count_queries(engine) as n: ...`` then ``n()`` is the statements sent inside the block."""
    seen = []

    def hit(*args, **kwargs):
        seen.append(1)

    event.listen(engine, "before_cursor_execute", hit)
    try:
        yield lambda: len(seen)
    finally:
        event.remove(engine, "before_cursor_execute", hit)


def seed(app, rows: int) -> dict:
    """``rows`` research cases and ``rows`` linked patients for one doctor, and one patient shared with
    min(rows, 20) other doctors who each filed a case for them. Synthetic data only."""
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
        assert other.post("/api/patients/link", json={"email": "p0@example.com"}).status_code == 201
        link = [x for x in shared.get("/api/me/care-links").json() if x["status"] == "INVITED"][0]
        r = shared.post(f"/api/me/care-links/{link['id']}/accept",
                        json={"consent": True, "consent_version": CONSENT_VERSION})
        assert r.status_code == 200, r.text
        r = other.post("/api/cases", files={"image": ("o.png", image_bytes(), "image/png")},
                       data={"report_text": C1, "same_exam": "true", "patient_id": str(shared_id)})
        assert r.status_code == 201, r.text
    case_id = doctor.get("/api/cases?limit=1").json()["items"][0]["id"]
    return {"admin": admin, "doctor": doctor, "patient": shared, "patient_id": shared_id, "case_id": case_id}


def endpoints(s: dict) -> list[tuple[str, str, str]]:
    """(name, who, url) for each list endpoint, and two single-item ones for reference."""
    return [
        ("GET /api/cases (20)", "doctor", "/api/cases?limit=20"),
        ("GET /api/cases (100)", "doctor", "/api/cases?limit=100"),
        ("GET /api/cases?patient_id", "doctor", f"/api/cases?patient_id={s['patient_id']}&limit=100"),
        ("GET /api/cases?sort=priority", "doctor", "/api/cases?sort=priority&limit=100"),
        ("GET /api/dashboard", "doctor", "/api/dashboard"),
        ("GET /api/patients", "doctor", "/api/patients"),
        ("GET /api/patients/{id}/record", "doctor", f"/api/patients/{s['patient_id']}/record"),
        ("GET /api/patients/{id}/summary", "doctor", f"/api/patients/{s['patient_id']}/summary"),
        ("GET /api/cases/{id}", "doctor", f"/api/cases/{s['case_id']}"),
        ("GET /api/me/care-links", "patient", "/api/me/care-links"),
        ("GET /api/me/examinations", "patient", "/api/me/examinations"),
        ("GET /api/admin/users", "admin", "/api/admin/users?limit=100"),
        ("GET /api/admin/verifications", "admin", "/api/admin/verifications?status=APPROVED&limit=100"),
        ("GET /api/admin/monitoring", "admin", "/api/admin/monitoring"),
    ]


def make_app():
    settings = Settings(database_url="sqlite://", jwt_secret=SECRET, phase2_registry=True, max_upload_mb=2,
                        auth_rate_limit_per_minute=0)
    return create_app(settings, FakeModels())


@pytest.fixture(scope="module")
def seeded():
    # Seeding signs up ~45 accounts: bcrypt at 4 rounds instead of 12 keeps this module fast.
    gensalt = bcrypt.gensalt
    bcrypt.gensalt = lambda rounds=4, prefix=b"2b": gensalt(4, prefix)
    try:
        out = {}
        for rows in (1, 20):
            app = make_app()
            out[rows] = (app, seed(app, rows))
        yield out
    finally:
        bcrypt.gensalt = gensalt


def statements(app, s, who, url) -> int:
    with count_queries(app.state.database.engine) as n:
        r = s[who].get(url)
    assert r.status_code == 200, (url, r.status_code, r.text[:200])
    return n()


@pytest.mark.parametrize("index", range(len(endpoints({"patient_id": 0, "case_id": 0}))))
def test_statements_per_request_do_not_grow_with_the_rows(seeded, index):
    counts = {}
    for rows, (app, s) in seeded.items():
        name, who, url = endpoints(s)[index]
        counts[rows] = statements(app, s, who, url)
    assert counts[1] == counts[20], f"{name}: {counts[1]} statements with 1 row, {counts[20]} with 20"


def test_the_lists_hold_the_rows_they_were_seeded_with(seeded):
    # Equal counts mean something only if the 20-row lists really hold 20 rows, filed by 21 doctors.
    app, s = seeded[20]
    doctor, patient = s["doctor"], s["patient"]
    assert doctor.get("/api/cases?limit=100").json()["total"] == 20
    shared = doctor.get(f"/api/cases?patient_id={s['patient_id']}&limit=100").json()["items"]
    assert len(shared) == 20 and len({c["doctor_name"] for c in shared}) == 20
    assert len(doctor.get("/api/patients").json()) == 20
    assert len(patient.get("/api/me/care-links").json()) == 21
    assert len(patient.get("/api/me/examinations").json()) == 20
    assert s["admin"].get("/api/admin/verifications?status=APPROVED&limit=100").json()["total"] == 21


# ---- item 4: the lists load only what CaseSummary shows ----------------------------------------------

def statements_of(app, client, url) -> list[str]:
    seen = []

    def hit(conn, cursor, statement, *args):
        seen.append(statement)

    event.listen(app.state.database.engine, "before_cursor_execute", hit)
    try:
        assert client.get(url).status_code == 200
    finally:
        event.remove(app.state.database.engine, "before_cursor_execute", hit)
    return seen


@pytest.mark.parametrize("url", ["/api/cases?limit=100", "/api/cases?sort=priority", "/api/dashboard"])
def test_the_lists_never_read_the_case_content(seeded, url):
    app, s = seeded[20]
    case_queries = [q for q in statements_of(app, s["doctor"], url) if "FROM cases" in q and "count(" not in q]
    assert case_queries
    for q in case_queries:
        for heavy in ("cases.content", "cases.report_text", "cases.image_data"):
            assert heavy not in q, f"{url} loads {heavy}"


def test_the_summaries_are_the_same_as_from_the_whole_rows(seeded):
    from sqlalchemy import select

    from liversira_api.models import Case
    from liversira_api.schemas import CaseSummary

    app, s = seeded[20]
    for url in (f"/api/cases?patient_id={s['patient_id']}&limit=100", "/api/cases?limit=100"):
        items = s["doctor"].get(url).json()["items"]
        with app.state.database.sessions() as db:
            whole = {c.id: c for c in db.scalars(select(Case).where(Case.id.in_([i["id"] for i in items])))}
            expected = [CaseSummary.model_validate(whole[i["id"]]).model_dump(mode="json") for i in items]
        assert items == expected and all(i["doctor_name"] for i in items)
    dash = s["doctor"].get("/api/dashboard").json()
    assert [c["id"] for c in dash["recent"]] == [c["id"] for c in items[:6]]


def test_the_dashboard_counts_in_one_query_match_the_lists(seeded):
    app, s = seeded[20]
    doctor = s["doctor"]
    dash = doctor.get("/api/dashboard").json()

    def total(query=""):
        return doctor.get(f"/api/cases?limit=1{query}").json()["total"]

    assert dash["cases_total"] == total() == 20
    assert dash["cases_this_week"] == total("&days=7")
    assert dash["cases_flagged"] == total("&flagged=true")
    assert dash["cases_to_review"] == total("&review=pending")
    assert dash["patient_cases"] == 0 and dash["patients_linked"] == 20
    assert sum(1 for q in statements_of(app, doctor, "/api/dashboard") if q.startswith("SELECT count(")) == 1
