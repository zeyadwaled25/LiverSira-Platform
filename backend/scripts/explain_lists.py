"""EXPLAIN ANALYZE the SQL the list endpoints send, on a PostgreSQL database with realistic volume.

    cd backend
    python scripts/explain_lists.py --db postgresql://liversira:liversira@localhost:5432/liversira_bench \
        --revision 0010 > before.txt      # the schema before the composite indexes
    python scripts/explain_lists.py --db ... > after.txt   # head

The database is DROPPED and migrated to ``--revision``. One doctor ("the doctor") gets ``--cases``
cases and 50 linked patients; ``--doctors`` other doctors get ``--others`` cases each and 100 care
links each. Every case is a copy of one real case made through the API (synthetic image and report),
spread over two years, so the rows have the real ``content`` size. The data is the same on every run
(fixed random seed). Each endpoint is then called once through the API, its statements are captured,
and each one is run again under ``EXPLAIN (ANALYZE, BUFFERS)`` with its own parameters.
"""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tests"))

import bcrypt  # noqa: E402

_gensalt = bcrypt.gensalt
bcrypt.gensalt = lambda rounds=4, prefix=b"2b": _gensalt(4, prefix)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import event, text  # noqa: E402

from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402
from liversira_api.migrate import ALEMBIC_INI  # noqa: E402
from liversira_api.policies.patients import CONSENT_VERSION  # noqa: E402

from bench_api import fresh_database  # noqa: E402
from test_cases import C1, FakeModels, SECRET, post_case  # noqa: E402
from test_care_links import PATIENT, claim, verified_doctor  # noqa: E402
from test_identity import admin_client  # noqa: E402

SKIP = ("FROM users", "FROM doctor_profiles", "INSERT", "UPDATE", "alembic_version")


def migrate(url: str, revision: str) -> None:
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url)
    config.attributes["configured_logging"] = True
    command.upgrade(config, revision)


def seed(app, cases: int, doctors: int, others: int) -> dict:
    admin = admin_client(app)
    doctor = verified_doctor(app, admin, "doc@example.com")
    assert post_case(doctor, C1).status_code == 201
    patients = []
    for i in range(50):
        inv = doctor.post("/api/patients", json={**PATIENT, "display_name": f"Synthetic {i}"}).json()
        client, r = claim(app, inv["invite_token"], email=f"p{i}@example.com")
        assert r.status_code == 201, r.text
        patients.append(inv["patient"]["id"])
    me = doctor.get("/api/auth/me").json()["id"]
    sql = f"""
    SELECT setseed(0.25);
    -- other doctors (accounts only: they never sign in here)
    INSERT INTO users (email, full_name, password_hash, created_at, primary_role, account_status, token_version)
    SELECT 'other' || g || '@example.com', 'Dr Other ' || g, 'x', now(), 'DOCTOR', 'ACTIVE', 0
    FROM generate_series(1, {doctors}) g;
    -- synthetic patient profiles for them, and 100 care links each
    INSERT INTO patient_profiles (public_ref, display_name, synthetic, created_at)
    SELECT 'P-BULK' || g, 'Bulk ' || g, true, now() FROM generate_series(1, {doctors * 100}) g;
    INSERT INTO care_links (patient_id, doctor_user_id, status, created_at)
    SELECT p.id, u.id, CASE WHEN random() < 0.8 THEN 'ACTIVE' ELSE 'ENDED' END, now()
    FROM (SELECT id, row_number() OVER (ORDER BY id) - 1 AS n FROM patient_profiles
          WHERE public_ref LIKE 'P-BULK%') p
    JOIN (SELECT id, row_number() OVER (ORDER BY id) - 1 AS n FROM users WHERE email LIKE 'other%') u
      ON u.n = p.n / 100;
    -- cases: copies of the real one, spread over two years
    CREATE TEMP TABLE template AS SELECT * FROM cases WHERE user_id = {me} LIMIT 1;
    INSERT INTO cases (user_id, image_name, image_type, image_sha256, report_text, same_exam, image_label,
                       image_status, report_status, flag_count, flag_fields, content, created_at, liver_confirmed,
                       visibility_state, case_type, review_state, data_attestation, review_priority, patient_id)
    SELECT owner, 'scan-' || g || '.png', t.image_type, t.image_sha256, t.report_text, t.same_exam, t.image_label,
           CASE WHEN random() < 0.95 THEN 'ok' ELSE 'rejected' END, t.report_status, t.flag_count, t.flag_fields,
           t.content, now() - random() * interval '730 days', true, 'PRIVATE', 'research',
           CASE WHEN random() < 0.6 THEN 'NOT_STARTED' ELSE 'REVIEWED' END, t.data_attestation,
           (ARRAY[NULL, NULL, NULL, 1, 2, 3])[1 + floor(random() * 6)::int], NULL
    FROM template t,
         LATERAL (SELECT g, CASE WHEN g <= {cases} THEN {me}
                  ELSE (SELECT min(id) FROM users WHERE email LIKE 'other%') + (g - {cases} - 1) % {doctors} END
                  AS owner FROM generate_series(1, {cases + doctors * others}) g) s;
    -- the first linked patient's whole history: 200 examinations by the doctor
    UPDATE cases SET patient_id = {patients[0]}, case_type = 'patient', visibility_state = 'CARE_TEAM'
    WHERE id IN (SELECT id FROM cases WHERE user_id = {me} ORDER BY id DESC LIMIT 200);
    """
    with app.state.database.engine.begin() as conn:
        for statement in sql.split(";"):
            if statement.strip():
                conn.execute(text(statement))
    with app.state.database.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("VACUUM ANALYZE"))
    case_id = doctor.get("/api/cases?limit=1").json()["items"][0]["id"]
    # The cursors that start at the same places as offset=1000 and offset=4000.
    cursors = {n: doctor.get(f"/api/cases?limit=20&offset={n - 20}").json()["next_cursor"] for n in (1000, 4000)}
    return {"doctor": doctor, "patient_id": patients[0], "case_id": case_id, "consent": CONSENT_VERSION,
            "cursors": cursors}


def endpoints(s: dict) -> list[tuple[str, str]]:
    return [
        ("GET /api/cases?limit=20", "/api/cases?limit=20"),
        ("GET /api/cases?limit=20&offset=1000", "/api/cases?limit=20&offset=1000"),
        ("GET /api/cases?limit=20&cursor (at 1000)", f"/api/cases?limit=20&cursor={s['cursors'][1000]}"),
        ("GET /api/cases?limit=20&offset=4000", "/api/cases?limit=20&offset=4000"),
        ("GET /api/cases?limit=20&cursor (at 4000)", f"/api/cases?limit=20&cursor={s['cursors'][4000]}"),
        ("GET /api/cases?review=pending&days=30", "/api/cases?review=pending&days=30&limit=20"),
        ("GET /api/cases?patient_id", f"/api/cases?patient_id={s['patient_id']}&limit=20"),
        ("GET /api/dashboard", "/api/dashboard"),
        ("GET /api/patients", "/api/patients"),
        ("GET /api/patients/{id}/record", f"/api/patients/{s['patient_id']}/record"),
        ("GET /api/cases/{id}", f"/api/cases/{s['case_id']}"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, help="a scratch PostgreSQL database URL (it is dropped)")
    parser.add_argument("--revision", default="head")
    parser.add_argument("--cases", type=int, default=5000, help="the doctor's cases")
    parser.add_argument("--doctors", type=int, default=200)
    parser.add_argument("--others", type=int, default=300, help="cases per other doctor")
    args = parser.parse_args()
    fresh_database(args.db)
    migrate(args.db, args.revision)
    app = create_app(Settings(database_url=args.db, jwt_secret=SECRET, phase2_registry=True, max_upload_mb=2,
                              auth_rate_limit_per_minute=0), FakeModels())
    s = seed(app, args.cases, args.doctors, args.others)
    engine = app.state.database.engine
    with engine.connect() as conn:
        total = conn.execute(text("SELECT count(*) FROM cases")).scalar()
        links = conn.execute(text("SELECT count(*) FROM care_links")).scalar()
        indexes = conn.execute(text("SELECT indexname FROM pg_indexes WHERE tablename IN ('cases', 'care_links') "
                                    "ORDER BY 1")).scalars().all()
    print(f"# revision {args.revision}: {total} cases, {links} care links; the doctor has {args.cases} cases")
    print(f"# indexes on cases/care_links: {', '.join(indexes)}\n")
    for name, url in endpoints(s):
        seen = []

        def hit(conn, cursor, statement, parameters, context, executemany):
            seen.append((statement, parameters))

        event.listen(engine, "before_cursor_execute", hit)
        r = s["doctor"].get(url)
        event.remove(engine, "before_cursor_execute", hit)
        assert r.status_code == 200, (url, r.text)
        print(f"## {name}\n")
        for statement, parameters in seen:
            if any(k in statement for k in SKIP) and "FROM cases" not in statement:
                continue
            with engine.connect() as conn:
                plan = conn.exec_driver_sql("EXPLAIN (ANALYZE, BUFFERS) " + statement, parameters).scalars().all()
            print("```sql\n" + " ".join(statement.split())[:400] + "\n```\n```")
            print("\n".join(plan) + "\n```\n")
    engine.dispose()


if __name__ == "__main__":
    main()
