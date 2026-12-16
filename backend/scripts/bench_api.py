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
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tests"))  # the fake models and sign-up helpers of the tests

import bcrypt  # noqa: E402

_gensalt = bcrypt.gensalt
bcrypt.gensalt = lambda rounds=4, prefix=b"2b": _gensalt(4, prefix)  # seeding speed only: 4 rounds, not 12


from liversira_api.config import Settings  # noqa: E402
from liversira_api.main import create_app  # noqa: E402

from test_cases import FakeModels, SECRET  # noqa: E402
from test_query_counts import count_queries, endpoints, seed  # noqa: E402


def fresh_database(url: str) -> None:
    from sqlalchemy import create_engine, text

    from liversira_api.db import normalize_url

    engine = create_engine(normalize_url(url))
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()


def pct(values: list[float], p: float) -> float:
    values = sorted(values)
    k = (len(values) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def measure(app, s: dict, runs: int) -> dict:
    out = {}
    for name, who, url in endpoints(s):
        client = s[who]
        with count_queries(app.state.database.engine) as n:
            r = client.get(url)
        assert r.status_code == 200, (name, r.status_code, r.text[:200])
        gz = client.get(url, headers={"Accept-Encoding": "gzip, br"})
        times = []
        for _ in range(runs):
            t = time.perf_counter()
            client.get(url, headers={"Accept-Encoding": "gzip, br"})
            times.append((time.perf_counter() - t) * 1000)
        out[name] = {"queries": n(), "bytes": len(r.content), "wire_bytes": gz.num_bytes_downloaded,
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
