"""Cases: one ultrasound image plus, optionally, the report from the same examination.

This is what the web app's New case and Case review screens use. Each case is saved to the
signed-in user's history with its image, so it can be reviewed again; deleting it deletes both.
"""

import base64
import hashlib
import json
import logging
from dataclasses import dataclass
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy import case as sa_case
from sqlalchemy import and_, func, or_, select, tuple_
from sqlalchemy.orm import joinedload, load_only

from liversira_api import analysis, audit

from liversira_api.ai.adapter import ModelUnavailable, cv_record, nlp_record
from liversira_api.cases import build_case, review_priority
from liversira_api.deidentify import DEIDENTIFY_VERSION, deidentify
from liversira_api.deps import ActorDep, CorrelationDep, DbDep, ModelsDep, SettingsDep
from liversira_api.inferences import add_inference
from liversira_api.identity.patients import accessible_patients, care_access_for, doctor_link, view_access_for
from liversira_api.models import AnalysisJob, Case, PatientProfile, User
from liversira_api.policies import Actor, forbidden, not_found, require
from liversira_api.policies.patients import has_care_access, shares_history
from liversira_api.policies.cases import (
    can_create_research_case,
    can_delete_case,
    can_list_own_cases,
    can_read_case,
    can_view_case,
)
from liversira_api.retention import expiry_for
from liversira_api.storage import get_storage, strip_metadata
from liversira_api.tracing import model_span
from liversira_api.routers.predictions import read_image, read_upload
from liversira_api.schemas import CaseOut, CasePage, InferenceOut
from liversira_api.validation import IMAGE_CHECKS_VERSION, validate_image

router = APIRouter(prefix="/api/cases", tags=["cases"])
log = logging.getLogger(__name__)

CASE_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg"}
WRONG_FILE = "This file could not be used. Upload a JPG or PNG image."
REPORT_FAILED = "The report reader failed on this report, so it was not analysed. Try again in a minute."
DOCTORS_ONLY = "Only a doctor's account can analyse cases"
IMAGE_UNAVAILABLE = "The image model is not available on this server. Try again later."
ATTESTATION = "synthetic_or_deidentified:v1"  # the uploader ticked it (API clients may still send it)
# Says what was done, and only that: the report went through the rules and the image's metadata was
# stripped. It does NOT say the image is de-identified (text burned into the pixels is not checked).
AUTO_ATTESTATION = "report_rules_only:" + DEIDENTIFY_VERSION
BUSY = "Many cases are being analysed right now. Try again in a few seconds."
LIVER_REFUSED = "The image was marked as not showing the liver (liver_confirmed=false): it is not analysed."


@router.post("/validate", responses={413: {"description": "File too large"}})
def validate(actor: ActorDep, settings: SettingsDep,
             image: Annotated[UploadFile, File(description="The image to check (JPG or PNG)")]) -> dict:
    """Check an image before analysis: file, size, Doppler/CEUS colour (refused), and heuristic
    checks for blur, exposure and an ultrasound-like frame (warnings). Nothing is stored. The
    ``liver`` check is automatic and follows the frame check: no model here checks the organ."""
    require(can_create_research_case(actor), forbidden(DOCTORS_ONLY))
    return validate_image(read_upload(image, settings.max_upload_mb))


def case_out(row: Case) -> dict:
    return {"id": row.id, "created_at": row.created_at, **row.content, "liver_confirmed": row.liver_confirmed,
            "visibility_state": row.visibility_state, "case_type": row.case_type, "review_state": row.review_state,
            "data_attestation": row.data_attestation, "expires_at": row.expires_at, "inferences": row.inferences,
            "patient_id": row.patient_id, "doctor_user_id": row.user_id, "doctor_name": row.doctor_name}


def validation_record(checks: dict, liver_confirmed: bool, liver_check: str = "automatic") -> dict:
    """What the image checks found, kept with the image inference (the input's validation result)."""
    return {"checks_version": IMAGE_CHECKS_VERSION, "ok": checks["ok"], "format": checks["format"],
            "width": checks["width"], "height": checks["height"], "liver_confirmed": liver_confirmed,
            "liver_check": liver_check,
            "checks": [{k: c[k] for k in ("id", "status", "heuristic", "value")} for c in checks["checks"]]}


class JobOut(BaseModel):
    id: str
    status: Literal["pending", "done", "failed"]
    case_id: int | None = Field(None, description="The case, once done")
    error_status: int | None = Field(None, description="When failed: the status the synchronous request would "
                                                       "have answered (503 model unavailable, 500...)")
    error_detail: str | None = None
    created_at: datetime
    finished_at: datetime | None = None


def job_out(job: AnalysisJob) -> JobOut:
    return JobOut(id=job.id, status=job.status, case_id=job.case_id, error_status=job.error_status,
                  error_detail=job.error_detail, created_at=analysis.aware(job.created_at),
                  finished_at=analysis.aware(job.finished_at))


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED,
             responses={202: {"model": JobOut, "description": "With Prefer: respond-async: the case is being "
                                                               "analysed; poll the job (Location)"},
                        413: {"description": "File too large"}, 415: {"description": "Not a JPG or PNG image"},
                        503: {"description": "The image model is missing on the server, or (async) the "
                                             "analysis queue is full"}})
def create_case(actor: ActorDep, request: Request, db: DbDep, models: ModelsDep, settings: SettingsDep,
                correlation_id: CorrelationDep,
                image: Annotated[UploadFile, File(description="One B-mode liver ultrasound image (JPG or PNG)")],
                report_text: Annotated[str | None, Form(description="The radiology report text, if any")] = None,
                same_exam: Annotated[bool, Form(description="The image and report are from the same examination "
                                                           "(the web app sends true unless the doctor says "
                                                           "they are not)")] = False,
                liver_confirmed: Annotated[bool | None, Form(description="Optional. Left out, the automatic "
                                                                        "organ check decides; false refuses the "
                                                                        "image")] = None,
                deidentified_confirmed: Annotated[bool | None, Form(description="Optional. Identifiers are "
                                                                               "always removed from the report "
                                                                               "automatically, and the image's "
                                                                               "metadata is stripped")] = None,
                patient_id: Annotated[int | None, Form(description="Phase 2: the patient this examination is for. "
                                                                   "Needs a verified doctor with an active care "
                                                                   "link and consent; 404 otherwise")] = None,
                ) -> dict:
    """Analyse a case and save it. The image must pass the checks of ``/validate`` (422 otherwise).
    The organ check is automatic (``liver_confirmed=false`` still refuses). Names, IDs, dates, phone
    numbers and e-mails are removed from the report automatically before it is read or stored
    (``content.deidentification`` says how many), and the stored image has no metadata. The report is optional; without ``same_exam``
    the image and report results are not compared. If only the report reader is missing, the case is
    still analysed and its report part says so (status ``unavailable``). Each model run is stored as
    an immutable inference record with its provenance (``inferences``). Doctors only; the case is the
    doctor's PRIVATE research case.

    With the header ``Prefer: respond-async`` (the web app) the checks above still run first, then the
    answer is ``202`` with a job at once (unless LIVERSIRA_ANALYSIS_QUEUE=0: then ``201`` as without it), and the models run in a background worker
    (``liversira_api.analysis``): poll ``GET /api/cases/jobs/{id}``. The case, its inference records
    and its audit events are the same either way."""
    upload = prepare_case(actor, request, db, settings, image, report_text, same_exam, liver_confirmed,
                          deidentified_confirmed, patient_id)
    snapshot = RequestSnapshot.of(request)
    queue = getattr(request.app.state, "analysis", None)
    if queue is not None and queue.enabled and "respond-async" in request.headers.get("prefer", "").lower():
        if not queue.reserve():
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, BUSY, headers={"Retry-After": "10"})
        try:
            job = queue.new_job(db, actor.user_id)

            def work(job_db):
                def done(row):
                    found = job_db.get(AnalysisJob, job.id)
                    found.case_id, found.status = row.id, analysis.DONE
                return analyse_and_save(job_db, actor, snapshot, models, settings, correlation_id, upload,
                                        before_commit=done).id

            queue.submit(job.id, work)
        except BaseException:
            queue.release()  # no job runs in this place: give it back
            raise
        return JSONResponse(job_out(job).model_dump(mode="json"), status_code=status.HTTP_202_ACCEPTED,
                            headers={"Location": f"/api/cases/jobs/{job.id}", "Preference-Applied": "respond-async"})
    return case_out(analyse_and_save(db, actor, snapshot, models, settings, correlation_id, upload))


@dataclass
class RequestSnapshot:
    """What the audit trail reads from a request, kept for a worker that runs after the answer was sent."""

    app: object
    client: object
    state: object

    @classmethod
    def of(cls, request: Request) -> "RequestSnapshot":
        return cls(app=request.app, client=request.client,
                   state=SimpleNamespace(correlation_id=getattr(request.state, "correlation_id", None)))


@dataclass
class CaseUpload:
    """An upload that passed every check before the models: what ``analyse_and_save`` needs."""

    data: bytes
    picture: object  # PIL image, as the model reads it
    checks: dict
    name: str
    report_text: str | None
    removed: dict
    same_exam: bool
    liver_confirmed: bool | None
    deidentified_confirmed: bool | None
    patient_id: int | None
    care_link_id: int | None


def prepare_case(actor, request, db, settings, image, report_text, same_exam, liver_confirmed,
                 deidentified_confirmed, patient_id) -> CaseUpload:
    """Everything before the models: role, file, image checks, organ, care access, report length and
    de-identification. Any refusal here is the request's own answer, in both modes."""
    require(can_create_research_case(actor), forbidden(DOCTORS_ONLY))
    data = read_upload(image, settings.max_upload_mb)
    picture = read_image(data, set(CASE_FORMATS), WRONG_FILE)
    # The same checks as /validate: an image they refuse never reaches the model.
    checks = validate_image(data)
    failed = [c for c in checks["checks"] if c["status"] == "fail"]
    if failed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, failed[0]["message"])
    if liver_confirmed is False:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, LIVER_REFUSED)
    link = None
    if patient_id is not None:
        # Phase 2 only (synthetic patients); refused before any model runs.
        patient = db.get(PatientProfile, patient_id) if settings.phase2_registry else None
        link = doctor_link(db, actor.user_id, patient_id) if patient is not None else None
        if patient is None or not has_care_access(actor, patient, link):
            audit.record(db, "case.create", actor=actor, outcome=audit.DENIED, request=request, target_type="patient",
                         target_id=patient_id, details={"reason": "no_care_access"}, commit=True)
            raise not_found("Patient not found")
    report_text = report_text if report_text and report_text.strip() else None
    if report_text is not None and len(report_text) > settings.max_report_chars:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"The report is longer than {settings.max_report_chars} characters")
    removed: dict[str, int] = {}
    if report_text is not None:
        # Before any model reads it and before it is stored: the identifiers never reach either.
        report_text, removed = deidentify(report_text)
    return CaseUpload(data=data, picture=picture, checks=checks, name=(image.filename or "image")[:255],
                      report_text=report_text, removed=removed, same_exam=same_exam, liver_confirmed=liver_confirmed,
                      deidentified_confirmed=deidentified_confirmed, patient_id=patient_id,
                      care_link_id=link.id if link is not None else None)


def analyse_and_save(db, actor, request, models, settings, correlation_id, upload: CaseUpload,
                     before_commit=None) -> Case:
    """The models, then the case with its image, inference records and ``case.create`` audit event, in
    one commit (``before_commit`` adds to it). The same code in the request and in the worker."""
    data, picture, checks, report_text = upload.data, upload.picture, upload.checks, upload.report_text
    same_exam, liver_confirmed, removed = upload.same_exam, upload.liver_confirmed, upload.removed
    try:
        with model_span(request.app, "cv") as outcome:
            image_result = models.predict_image(picture)
            outcome(image_result.get("status", "ok") if isinstance(image_result, dict) else "ok")
    except ModelUnavailable:
        # The reason (file paths, hashes) is in the server log, not in the answer (audit F-18).
        audit.record(db, "case.create", actor=actor, outcome=audit.FAILURE, request=request,
                     details={"reason": "image_model_unavailable"}, commit=True)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, IMAGE_UNAVAILABLE)
    report_result = None
    report_error = None
    report_error_kind = None
    if report_text is not None:
        try:
            with model_span(request.app, "nlp") as outcome:
                report_result = models.analyze_report(report_text)
                outcome("ok")
        except ModelUnavailable:
            report_error_kind = "unavailable"  # the case's report part says it was not analysed
        except Exception as exc:
            # A failure while reading this report (for example, the ClinicalBERT base checkpoint could
            # not be downloaded) must not lose the image result: the case is saved without the report.
            # Only the exception type is logged: its message or traceback could quote the report.
            log.error("the report reader failed on a report (%s)", type(exc).__name__)
            report_error = REPORT_FAILED
            report_error_kind = "failed"
    name = upload.name
    content = build_case(image_result, name, report_text, report_result, same_exam, report_error)
    content["deidentification"] = {"version": DEIDENTIFY_VERSION, "removed": removed,
                                   "image_metadata_stripped": True,
                                   # Nothing reads the pixels as text: a name printed on the scan stays.
                                   "image_burned_in_text": "not_checked"}
    if report_text is not None:
        # What "same examination" rests on: the uploader's statement. Nothing checks that the image
        # and the report come from the same patient or visit; the comparison is only a consistency
        # check between the report reader's findings and the image label.
        content["same_exam_basis"] = {"same_exam": same_exam, "source": "uploader_statement",
                                      "verified_by_system": False}
    image_sha = hashlib.sha256(data).hexdigest()
    now = datetime.now(timezone.utc)
    row = Case(
        user_id=actor.user_id, image_name=name, image_type=CASE_FORMATS[picture.format],
        image_sha256=image_sha, image_data=None, report_text=report_text,
        same_exam=same_exam, image_label=content["image"]["label"], image_status=content["image"]["status"],
        report_status=content["report"]["status"] if content["report"] else None,
        flag_count=len(content["flags"]), flag_fields=sorted({f["field_name"] for f in content["flags"]}),
        review_priority=review_priority(content), content=content, liver_confirmed=True,
        data_attestation=ATTESTATION if upload.deidentified_confirmed else AUTO_ATTESTATION, created_at=now,
        expires_at=expiry_for(now, settings.demo_retention_days),
    )
    if upload.care_link_id is not None:
        # A patient's examination: seen by the care team, never deleted by the demo retention (D-08).
        row.patient_id, row.care_link_id = upload.patient_id, upload.care_link_id
        row.case_type, row.visibility_state, row.expires_at = "patient", "CARE_TEAM", None
    # The stored copy has no metadata (EXIF, text chunks); the model read the upload itself (F-04).
    stored, width, height = strip_metadata(picture)
    get_storage().save(row, stored, CASE_FORMATS[picture.format], image_sha, actor.user_id, True, width, height)
    db.add(row)
    add_inference(db, row, cv_record(models, image_result, image_sha, validation_record(checks, True, "manual" if liver_confirmed else "automatic")),
                  correlation_id)
    if report_text is not None:
        report_sha = hashlib.sha256(report_text.encode("utf-8")).hexdigest()
        add_inference(db, row, nlp_record(models, report_result, report_sha, report_error_kind), correlation_id)
    db.flush()
    audit.record(db, "case.create", actor=actor, target_type="case", target_id=row.id, request=request,
                 details={"inferences": [i.id for i in row.inferences], "image_status": row.image_status,
                          "report_status": row.report_status, "patient_id": row.patient_id})
    if before_commit is not None:
        before_commit(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, actor: ActorDep, db: DbDep, settings: SettingsDep) -> JobOut:
    """A background analysis (``POST /api/cases`` with ``Prefer: respond-async``): pending, done with its
    ``case_id``, or failed with the status and message the request would have answered. Only for the
    doctor who uploaded it (404 for anyone else)."""
    job = db.get(AnalysisJob, job_id[:32])
    require(job is not None and job.user_id == actor.user_id, not_found("Analysis not found"))
    if analysis.expire_if_stale(job, settings.analysis_timeout_seconds):
        db.commit()
    return job_out(job)


@router.get("", response_model=CasePage)
def list_cases(actor: ActorDep, db: DbDep,
               flagged: Annotated[bool | None, Query(description="Only cases that need checking first (true: a "
                                                                 "review flag, or a count above 0 from C3) or "
                                                                 "not (false)")] = None,
               q: Annotated[str | None, Query(max_length=120, description="Search the image file name")] = None,
               patient_id: Annotated[int | None, Query(description="Only this linked patient's cases")] = None,
               review: Annotated[Literal["pending", "done"] | None,
                                 Query(description="pending: a usable result not yet reviewed (as the dashboard "
                                                   "counts it); done: reviewed")] = None,
               days: Annotated[int | None, Query(ge=1, le=366, description="Only cases from the last N days")] = None,
               sort: Annotated[Literal["newest", "priority"], Query(
                   description="newest first, or the review order: critical flags, review flags, counts above 0 "
                               "from C3, then the rest (newest first within each)")] = "newest",
               limit: Annotated[int, Query(ge=1, le=100)] = 20,
               offset: Annotated[int, Query(ge=0)] = 0,
               cursor: Annotated[str | None, Query(max_length=200, description=(
                   "Continue after a page: its next_cursor. Keeps its place when cases are added or deleted "
                   "meanwhile, and costs the same on every page. Use with the same filters and sort; offset "
                   "must be 0"))] = None) -> CasePage:
    """The signed-in doctor's cases, newest first: research cases, and patients' cases while the care
    link and consent are open. With ``patient_id`` of a patient the doctor may open: that patient's whole
    history, including cases other linked doctors filed (``doctor_user_id`` says whose)."""
    require(can_list_own_cases(actor), forbidden(DOCTORS_ONLY))
    open_patients = accessible_patients(db, actor)
    where = [Case.user_id == actor.user_id,
             or_(Case.patient_id.is_(None), Case.patient_id.in_([p.id for p in open_patients]))]
    if patient_id is not None and any(p.id == patient_id and shares_history(p) for p in open_patients):
        # A linked patient's whole history, whoever filed each case (read only for the others' cases).
        where = [Case.patient_id == patient_id]
    if flagged is not None:
        where.append(Case.review_priority.is_not(None) if flagged else Case.review_priority.is_(None))
    if patient_id is not None:
        where.append(Case.patient_id == patient_id)
    if review == "pending":
        where += [Case.review_state == "NOT_STARTED", Case.image_status == "ok"]
    elif review == "done":
        where.append(Case.review_state != "NOT_STARTED")
    if days is not None:
        where.append(Case.created_at >= datetime.now(timezone.utc) - timedelta(days=days))
    if q:
        where.append(Case.image_name.ilike(f"%{escape_like(q)}%", escape="\\"))
    total = db.scalar(select(func.count()).select_from(Case).where(*where))
    order = (*priority_order(), Case.created_at.desc(), Case.id.desc()) if sort == "priority" else (
        Case.created_at.desc(), Case.id.desc())
    page = where
    if cursor is not None:
        require(offset == 0, HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Use cursor or offset, not both"))
        page = [*where, after(sort, read_cursor(cursor, sort))]
    rows = db.scalars(select(Case).where(*page).order_by(*order).limit(limit + 1).offset(offset)
                      .options(*summary_only())).all()  # one more row: is there a next page?
    items = rows[:limit]
    return CasePage(items=items, total=total, limit=limit, offset=offset,
                    next_cursor=make_cursor(sort, items[-1]) if len(rows) > limit else None)


# Cursor pagination (keyset): the cursor is the sort key of the page's last case, and the next page is the
# cases after it in the same order. It is a position, not a permission: the filters above still decide
# which cases may be listed, so an edited cursor only moves the start. Offset pagination keeps working.
def sort_key(sort: str) -> list[tuple]:
    """(column, descending) in the list's order. The review order sorts by bucket then priority, which is
    the same order as the priority with "none" counted as 4."""
    key = [(Case.created_at, True), (Case.id, True)]
    return [(func.coalesce(Case.review_priority, 4), False), *key] if sort == "priority" else key


def make_cursor(sort: str, row: Case) -> str:
    values = [row.created_at.isoformat(), row.id]
    if sort == "priority":
        values.insert(0, row.review_priority or 4)
    return base64.urlsafe_b64encode(json.dumps([sort, *values]).encode()).decode().rstrip("=")


def read_cursor(cursor: str, sort: str) -> list:
    bad = HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Not a cursor of this list: start again without it")
    try:
        values = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        require(isinstance(values, list) and values[:1] == [sort] and len(values) == len(sort_key(sort)) + 1, bad)
        *first, created, case_id = values[1:]
        require(all(isinstance(v, int) for v in (*first, case_id)), bad)
        return [*first, datetime.fromisoformat(created), case_id]
    except (ValueError, TypeError):
        raise bad from None


def after(sort: str, values: list):
    """Rows after ``values`` in the list's order. Newest first: (created_at, id) < (t, i), a row-value
    comparison the (user_id, created_at DESC, id DESC) index answers directly. The review order mixes
    directions, so it is written out: (a, b, c) after (x, y, z) column by column."""
    if sort == "newest":
        return tuple_(Case.created_at, Case.id) < tuple_(*values)
    key = sort_key(sort)
    options = []
    for i, (column, descending) in enumerate(key):
        same = [k[0] == v for k, v in zip(key[:i], values[:i])]
        options.append(and_(*same, column < values[i] if descending else column > values[i]))
    return or_(*options)


# What ``CaseSummary`` reads. The lists load these columns only: not ``content`` (the whole review, a
# few kB per case), ``report_text`` or the legacy ``image_data``.
SUMMARY_COLUMNS = (Case.id, Case.created_at, Case.image_name, Case.image_status, Case.image_label, Case.report_status,
                   Case.same_exam, Case.flag_count, Case.flag_fields, Case.expires_at, Case.case_type,
                   Case.review_state, Case.patient_id, Case.user_id, Case.review_priority)


def summary_only():
    """Load options for rows that become ``CaseSummary``: its columns, and the doctor's name in the same
    query. Reading any other column raises instead of quietly sending one more query per row."""
    return (load_only(*SUMMARY_COLUMNS, raiseload=True), joinedload(Case.user).load_only(User.full_name))


def priority_order():
    """ORDER BY the review priority, cases with none last (the same on SQLite and PostgreSQL)."""
    return (sa_case((Case.review_priority.is_(None), 1), else_=0), Case.review_priority)


def escape_like(text: str) -> str:
    """``%`` and ``_`` in a search are plain characters, not wildcards (audit F-20)."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _own(db, actor: Actor, case_id: int, allowed=can_read_case) -> Case:
    """The case if the policy allows it; otherwise a 404 that does not say whether it exists. A
    patient's case also needs care access now (an active link and consent)."""
    row = db.get(Case, case_id)
    require(row is not None and allowed(actor, row, care_access_for(db, actor, row)), not_found("Case not found"))
    return row


def _viewable(db, actor: Actor, case_id: int) -> Case:
    """Read only: also a linked patient's case another doctor filed, when the consent covers it."""
    row = db.get(Case, case_id)
    require(row is not None and can_view_case(actor, row, *view_access_for(db, actor, row)),
            not_found("Case not found"))
    return row


@router.get("/{case_id}", response_model=CaseOut)
def get_case(case_id: int, actor: ActorDep, request: Request, db: DbDep) -> dict:
    """The case: the filing doctor's, or (read only) a linked patient's case filed by another doctor."""
    row = _viewable(db, actor, case_id)
    if row.user_id != actor.user_id:
        audit.record(db, "case.view_shared", actor=actor, target_type="case", target_id=row.id, request=request,
                     details={"patient_id": row.patient_id, "filed_by": row.user_id}, commit=True)
    return case_out(row)


@router.get("/{case_id}/inferences", response_model=list[InferenceOut])
def get_case_inferences(case_id: int, actor: ActorDep, db: DbDep) -> list:
    """The case's immutable AI inference records, with their full provenance."""
    return _viewable(db, actor, case_id).inferences


@router.get("/{case_id}/image", response_class=Response,
            responses={200: {"content": {"image/png": {}, "image/jpeg": {}}}})
def get_case_image(case_id: int, actor: ActorDep, db: DbDep) -> Response:
    """The case's ultrasound image: the stored copy, without metadata (cases saved before Slice 2: as uploaded)."""
    image = get_storage().load(_viewable(db, actor, case_id))
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    return Response(image.data, media_type=image.media_type, headers={"Cache-Control": "private, no-store"})


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case_id: int, actor: ActorDep, request: Request, db: DbDep) -> Response:
    """Delete the case with its image, report and inference records (private research cases only)."""
    row = _own(db, actor, case_id)
    require(can_delete_case(actor, row), forbidden("A case linked to a patient follows the retention policy"))
    audit.record(db, "case.delete", actor=actor, target_type="case", target_id=row.id, request=request,
                 details={"inferences": [i.id for i in row.inferences]})
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
