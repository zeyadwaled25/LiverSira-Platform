"""The two models behind the API, loaded on first use from the LiverSira-AI checkout (``ml/``).

``ModelService`` is the only place the API touches torch and the model files, so the
tests swap it for a fake one (``app.dependency_overrides``). If a model's files are
missing (Git LFS not pulled, NLP files not copied), its endpoint answers 503 with the
reason, and the rest of the API keeps working.
"""

import logging
import threading
from pathlib import Path
from typing import Any, Protocol

from PIL import Image

from liversira_api.explain import IMAGE_CAVEATS, REPORT_CAVEATS, explain_image, explain_report

log = logging.getLogger(__name__)

IMAGE_MODEL = {
    "name": "CV C2 (square_layer4_rrc): 3 x ResNet-18, calibrated",
    "task": "HCC vs Hemangioma from one liver ultrasound B-mode image",
    "input": "PNG, JPEG or BMP image",
}
REPORT_MODEL = {
    "name": "NLP pipeline 1.2 (P1 presence + hybrid H count)",
    "task": "Liver lesion presence and count from radiology report text",
    "input": "Plain report text; the liver sentences are kept first",
}


class ModelUnavailable(RuntimeError):
    """A model could not be loaded; the message says why."""


class Models(Protocol):
    def predict_image(self, image: Image.Image) -> dict[str, Any]: ...
    def analyze_report(self, text: str) -> dict[str, Any]: ...
    def info(self) -> list[dict[str, Any]]: ...


class _Lazy:
    """Load once, on first use, from any thread; remember the error if loading fails."""

    def __init__(self, loader):
        self._loader = loader
        self._lock = threading.Lock()
        self.value = None
        self.error: str | None = None

    def get(self):
        if self.value is None:
            with self._lock:
                if self.value is None:
                    try:
                        self.value = self._loader()
                        self.error = None
                    except Exception as exc:  # missing files, hash mismatch, missing torch...
                        log.exception("model failed to load")
                        self.error = f"{type(exc).__name__}: {exc}"
                        raise ModelUnavailable(self.error) from exc
        return self.value


def _check_root(ml_root: Path) -> None:
    if not (ml_root / "src" / "liversira_ai").is_dir():
        raise FileNotFoundError(f"no LiverSira-AI checkout at {ml_root} (run `git submodule update --init`, "
                                "or set LIVERSIRA_ML_ROOT)")


def _load_cv(ml_root: Path, device: str | None = None):
    _check_root(ml_root)
    import torch
    from liversira_ai.cv.inference import Predictor

    return Predictor.load(ml_root / "models" / "cv" / "square_layer4_rrc",
                          device=torch.device(device) if device else None)


def _load_nlp(ml_root: Path, device: str | None):
    _check_root(ml_root)
    from liversira_ai.nlp.pipeline import Pipeline

    return Pipeline.load(root=ml_root, device=device)


def image_response(raw: dict[str, Any]) -> dict[str, Any]:
    keep = ("status", "decision", "p_hcc", "threshold", "colored_fraction", "warning", "note")
    result = {k: raw.get(k) for k in keep}
    result.update(explanation=explain_image(result), caveats=IMAGE_CAVEATS, model=IMAGE_MODEL["name"])
    return result


def lesion_statement(original: str, liver) -> dict[str, Any]:
    """What the report itself says about a liver lesion, read by the frozen rule-based parser v1.2.

    The pipeline's presence field comes from P1, a model that reads the whole report and cannot tell
    "the report says there is no lesion" from "the report does not mention a lesion". Parser v1.2 is
    the same parser the pipeline routes the count through; here its presence decision and the
    sentences it used are exposed so the web app can show which of the two it is.
    ``stated``: True (a lesion is described), False (the report says there is none) or None, with
    ``reason`` "not_mentioned", "ambiguous" or "conflicting_terms".
    """
    from liversira_ai.nlp.baseline import extract_liver_lesion_features_v1_2
    from liversira_ai.nlp.pipeline import map_span

    parsed = extract_liver_lesion_features_v1_2(liver.text)
    reasons = [m["reason"] for m in parsed["missing_or_unclear"] if m["field"] == "liver_lesions.has_lesion"]
    evidence = []
    for ev in parsed["evidence"]:
        if ev["target_field"] != "liver_lesions.has_lesion":
            continue
        mapped = map_span(liver, original, ev["start"], ev["end"])
        evidence.append({"text": ev["text"], "original_start": mapped[0] if mapped else None,
                         "original_end": mapped[1] if mapped else None})
    return {"stated": parsed["has_lesion"], "reason": reasons[0] if reasons else None, "evidence": evidence}


def report_response(original: str, liver, record: dict[str, Any]) -> dict[str, Any]:
    """Pipeline record (offsets into the liver text) plus the same evidence mapped onto the original report."""
    from liversira_ai.nlp.pipeline import map_span

    evidence = []
    for span in record["evidence_spans"]:
        mapped = map_span(liver, original, span["start"], span["end"])
        evidence.append({**span, "original_start": mapped[0] if mapped else None,
                         "original_end": mapped[1] if mapped else None})
    fields = {f["field"]: f for f in record["fields"]}
    return {
        "status": "ok",
        "liver_text": liver.text,
        "liver_described": record.get("liver_described"),
        "has_lesion": record["liver_lesions"]["has_lesion"],
        "presence_score": fields["presence"].get("score"),
        "lesion_count": fields["count"].get("value"),
        "count_reason": fields["count"].get("reason"),
        "count_source": fields["count"].get("source"),
        "fields": record["fields"],
        "evidence_spans": evidence,
        "review_flags": record["review_flags"],
        "needs_review": record["needs_review"],
        "lesion_statement": lesion_statement(original, liver),
        "explanation": explain_report(record, liver.text),
        "caveats": REPORT_CAVEATS,
        "model": REPORT_MODEL["name"],
        "versions": record["versions"],
    }


class ModelService:
    def __init__(self, ml_root: Path, nlp_device: str | None = None, image_device: str | None = None):
        self._cv = _Lazy(lambda: _load_cv(ml_root, image_device))
        self._nlp = _Lazy(lambda: _load_nlp(ml_root, nlp_device))

    def predict_image(self, image: Image.Image) -> dict[str, Any]:
        return image_response(self._cv.get().predict(image))

    def analyze_report(self, text: str) -> dict[str, Any]:
        from liversira_ai.nlp.liver_text import extract_liver_text

        liver = extract_liver_text(text)
        record = self._nlp.get().run_one(liver.text).model_dump(mode="json")
        return report_response(text, liver, record)

    def info(self) -> list[dict[str, Any]]:
        out = []
        for meta, lazy in ((IMAGE_MODEL, self._cv), (REPORT_MODEL, self._nlp)):
            out.append({**meta, "loaded": lazy.value is not None, "available": lazy.error is None,
                        "detail": lazy.error})
        return out
