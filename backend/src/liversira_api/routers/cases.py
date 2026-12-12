"""Cases: one ultrasound image plus, optionally, the report from the same examination.

This is what the web app's New case and Case review screens use. Each case is saved to the
signed-in user's history with its image, so it can be reviewed again; deleting it deletes both.
"""

import hashlib
import logging
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select

from liversira_api.ai.adapter import ModelUnavailable, cv_record, nlp_record
from liversira_api.cases import build_case
from liversira_api.deps import CorrelationDep, DbDep, ModelsDep, SettingsDep, UserDep
from liversira_api.inferences import add_inference
from liversira_api.models import Case
from liversira_api.retention import expiry_for
from liversira_api.storage import get_storage, strip_metadata
from liversira_api.routers.predictions import read_image, read_upload
from liversira_api.schemas import CaseOut, CasePage, InferenceOut
from liversira_api.validation import IMAGE_CHECKS_VERSION, validate_image

router = APIRouter(prefix="/api/cases", tags=["cases"])
log = logging.getLogger(__name__)

CASE_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg"}
WRONG_FILE = "This file could not be used. Upload a JPG or PNG image."
REPORT_FAILED = "The report reader failed on this report, so it was not analysed. Try again in a minute."
IMAGE_UNAVAILABLE = "The image model is not available on this server. Try again later."
ATTESTATION = "synthetic_or_deidentified:v1"
ATTESTATION_REQUIRED = ("Confirm that the image and report are synthetic or de-identified, with no names, IDs or "
                        "dates of a real patient (deidentified_confirmed=true).")
LIVER_REQUIRED = "Confirm that the image shows the liver (liver_confirmed=true): no model here checks the organ."


@router.post("/validate", responses={413: {"description": "File too large"}})
def validate(user: UserDep, settings: SettingsDep,
             image: Annotated[UploadFile, File(description="The image to check (JPG or PNG)")]) -> dict:
    """Check an image before analysis: file, size, Doppler/CEUS colour (refused), and heuristic
    checks for blur, exposure and an ultrasound-like frame (warnings). Nothing is stored. The
    ``liver`` check is ``manual``: no model here checks which organ is shown."""
    return validate_image(read_upload(image, settings.max_upload_mb))


def case_out(row: Case) -> dict:
    return {"id": row.id, "created_at": row.created_at, **row.content, "liver_confirmed": row.liver_confirmed,
            "visibility_state": row.visibility_state, "case_type": row.case_type, "review_state": row.review_state,
            "data_attestation": row.data_attestation, "expires_at": row.expires_at, "inferences": row.inferences}


def validation_record(checks: dict, liver_confirmed: bool) -> dict:
    """What the image checks found, kept with the image inference (the input's validation result)."""
    return {"checks_version": IMAGE_CHECKS_VERSION, "ok": checks["ok"], "format": checks["format"],
            "width": checks["width"], "height": checks["height"], "liver_confirmed": liver_confirmed,
            "checks": [{k: c[k] for k in ("id", "status", "heuristic", "value")} for c in checks["checks"]]}


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED,
             responses={413: {"description": "File too large"}, 415: {"description": "Not a JPG or PNG image"},
                        503: {"description": "The image model is missing on the server"}})
def create_case(user: UserDep, db: DbDep, models: ModelsDep, settings: SettingsDep, correlation_id: CorrelationDep,
                image: Annotated[UploadFile, File(description="One B-mode liver ultrasound image (JPG or PNG)")],
                report_text: Annotated[str | None, Form(description="The radiology report text, if any")] = None,
                same_exam: Annotated[bool, Form(description="The user confirmed the image and report are from "
                                                           "the same examination")] = False,
                liver_confirmed: Annotated[bool, Form(description="The user confirmed the image shows the liver. "
                                                                 "Required: no model checks the organ")] = False,
                deidentified_confirmed: Annotated[bool, Form(description="The user confirmed the image and report "
                                                                        "are synthetic or de-identified. Required "
                                                                        "(MVP-1: no identifiable patient data)")
                                                  ] = False,
                ) -> dict:
    """Analyse a case and save it. The image must pass the checks of ``/validate`` (422 otherwise),
    and ``liver_confirmed`` must be true (422 otherwise). The report is optional; without ``same_exam``
    the image and report results are not compared. If only the report reader is missing, the case is
    still analysed and its report part says so (status ``unavailable``). Each model run is stored as
    an immutable inference record with its provenance (``inferences``)."""
    data = read_upload(image, settings.max_upload_mb)
    picture = read_image(data, set(CASE_FORMATS), WRONG_FILE)
    # The same checks as /validate: an image they refuse never reaches the model.
    checks = validate_image(data)
    failed = [c for c in checks["checks"] if c["status"] == "fail"]
    if failed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, failed[0]["message"])
    if not liver_confirmed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, LIVER_REQUIRED)
    if not deidentified_confirmed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, ATTESTATION_REQUIRED)
    report_text = report_text if report_text and report_text.strip() else None
    if report_text is not None and len(report_text) > settings.max_report_chars:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"The report is longer than {settings.max_report_chars} characters")
    try:
        image_result = models.predict_image(picture)
    except ModelUnavailable:
        # The reason (file paths, hashes) is in the server log, not in the answer (audit F-18).
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, IMAGE_UNAVAILABLE)
    report_result = None
    report_error = None
    report_error_kind = None
    if report_text is not None:
        try:
            report_result = models.analyze_report(report_text)
        except ModelUnavailable:
            report_error_kind = "unavailable"  # the case's report part says it was not analysed
        except Exception as exc:
            # A failure while reading this report (for example, the ClinicalBERT base checkpoint could
            # not be downloaded) must not lose the image result: the case is saved without the report.
            # Only the exception type is logged: its message or traceback could quote the report.
            log.error("the report reader failed on a report (%s)", type(exc).__name__)
            report_error = REPORT_FAILED
            report_error_kind = "failed"
    name = (image.filename or "image")[:255]
    content = build_case(image_result, name, report_text, report_result, same_exam, report_error)
    image_sha = hashlib.sha256(data).hexdigest()
    now = datetime.now(timezone.utc)
    row = Case(
        user_id=user.id, image_name=name, image_type=CASE_FORMATS[picture.format],
        image_sha256=image_sha, image_data=None, report_text=report_text,
        same_exam=same_exam, image_label=content["image"]["label"], image_status=content["image"]["status"],
        report_status=content["report"]["status"] if content["report"] else None,
        flag_count=len(content["flags"]), flag_fields=sorted({f["field_name"] for f in content["flags"]}),
        content=content, liver_confirmed=True, data_attestation=ATTESTATION, created_at=now,
        expires_at=expiry_for(now, settings.demo_retention_days),
    )
    # The stored copy has no metadata (EXIF, text chunks); the model read the upload itself (F-04).
    stored, width, height = strip_metadata(picture)
    get_storage().save(row, stored, CASE_FORMATS[picture.format], image_sha, user.id, True, width, height)
    db.add(row)
    add_inference(db, row, cv_record(models, image_result, image_sha, validation_record(checks, True)), correlation_id)
    if report_text is not None:
        report_sha = hashlib.sha256(report_text.encode("utf-8")).hexdigest()
        add_inference(db, row, nlp_record(models, report_result, report_sha, report_error_kind), correlation_id)
    db.commit()
    db.refresh(row)
    return case_out(row)


@router.get("", response_model=CasePage)
def list_cases(user: UserDep, db: DbDep,
               flagged: Annotated[bool | None, Query(description="Only cases with (true) or without (false) "
                                                                 "review flags")] = None,
               q: Annotated[str | None, Query(max_length=120, description="Search the image file name")] = None,
               limit: Annotated[int, Query(ge=1, le=100)] = 20,
               offset: Annotated[int, Query(ge=0)] = 0) -> CasePage:
    """The signed-in user's cases, newest first."""
    where = [Case.user_id == user.id]
    if flagged is not None:
        where.append(Case.flag_count > 0 if flagged else Case.flag_count == 0)
    if q:
        where.append(Case.image_name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(Case).where(*where))
    rows = db.scalars(select(Case).where(*where)
                      .order_by(Case.created_at.desc(), Case.id.desc()).limit(limit).offset(offset)).all()
    return CasePage(items=rows, total=total, limit=limit, offset=offset)


def _own(db, user, case_id: int) -> Case:
    row = db.get(Case, case_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")
    return row


@router.get("/{case_id}", response_model=CaseOut)
def get_case(case_id: int, user: UserDep, db: DbDep) -> dict:
    return case_out(_own(db, user, case_id))


@router.get("/{case_id}/inferences", response_model=list[InferenceOut])
def get_case_inferences(case_id: int, user: UserDep, db: DbDep) -> list:
    """The case's immutable AI inference records, with their full provenance."""
    return _own(db, user, case_id).inferences


@router.get("/{case_id}/image", response_class=Response,
            responses={200: {"content": {"image/png": {}, "image/jpeg": {}}}})
def get_case_image(case_id: int, user: UserDep, db: DbDep) -> Response:
    """The case's ultrasound image: the stored copy, without metadata (cases saved before Slice 2: as uploaded)."""
    image = get_storage().load(_own(db, user, case_id))
    if image is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Image not found")
    return Response(image.data, media_type=image.media_type, headers={"Cache-Control": "private, no-store"})


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case_id: int, user: UserDep, db: DbDep) -> Response:
    """Delete the case with its image and report."""
    db.delete(_own(db, user, case_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
