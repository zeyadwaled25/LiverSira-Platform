"""A case: one ultrasound image and, optionally, the report from the same examination.

Cases are saved to the user's history (``models.Case``); this module only builds their content.

``build_case`` turns the two model outputs into what the Case review screen shows (MVP-1 UI
design, phase 5): the image result as a class name without a score, the two report fields with
the sentence each came from, and the review flags. It only restates the models' outputs and the
pipeline's own review flags; the one thing it adds is the image-report cross-check, and only when
the user confirmed that both come from the same examination.

Wording rules from the design: no score is shown, flags always say what to check, and an info note
never asks the doctor to act.
"""

from typing import Any

IMAGE_MODEL_DETAILS = "CV C2 · ensemble of 3 seeds · v1 preprocessing"
REPORT_MODEL_DETAILS = "Report reader · NLP release 1.0.0 · pipeline 1.2 · parser v1.2"

IMAGE_LABELS = {"HCC": "HCC-like", "Hemangioma": "hemangioma-like"}
LESION_ASSUMED = "This model assumes a lesion is present. It does not detect lesions or confirm a normal liver."
REJECTED = "Not analysed: this looks like a CEUS or Doppler image. The model accepts B-mode images only."
REPORT_UNAVAILABLE = "The report reader is not available on this server, so the report was not analysed."

# Pipeline review flags (``liversira_ai.nlp.schemas.pipeline_schema``) in the words of the design.
PIPELINE_FLAGS = {
    "presence_count_conflict": ("lesion_mentioned", "The extracted fields do not agree with each other. "
                                                    "Read the report text."),
    "count_abstained": ("lesion_count", "The count could not be read from the report. Read the report text."),
    "unquantified_count_from_c3": ("lesion_count", "The report describes lesions without a number (for example "
                                                   "“multiple”). No count is shown — read the "
                                                   "report text."),
    "empty_liver_text": ("report", "The report has no liver findings to read. Report fields are not shown."),
    "truncated_input": ("report", "The report is longer than the model can read. Only the first part was used "
                                  "— read the full text."),
}
FIELD_NAMES = {"lesion_mentioned": "Lesion mentioned", "lesion_count": "Number of lesions", "report": "Report",
               "image": "Image"}
NO_LESION_MISMATCH = ("The report states there is no lesion, but the image was analysed as a lesion image. "
                      "Review both; neither source is preferred.")
NOT_MENTIONED_NOTE = "The image was analysed as a lesion image; the report does not mention a lesion."


def image_part(result: dict[str, Any], input_name: str | None) -> dict[str, Any]:
    ok = result["status"] == "ok"
    label = IMAGE_LABELS.get(result.get("decision")) if ok else None
    return {
        "status": result["status"],
        "label": label,
        "message": f"The research model classified this image as {label}." if ok else REJECTED,
        "note": LESION_ASSUMED if ok else None,
        "model_details": IMAGE_MODEL_DETAILS,
        "input_name": input_name,
        # The model's own output, for API users. The web app shows no score (see the model card).
        "result": result,
    }


def _quote(text: str, start: int | None, end: int | None, fallback: str) -> dict[str, Any]:
    if start is not None and end is not None:
        return {"text": text[start:end], "start": start, "end": end}
    return {"text": fallback, "start": None, "end": None}


def lesion_mentioned(result: dict[str, Any], text: str) -> dict[str, Any]:
    """The "Lesion mentioned" field. ``state``: stated_absent, unclear, not_mentioned or inferred."""
    statement = result.get("lesion_statement") or {"stated": None, "reason": None, "evidence": []}
    evidence = statement["evidence"]
    if statement["stated"] is False:
        first = evidence[0] if evidence else None
        quote = _quote(text, first and first["original_start"], first and first["original_end"],
                       first["text"] if first else "")
        return {"state": "stated_absent", "value": "The report states there is no lesion", "quote": quote,
                "source": "report"}
    if statement["stated"] is None and statement["reason"] in ("ambiguous", "conflicting_terms"):
        return {"state": "unclear", "value": "Unclear in the report", "quote": None, "source": "report",
                "detail": "The wording does not say clearly whether a lesion is present. Read the report text."}
    if statement["stated"] is None and not result["has_lesion"]:
        return {"state": "not_mentioned", "value": "Not mentioned in the report", "quote": None, "source": "report",
                "detail": "The report does not say whether a lesion is present. "
                          "This is not the same as “no lesion”."}
    return {"state": "inferred", "value": "Yes" if result["has_lesion"] else "No", "quote": None, "source": "P1",
            "detail": "Inferred from the whole report — read the report text"}


def lesion_count(result: dict[str, Any], text: str, codes: set[str]) -> dict[str, Any]:
    """The "Number of lesions" field. ``state``: value, estimated, not_stated or not_shown."""
    if "unquantified_count_from_c3" in codes:
        return {"state": "not_stated", "value": None, "quote": None, "label": "Not stated in the report"}
    if result["lesion_count"] is None:
        return {"state": "not_shown", "value": None, "quote": None, "label": "Not shown"}
    if result["count_source"] == "parser_v1_2":
        span = next((s for s in result["evidence_spans"] if s["original_start"] is not None), None)
        quote = _quote(text, span and span["original_start"], span and span["original_end"],
                       span["text"] if span else "")
        return {"state": "value", "value": result["lesion_count"], "quote": quote if quote["text"] else None,
                "label": result["lesion_count"]}
    return {"state": "estimated", "value": result["lesion_count"], "quote": None, "label": result["lesion_count"],
            "detail": "No sentence states the number; the report model estimated it. Read the report text."}


def report_part(result: dict[str, Any], text: str) -> dict[str, Any]:
    codes = {f["code"] for f in result["review_flags"] if f.get("severity", "review") != "info"}
    mention = lesion_mentioned(result, text)
    # The count is shown only when the report describes a lesion (or the presence model reads one):
    # "no lesion", "not mentioned" and "unclear" have no number to show.
    count = lesion_count(result, text, codes) if mention["state"] == "inferred" and (
        result["has_lesion"] or "presence_count_conflict" in codes) else None
    return {
        "status": "ok",
        "text": text,
        "fields_shown": "empty_liver_text" not in codes,
        "lesion_mentioned": mention,
        "lesion_count": count,
        "pipeline_flags": [f for f in result["review_flags"] if f["code"] in codes],
        "model_details": REPORT_MODEL_DETAILS,
        "result": result,
    }


# Review order (the AI's review queue, Amendment 10 section 6): critical flags first, then review flags,
# then a count above 0 that C3 gave with no flag at all. No flag brings that last kind to a doctor, and
# C3's count is a model's estimate, not a number the report states (``scripts/nlp/monitor.py --queue``).
CRITICAL, REVIEW, C3_COUNT = 1, 2, 3
REVIEW_PRIORITIES = {CRITICAL: "critical", REVIEW: "review", C3_COUNT: "c3_count"}


def review_priority(content: dict[str, Any]) -> int | None:
    """Where a case goes in the review order: ``CRITICAL``, ``REVIEW``, ``C3_COUNT``, or None (nothing to
    check first). The pipeline's own severities decide the first two; a Platform flag (the image-report
    cross-check) counts as a review flag."""
    report = content.get("report") or {}
    result = report.get("result") or {}
    severities = {f.get("severity", "review") for f in result.get("review_flags") or []} - {"info"}
    if "critical" in severities:
        return CRITICAL
    if severities or content.get("flags"):
        return REVIEW
    if result.get("count_source") == "C3" and result.get("lesion_count") not in (None, "0", 0):
        return C3_COUNT
    return None


def _flag(code: str, field: str, message: str, pipeline_code: str | None = None) -> dict[str, Any]:
    return {"code": code, "field": field, "field_name": FIELD_NAMES[field], "message": message,
            "pipeline_code": pipeline_code}


def build_case(image: dict[str, Any], input_name: str | None, report_text: str | None,
               report: dict[str, Any] | None, same_exam: bool, report_error: str | None = None) -> dict[str, Any]:
    """The Case review content. ``report`` is the report model's output, None when there is no report
    or (with ``report_error``) when the report model is not available."""
    image_out = image_part(image, input_name)
    report_out = None
    flags: list[dict[str, Any]] = []
    notes: dict[str, str] = {}
    if report_text is not None and report is None:
        report_out = {"status": "unavailable", "text": report_text, "detail": report_error or REPORT_UNAVAILABLE}
    elif report is not None:
        report_out = report_part(report, report_text or "")
        for f in report_out["pipeline_flags"]:
            field, message = PIPELINE_FLAGS.get(f["code"], ("report", f"Review flag from the report reader: "
                                                                      f"{f['detail']}"))
            flags.append(_flag(f["code"], field, message, f["code"]))
        if not report_out["fields_shown"]:
            report_out["lesion_mentioned"] = report_out["lesion_count"] = None

    # Cross-check only what the user confirmed is one examination, and only a classified image.
    compared = same_exam and image_out["status"] == "ok" and report_out is not None and report_out["status"] == "ok"
    if compared and report_out["lesion_mentioned"]:
        state = report_out["lesion_mentioned"]["state"]
        if state == "stated_absent":
            flags.insert(0, _flag("report_no_lesion_image_lesion", "lesion_mentioned", NO_LESION_MISMATCH))
        elif state == "not_mentioned":
            notes["lesion_mentioned"] = NOT_MENTIONED_NOTE

    return {
        "same_exam": same_exam,
        "compared": compared,
        "image": image_out,
        "report": report_out,
        "flags": flags,
        "notes": notes,
    }
