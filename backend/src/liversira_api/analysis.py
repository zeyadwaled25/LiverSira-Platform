"""Case analysis off the request path: a small worker pool in the API process (no new service).

``POST /api/cases`` with ``Prefer: respond-async`` checks the upload as before, records an
``AnalysisJob`` (pending) and answers 202 at once. A worker thread then runs exactly what the
synchronous request runs (``routers.cases.analyse_and_save``: the models, the case, its inference
records and the ``case.create`` audit event, or the failure audit) and marks the job done (with the
case) or failed (with the status and message the request would have answered). The app polls
``GET /api/cases/jobs/{id}``.

- ``LIVERSIRA_ANALYSIS_WORKERS`` (default 1): analyses at a time. On the free CPU Space one at a time
  is fastest overall; more only share the same cores.
- ``LIVERSIRA_ANALYSIS_QUEUE`` (default 8): uploads that may wait. Beyond that, 503 with Retry-After.
  ``0`` turns background analysis off: every upload is analysed in its request, header or not.
- A job still pending after ``LIVERSIRA_ANALYSIS_TIMEOUT_SECONDS`` (default 600; the process
  restarted or crashed meanwhile, its upload is gone) is failed when it is next read.

Without the header the request analyses in place, as before (the phone app, and any installed copy
of it, keeps working unchanged).
"""

import logging
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import delete

from liversira_api.models import AnalysisJob

log = logging.getLogger(__name__)

PENDING, DONE, FAILED = "pending", "done", "failed"
INTERRUPTED = "The analysis was interrupted (the server restarted). Upload the case again."
INTERNAL = "Internal server error"
KEEP_FINISHED = timedelta(days=1)
# The analysis time per job, beside the routes on the admin's Response times table.
LATENCY_ROUTE = "POST /api/cases (background analysis)"


def now() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime | None) -> datetime | None:
    return value if value is None or value.tzinfo else value.replace(tzinfo=timezone.utc)


class AnalysisQueue:
    def __init__(self, database, workers: int = 1, max_waiting: int = 8, latency=None):
        self.database, self.max_waiting, self.latency = database, max_waiting, latency
        self.executor = ThreadPoolExecutor(max_workers=max(workers, 1), thread_name_prefix="analysis")
        self._lock = threading.Lock()
        self._queued = 0  # places taken: reserved, submitted and not finished

    @property
    def enabled(self) -> bool:
        """False with LIVERSIRA_ANALYSIS_QUEUE=0: the request analyses in place, as without the header."""
        return self.max_waiting > 0

    def reserve(self) -> bool:
        """Take a place in the queue, or see that it is full: one check-and-take, so concurrent uploads
        never go past ``max_waiting``. A place taken is given back by the job when it finishes, or by
        ``release`` when the job could not be created or submitted."""
        with self._lock:
            if self._queued >= self.max_waiting:
                return False
            self._queued += 1
            return True

    def release(self) -> None:
        with self._lock:
            self._queued -= 1

    def new_job(self, db, user_id: int) -> AnalysisJob:
        """A pending job, committed (so a poll on any instance finds it). Finished jobs older than a day go."""
        db.execute(delete(AnalysisJob).where(AnalysisJob.status != PENDING,
                                             AnalysisJob.finished_at < now() - KEEP_FINISHED))
        job = AnalysisJob(id=secrets.token_hex(16), user_id=user_id, status=PENDING, created_at=now())
        db.add(job)
        db.commit()
        return job

    def submit(self, job_id: str, work) -> None:
        """Run ``work(db) -> case id`` in a worker, with its own database session, in a place taken with
        ``reserve`` (the worker gives it back when it finishes)."""
        self.executor.submit(self._run, job_id, work)

    def _run(self, job_id: str, work) -> None:
        start = time.perf_counter()
        status = 200
        try:
            with self.database.sessions() as db:
                job = db.get(AnalysisJob, job_id)
                job.started_at = now()
                db.commit()
                try:
                    job.case_id, job.status = work(db), DONE
                except HTTPException as exc:
                    db.rollback()  # what the request had not committed (its failure audit is committed)
                    job = db.get(AnalysisJob, job_id)
                    job.status, job.error_status, job.error_detail = FAILED, exc.status_code, str(exc.detail)[:300]
                    status = exc.status_code
                except Exception as exc:  # noqa: BLE001
                    # As the request's own handler does: the type only, the message could quote the report.
                    log.error("background analysis failed (%s)", type(exc).__name__)
                    db.rollback()
                    job = db.get(AnalysisJob, job_id)
                    job.status, job.error_status, job.error_detail = FAILED, 500, INTERNAL
                    status = 500
                job.finished_at = now()
                db.commit()
        except Exception as exc:  # noqa: BLE001 (the database itself failed: the job stays pending, then times out)
            log.error("could not record the background analysis (%s)", type(exc).__name__)
        finally:
            with self._lock:
                self._queued -= 1
            if self.latency is not None:
                self.latency.record(LATENCY_ROUTE, (time.perf_counter() - start) * 1000, status)

    def shutdown(self) -> None:
        self.executor.shutdown(wait=True)  # let a running analysis finish and record itself


def expire_if_stale(job: AnalysisJob, timeout_seconds: int) -> bool:
    """A job pending too long lost its upload with its process: failed, read lazily (no scheduler)."""
    if job.status == PENDING and aware(job.created_at) <= now() - timedelta(seconds=timeout_seconds):
        job.status, job.error_status, job.error_detail, job.finished_at = FAILED, 503, INTERRUPTED, now()
        return True
    return False
