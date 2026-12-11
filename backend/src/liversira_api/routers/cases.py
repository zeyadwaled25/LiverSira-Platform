"""Cases: one ultrasound image plus, optionally, the report from the same examination.

This is what the web app's New case and Case review screens use. Each case is saved to the
signed-in user's history with its image, so it can be reviewed again; deleting it deletes both.
"""

import hashlib
import logging
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select

from liversira_api.cases import build_case
from liversira_api.deps import DbDep, ModelsDep, SettingsDep, UserDep
from liversira_api.models import Case
from liversira_api.routers.predictions import read_image, read_upload
from liversira_api.schemas import CaseOut, CasePage
from liversira_api.services import ModelUnavailable
from liversira_api.validation import validate_image

router = APIRouter(prefix="/api/cases", tags=["cases"])
log = logging.getLogger(__name__)

CASE_FORMATS = {"PNG": "image/png", "JPEG": "image/jpeg"}
WRONG_FILE = "This file could not be used. Upload a JPG or PNG image."
REPORT_FAILED = "The report reader failed on this report, so it was not analysed. Try again in a minute."


@router.post("/validate", responses={413: {"description": "File too large"}})
def validate(user: UserDep, settings: SettingsDep,
             image: Annotated[UploadFile, File(description="The image to check (JPG or PNG)")]) -> dict:
    """Check an image before analysis: file, size, Doppler/CEUS colour (refused), and heuristic
    checks for blur, exposure and an ultrasound-like frame (warnings). Nothing is stored. The
    ``liver`` check is ``manual``: no model here checks which organ is shown."""
    return validate_image(read_upload(image, settings.max_upload_mb))


def case_out(row: Case) -> dict:
    return {"id": row.id, "created_at": row.created_at, **row.content}


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED,
             responses={413: {"description": "File too large"}, 415: {"description": "Not a JPG or PNG image"},
                        503: {"description": "The image model is missing on the server"}})
def create_case(user: UserDep, db: DbDep, models: ModelsDep, settings: SettingsDep,
                image: Annotated[UploadFile, File(description="One B-mode liver ultrasound image (JPG or PNG)")],
                report_text: Annotated[str | None, Form(description="The radiology report text, if any")] = None,
                same_exam: Annotated[bool, Form(description="The user confirmed the image and report are from "
                                                           "the same examination")] = False) -> dict:
    """Analyse a case and save it. The image must pass the checks of ``/validate`` (422 otherwise).
    The report is optional; without ``same_exam`` the image and report
    results are not compared. If only the report reader is missing, the case is still analysed and
    its report part says so (status ``unavailable``)."""
    data = read_upload(image, settings.max_upload_mb)
    picture = read_image(data, set(CASE_FORMATS), WRONG_FILE)
    # The same checks as /validate: an image they refuse never reaches the model.
    failed = [c for c in validate_image(data)["checks"] if c["status"] == "fail"]
    if failed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, failed[0]["message"])
    report_text = report_text if report_text and report_text.strip() else None
    if report_text is not None and len(report_text) > settings.max_report_chars:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"The report is longer than {settings.max_report_chars} characters")
    try:
        image_result = models.predict_image(picture)
    except ModelUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"The image model is not available on this server: "
                                                                 f"{exc}")
    report_result = None
    report_error = None
    if report_text is not None:
        try:
            report_result = models.analyze_report(report_text)
        except ModelUnavailable:
            pass  # the case's report part says it was not analysed; the reason is in GET /api/models
        except Exception:
            # A failure while reading this report (for example, the ClinicalBERT base checkpoint could
            # not be downloaded) must not lose the image result: the case is saved without the report.
            log.exception("the report reader failed on this report")
            report_error = REPORT_FAILED
    name = (image.filename or "image")[:255]
    content = build_case(image_result, name, report_text, report_result, same_exam, report_error)
    row = Case(
        user_id=user.id, image_name=name, image_type=CASE_FORMATS[picture.format],
        image_sha256=hashlib.sha256(data).hexdigest(), image_data=data, report_text=report_text,
        same_exam=same_exam, image_label=content["image"]["label"], image_status=content["image"]["status"],
        report_status=content["report"]["status"] if content["report"] else None,
        flag_count=len(content["flags"]), flag_fields=sorted({f["field_name"] for f in content["flags"]}),
        content=content,
    )
    db.add(row)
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


@router.get("/{case_id}/image", response_class=Response,
            responses={200: {"content": {"image/png": {}, "image/jpeg": {}}}})
def get_case_image(case_id: int, user: UserDep, db: DbDep) -> Response:
    """The case's ultrasound image, as uploaded."""
    row = _own(db, user, case_id)
    return Response(row.image_data, media_type=row.image_type, headers={"Cache-Control": "private, no-store"})


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case_id: int, user: UserDep, db: DbDep) -> Response:
    """Delete the case with its image and report."""
    db.delete(_own(db, user, case_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
