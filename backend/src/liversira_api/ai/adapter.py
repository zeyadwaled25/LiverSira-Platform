"""The two models behind the API, loaded on first use from the LiverSira-AI checkout (``ml/``).

This is the only module of the API that imports ``liversira_ai`` (audit Slice 1, R-AI-01). It

- loads the models lazily and fails closed: a model whose files are missing or do not match their
  frozen hashes answers ``ModelUnavailable``, and nothing is made up in its place;
- turns the AI package's outputs into the API's response dicts without changing them;
- builds an ``InferenceRecord`` (``ai.contracts``) for each run with the provenance read from the
  AI package's own frozen files (``ai.registry``).

``ModelService`` is swapped for fake models in the tests (the ``Models`` protocol).
"""

import logging
import re
import threading
from pathlib import Path
from typing import Any, Protocol

from PIL import Image

from liversira_api.ai import registry
from liversira_api.ai.contracts import InferenceRecord, cv_status
from liversira_api.explain import IMAGE_CAVEATS, REPORT_CAVEATS, explain_image, explain_report

log = logging.getLogger(__name__)

IMAGE_MODEL = {
    "name": "CV C2 (square_layer4_rrc): 3 x ResNet-18, calibrated",
    "task": "HCC vs Hemangioma from one liver ultrasound B-mode image",
    "input": "PNG, JPEG or BMP image",
}
REPORT_MODEL = {
    "name": "NLP release 1.0.0: pipeline 1.2 (P1 presence + hybrid H count)",
    "task": "Liver lesion presence and count from radiology report text",
    "input": "Plain report text; the liver sentences are kept first",
}
UNAVAILABLE_DETAIL = "The model files are missing or do not match their frozen hashes on this server."

# The keys of the AI package's own outputs, stored verbatim in ``ai_inferences.output``. Everything
# else in a response (explanations, caveats, the lesion statement) is the Platform's presentation.
CV_OUTPUT_KEYS = ("status", "decision", "p_hcc", "threshold", "colored_fraction", "warning", "note")
NLP_PRESENTATION_KEYS = ("lesion_statement", "explanation", "caveats", "model", "liver_filter")
LESION_STATEMENT_SOURCE = ("parser_v1_2 presence decision, shown by the Platform; RESEARCH_ONLY, not part of "
                           "the Phase 9 routing (audit F-05, decision N-02)")


class ModelUnavailable(RuntimeError):
    """A model could not be loaded; the message says why (for the logs, not for users)."""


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

    return Predictor.load(ml_root / registry.CV_MODEL_DIR, device=torch.device(device) if device else None)


class ReleaseMismatch(RuntimeError):
    """A file of the NLP release differs from the release manifest (``liversira_ai.nlp.release``)."""


def _load_nlp(ml_root: Path, device: str | None):
    _check_root(ml_root)
    from liversira_ai.nlp.pipeline import Pipeline
    from liversira_ai.nlp.release import RELEASE, check_release

    pipeline = Pipeline.load(root=ml_root, device=device)  # refuses files that differ from the Phase 8 freeze
    # The release freeze check: the pipeline code, the record schema and the routing files must be the
    # ones release 1.0.0 froze. Fail closed, like the Phase 8 check.
    problems = check_release(ml_root)
    if problems:
        raise ReleaseMismatch(f"not NLP release {RELEASE} as frozen: " + "; ".join(problems))
    return pipeline


def image_response(raw: dict[str, Any]) -> dict[str, Any]:
    result = {k: raw.get(k) for k in CV_OUTPUT_KEYS}
    result.update(explanation=explain_image(result), caveats=IMAGE_CAVEATS, model=IMAGE_MODEL["name"])
    return result


def map_span(liver, original: str, start: int, end: int):
    """Map a span of the liver-only text back onto the original report (the AI package's own function)."""
    from liversira_ai.nlp.pipeline import map_span as ai_map_span

    return ai_map_span(liver, original, start, end)


def extract_liver_text(text: str):
    """The frozen liver-text filter of the AI package (the Platform runs it before pipeline 1.2)."""
    from liversira_ai.nlp.liver_text import extract_liver_text as ai_extract

    return ai_extract(text)


LIVER_FILTER_STATS_VERSION = "1"
_SENTENCE_BREAK = re.compile(r"(?<=[.;!?])\s+|\n+")


def liver_filter_stats(original: str, liver) -> dict[str, Any]:
    """What the frozen liver-text filter kept of one report, as numbers only: no text leaves here.

    The filter has known losses (LiverSira-AI Amendment 10, section 4.1): it can drop a liver lesion
    sentence that names no organ (after a lymph-node sentence) or a liver whose name an OCR copy
    damaged. ``dropped_lesion_sentences`` counts the dropped sentences that name a lesion (parser
    v1.2's own lesion words) and no organ other than the liver (the filter's own ``organs_in``): a
    sentence about the kidney or the spleen is meant to go, one like these may be a loss. It is a
    signal for the monitoring page, not a verdict on the report.
    """
    from liversira_ai.nlp.liver_text import organs_in
    from liversira_ai.nlp.parser_v1_2 import _LESION_RE

    text = original or ""
    pieces, cursor = [], 0
    for start, end in sorted(liver.spans):
        pieces.append(text[cursor:start])
        cursor = max(cursor, end)
    pieces.append(text[cursor:])
    dropped = [s for s in _SENTENCE_BREAK.split("\n".join(pieces)) if any(ch.isalnum() for ch in s)]
    lesion = [s for s in dropped if _LESION_RE.search(s) and not (organs_in(s) - {"liver"})]

    def chars(value: str) -> int:
        return sum(not ch.isspace() for ch in value)

    total, kept = chars(text), chars(liver.text)
    return {"version": LIVER_FILTER_STATS_VERSION, "input_chars": total, "kept_chars": kept,
            "kept_share": round(kept / total, 4) if total else None,
            "empty_output": bool(total) and not kept, "dropped_sentences": len(dropped),
            "dropped_lesion_sentences": len(lesion)}


def colour_rule():
    """The image model's colour check: (``colored_fraction`` function, ``MAX_COLORED_FRACTION``)."""
    from liversira_ai.cv.calipers import MAX_COLORED_FRACTION, colored_fraction

    return colored_fraction, MAX_COLORED_FRACTION


def lesion_statement(original: str, liver) -> dict[str, Any]:
    """What the report itself says about a liver lesion, read by the frozen rule-based parser v1.2.

    The pipeline's presence field comes from P1, a model that reads the whole report and cannot tell
    "the report says there is no lesion" from "the report does not mention a lesion". Parser v1.2 is
    the same parser the pipeline routes the count through; here its presence decision and the
    sentences it used are exposed so the web app can show which of the two it is.
    ``stated``: True (a lesion is described), False (the report says there is none) or None, with
    ``reason`` "not_mentioned", "ambiguous" or "conflicting_terms". ``source`` says that this is a
    Platform display of a research-only reading, not a routed pipeline output (audit F-05).
    """
    from liversira_ai.nlp.baseline import extract_liver_lesion_features_v1_2

    parsed = extract_liver_lesion_features_v1_2(liver.text)
    reasons = [m["reason"] for m in parsed["missing_or_unclear"] if m["field"] == "liver_lesions.has_lesion"]
    evidence = []
    for ev in parsed["evidence"]:
        if ev["target_field"] != "liver_lesions.has_lesion":
            continue
        mapped = map_span(liver, original, ev["start"], ev["end"])
        evidence.append({"text": ev["text"], "original_start": mapped[0] if mapped else None,
                         "original_end": mapped[1] if mapped else None})
    return {"stated": parsed["has_lesion"], "reason": reasons[0] if reasons else None, "evidence": evidence,
            "source": LESION_STATEMENT_SOURCE}


def report_response(original: str, liver, record: dict[str, Any]) -> dict[str, Any]:
    """Pipeline record (offsets into the liver text) plus the same evidence mapped onto the original report."""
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
        # Numbers only, for the monitoring page; kept with the inference record, not in its output.
        "liver_filter": liver_filter_stats(original, liver),
    }


class ModelService:
    def __init__(self, ml_root: Path, nlp_device: str | None = None, image_device: str | None = None):
        self.ml_root = Path(ml_root)
        self._cv = _Lazy(lambda: _load_cv(self.ml_root, image_device))
        self._nlp = _Lazy(lambda: _load_nlp(self.ml_root, nlp_device))

    def predict_image(self, image: Image.Image) -> dict[str, Any]:
        return image_response(self._cv.get().predict(image))

    def analyze_report(self, text: str) -> dict[str, Any]:
        liver = extract_liver_text(text)
        record = self._nlp.get().run_one(liver.text).model_dump(mode="json")
        return report_response(text, liver, record)

    def provenance(self, kind: str) -> dict[str, Any]:
        """Model metadata (``ai.registry``) and the runtime of the loaded model."""
        meta = dict(registry.safe_metadata(kind, self.ml_root))
        lazy = self._cv if kind == "cv" else self._nlp
        device = getattr(lazy.value, "device", None) if kind == "cv" else None
        meta["runtime"] = registry.runtime(device)
        return meta

    def warm(self) -> None:
        """Load both models now (``/readyz``). A model that cannot load is logged and stays unavailable;
        the next request or readiness check tries again."""
        for lazy in (self._cv, self._nlp):
            try:
                lazy.get()
            except ModelUnavailable:
                pass

    def info(self) -> list[dict[str, Any]]:
        out = []
        for kind, meta, lazy in (("cv", IMAGE_MODEL, self._cv), ("nlp", REPORT_MODEL, self._nlp)):
            # The reason a model is unavailable is logged; the public answer does not carry it (F-18).
            versions = registry.safe_metadata(kind, self.ml_root)
            out.append({**meta, "kind": kind, "loaded": lazy.value is not None, "available": lazy.error is None,
                        "detail": UNAVAILABLE_DETAIL if lazy.error else None,
                        "version": versions.get("model_version"), "version_label": versions.get("label"),
                        "release": versions.get("release"), "validation_status": registry.VALIDATION_STATUS})
        return out


# ── inference records ────────────────────────────────────────────────────────

def provenance_for(models: Models, kind: str) -> dict[str, Any]:
    """The models' provenance, or an empty dict for models that do not report one (test fakes)."""
    getter = getattr(models, "provenance", None)
    if getter is None:
        return {}
    try:
        return dict(getter(kind) or {})
    except Exception:
        log.warning("could not read the %s provenance", kind, exc_info=True)
        return {}


def cv_record(models: Models, result: dict[str, Any], input_sha256: str,
              validation: dict[str, Any] | None) -> InferenceRecord:
    output = {k: result.get(k) for k in CV_OUTPUT_KEYS}
    return InferenceRecord(kind="cv", status=cv_status(result.get("status")), output=output,
                           provenance=provenance_for(models, "cv"), input_sha256=input_sha256,
                           input_validation=validation)


def nlp_record(models: Models, result: dict[str, Any] | None, input_sha256: str,
               error: str | None = None) -> InferenceRecord:
    provenance = provenance_for(models, "nlp")
    if result is None:
        return InferenceRecord(kind="nlp", status="failed", output={"error": error or "unavailable"},
                               provenance=provenance, input_sha256=input_sha256)
    output = {k: v for k, v in result.items() if k not in NLP_PRESENTATION_KEYS}
    # The AI package's own versions block, untouched (it says the liver-text filter did not run in the
    # pipeline, which is true); the filter the Platform ran is in ``upstream_preprocessing``.
    provenance["pipeline_versions"] = result.get("versions")
    if result.get("liver_filter") is not None:
        # What the filter kept of this report (counts only), beside the filter's version. A new dict:
        # ``provenance`` is a shallow copy of the cached metadata.
        upstream = dict(provenance.get("upstream_preprocessing") or {})
        upstream["liver_text_filter"] = {**(upstream.get("liver_text_filter") or {}), "run": result["liver_filter"]}
        provenance["upstream_preprocessing"] = upstream
    if provenance.get("runtime") is not None and (result.get("versions") or {}).get("device"):
        provenance["runtime"] = {**provenance["runtime"], "device": result["versions"]["device"]}
    return InferenceRecord(kind="nlp", status="succeeded", output=output, provenance=provenance,
                           input_sha256=input_sha256)
