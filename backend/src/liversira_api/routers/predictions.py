"""The legacy single-model API (``/api/predictions``), frozen by the audit plan (F-03, decision N-01).

The web app uses ``/api/cases``. These write endpoints skip the image checks, accept BMP and a
free-text patient label, so they are off unless ``LIVERSIRA_LEGACY_PREDICTIONS_ENABLED`` is set
(410 otherwise). Owners can still list, read and delete what they saved before.
"""

import hashlib
import io
import logging
import warnings
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, Response, UploadFile, status
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select

from liversira_api.explain import percent
from liversira_api.deps import DbDep, ModelsDep, SettingsDep, UserDep
from liversira_api.models import Prediction
from liversira_api.schemas import ModelInfo, PredictionOut, PredictionPage, ReportRequest
from liversira_api.ai.adapter import ModelUnavailable

router = APIRouter(prefix="/api", tags=["predictions"])

IMAGE_FORMATS = {"PNG", "JPEG", "BMP"}
MAX_PIXELS = 40_000_000
log = logging.getLogger(__name__)


LEGACY_OFF = ("This endpoint is retired: use POST /api/cases, which checks the image first. "
              "Existing predictions can still be listed, read and deleted.")


def _unavailable(exc: ModelUnavailable) -> HTTPException:
    # The reason is in the server log (audit F-18).
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The model is not available on this server.")


def _legacy_writes(settings) -> None:
    if not settings.legacy_predictions_enabled:
        raise HTTPException(status.HTTP_410_GONE, LEGACY_OFF)


def escape_like(text: str) -> str:
    """``%`` and ``_`` in a search are plain characters, not wildcards (audit F-20)."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _clean_label(label: str | None) -> str | None:
    label = (label or "").strip()
    if len(label) > 120:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "patient_label is longer than 120 characters")
    return label or None


def read_image(data: bytes, formats: set[str] = IMAGE_FORMATS,
               message: str = "The file is not a readable PNG, JPEG or BMP image") -> Image.Image:
    """Open an upload as an image; 415 for anything not in ``formats`` or unreadable, 413 for huge images."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
            if image.format not in formats:
                raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, message)
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The image has too many pixels")
            image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, message)
    return image


def read_upload(file: UploadFile, max_mb: float) -> bytes:
    """The uploaded bytes; 413 above ``max_mb``, 422 when empty."""
    limit = int(max_mb * 1024 * 1024)
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, f"The file is larger than {max_mb:g} MB")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The file is empty")
    return data


@router.get("/models", response_model=list[ModelInfo], tags=["models"])
def list_models(models: ModelsDep) -> list[dict]:
    """The two models, whether each has loaded (they load on first use), and their versions, read from
    the AI package's frozen files. The reason a model is unavailable is in the server log only."""
    return models.info()


@router.post("/predictions/image", response_model=PredictionOut, status_code=status.HTTP_201_CREATED,
             deprecated=True, responses={410: {"description": "Retired (LIVERSIRA_LEGACY_PREDICTIONS_ENABLED is off)"},
                                         413: {"description": "File too large"}, 415: {"description": "Not an image"},
                        503: {"description": "Model files missing on the server"}})
def predict_image(user: UserDep, db: DbDep, models: ModelsDep, settings: SettingsDep,
                  file: Annotated[UploadFile, File(description="Liver ultrasound B-mode image")],
                  patient_label: Annotated[str | None, Form(max_length=120)] = None) -> Prediction:
    """Retired: use ``POST /api/cases``. Classify one image without the image checks and save the result."""
    _legacy_writes(settings)
    data = read_upload(file, settings.max_upload_mb)
    image = read_image(data)
    try:
        result = models.predict_image(image)
    except ModelUnavailable as exc:
        raise _unavailable(exc)
    ok = result["status"] == "ok"
    row = Prediction(
        user_id=user.id, kind="image", patient_label=_clean_label(patient_label), status=result["status"],
        summary=(f"{result['decision']}, P(HCC) {percent(result['p_hcc'])}" if ok else "Not classified: colored frame"),
        score=result.get("p_hcc"), needs_review=not ok, input_name=(file.filename or "image")[:255],
        input_sha256=hashlib.sha256(data).hexdigest(), result=result,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.post("/predictions/report", response_model=PredictionOut, status_code=status.HTTP_201_CREATED,
             deprecated=True, responses={410: {"description": "Retired"},
                                         503: {"description": "Model files missing on the server"}})
def analyze_report(body: ReportRequest, user: UserDep, db: DbDep, models: ModelsDep,
                   settings: SettingsDep) -> Prediction:
    """Retired: use ``POST /api/cases``. Read lesion presence and count from report text and save it."""
    _legacy_writes(settings)
    if len(body.text) > settings.max_report_chars:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            f"The report is longer than {settings.max_report_chars} characters")
    try:
        result = models.analyze_report(body.text)
    except ModelUnavailable as exc:
        raise _unavailable(exc)
    except Exception as exc:
        # For example the ClinicalBERT base checkpoint could not be downloaded: say so, not "500".
        log.error("the report reader failed on a report (%s)", type(exc).__name__)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "The report reader failed on this report. Try again in a minute.")
    if result["has_lesion"]:
        count = result["lesion_count"]
        summary = f"Lesion present, count {count}" if count is not None else "Lesion present, count unknown"
    else:
        summary = "No liver lesion"
    row = Prediction(
        user_id=user.id, kind="report", patient_label=_clean_label(body.patient_label), status=result["status"],
        summary=summary, score=result.get("presence_score"), needs_review=bool(result["needs_review"]),
        input_text=body.text, result=result,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/predictions", response_model=PredictionPage)
def list_predictions(user: UserDep, db: DbDep,
                     kind: Literal["image", "report"] | None = None,
                     q: Annotated[str | None, Query(max_length=120, description="Search the patient label")] = None,
                     limit: Annotated[int, Query(ge=1, le=100)] = 20,
                     offset: Annotated[int, Query(ge=0)] = 0) -> PredictionPage:
    """The signed-in user's predictions, newest first."""
    where = [Prediction.user_id == user.id]
    if kind:
        where.append(Prediction.kind == kind)
    if q:
        where.append(Prediction.patient_label.ilike(f"%{escape_like(q)}%", escape="\\"))
    total = db.scalar(select(func.count()).select_from(Prediction).where(*where))
    rows = db.scalars(select(Prediction).where(*where)
                      .order_by(Prediction.created_at.desc(), Prediction.id.desc()).limit(limit).offset(offset)).all()
    return PredictionPage(items=rows, total=total, limit=limit, offset=offset)


def _own(db, user, prediction_id: int) -> Prediction:
    row = db.get(Prediction, prediction_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prediction not found")
    return row


@router.get("/predictions/{prediction_id}", response_model=PredictionOut)
def get_prediction(prediction_id: int, user: UserDep, db: DbDep) -> Prediction:
    return _own(db, user, prediction_id)


@router.delete("/predictions/{prediction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_prediction(prediction_id: int, user: UserDep, db: DbDep) -> Response:
    db.delete(_own(db, user, prediction_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
