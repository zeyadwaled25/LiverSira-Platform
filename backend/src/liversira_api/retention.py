"""Research-demo retention (audit Slice 2, F-04, decision N-03).

With ``LIVERSIRA_DEMO_RETENTION_DAYS`` = N > 0, every new case gets ``expires_at`` = creation + N days,
and expired cases are deleted with their image, report and inference records: at start-up, then
every hour while the API runs, or by hand:

    python -m liversira_api.retention              # delete expired cases now
    python -m liversira_api.retention --backfill   # also give older cases (no expiry yet) one

Only rows whose ``expires_at`` has passed are deleted. Cases without an expiry are never touched.
"""

import argparse
import logging
import os
import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from liversira_api.models import Case

log = logging.getLogger(__name__)


def expiry_for(created: datetime, days: int) -> datetime | None:
    return created + timedelta(days=days) if days > 0 else None


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite drops the zone


def purge_expired(db: Session, now: datetime | None = None, on_delete=None) -> int:
    """Delete the cases whose ``expires_at`` has passed. ``on_delete(case)`` runs before each delete."""
    now = now or datetime.now(timezone.utc)
    # SKIP LOCKED (PostgreSQL; nothing on SQLite): when several instances purge at the same moment (they
    # all do at start-up), each deletes the rows the others have not taken, instead of failing on them.
    rows = db.scalars(select(Case).where(Case.expires_at.is_not(None), Case.expires_at <= now)
                      .with_for_update(skip_locked=True)).all()
    for row in rows:
        if on_delete:
            on_delete(row)
        db.delete(row)
    db.commit()
    return len(rows)


def backfill_expiry(db: Session, days: int) -> int:
    """Give cases without an expiry one, counted from their creation. Returns how many."""
    if days <= 0:
        return 0
    rows = db.scalars(select(Case).where(Case.expires_at.is_(None))).all()
    for row in rows:
        row.expires_at = expiry_for(_aware(row.created_at), days)
    db.commit()
    return len(rows)


class RetentionWorker:
    """Deletes expired cases every ``interval`` seconds in a daemon thread."""

    def __init__(self, database, interval: float = 3600.0, on_delete_factory=None):
        self.database, self.interval = database, interval
        self.on_delete_factory = on_delete_factory
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="liversira-retention", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def run_once(self) -> int:
        with self.database.sessions() as db:
            on_delete = self.on_delete_factory(db) if self.on_delete_factory else None
            count = purge_expired(db, on_delete=on_delete)
        if count:
            log.info("retention: deleted %d expired case(s)", count)
        return count

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception:
                log.exception("retention run failed")
            self._stop.wait(self.interval)


def main() -> None:
    from liversira_api.audit import record_retention_delete
    from liversira_api.config import load_settings
    from liversira_api.db import Database

    logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--backfill", action="store_true", help="give cases without an expiry one first")
    args = parser.parse_args()
    settings = load_settings({**os.environ, "LIVERSIRA_JWT_SECRET": os.environ.get("LIVERSIRA_JWT_SECRET") or
                              "x" * 32})
    database = Database(settings.database_url)
    with database.sessions() as db:
        if args.backfill:
            print(f"expiry set on {backfill_expiry(db, settings.demo_retention_days)} case(s)")
        print(f"deleted {purge_expired(db, on_delete=record_retention_delete(db))} expired case(s)")


if __name__ == "__main__":
    main()
