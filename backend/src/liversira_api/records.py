"""The patient's whole record for the doctor: lab tests, comparisons and the status summary.

Pure functions over rows already loaded and already allowed (``routers.records`` checks access).
Nothing here diagnoses, scores or predicts: the lab comparison says whether each value is inside the
usual adult range and whether it moved towards it or away from it; the imaging comparison restates
what the image model, the report reader and the doctor's review recorded for each examination.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

# Typical adult reference ranges. A lab's own range on its printed report wins: the screens say so.
# ``better``: which direction is good when a value is outside its range ("range": either side is
# abnormal and closer to the range is better).


@dataclass(frozen=True)
class LabTest:
    code: str
    name: str
    unit: str
    low: float | None
    high: float | None
    max_value: float  # anything above is refused as a typing error
    group: Literal["liver", "blood", "kidney", "tumour"]


LAB_TESTS: tuple[LabTest, ...] = (
    LabTest("alt", "ALT", "U/L", 7, 56, 20000, "liver"),
    LabTest("ast", "AST", "U/L", 10, 40, 20000, "liver"),
    LabTest("alp", "ALP", "U/L", 44, 147, 5000, "liver"),
    LabTest("ggt", "GGT", "U/L", 9, 48, 5000, "liver"),
    LabTest("bilirubin_total", "Total bilirubin", "mg/dL", 0.1, 1.2, 60, "liver"),
    LabTest("bilirubin_direct", "Direct bilirubin", "mg/dL", 0.0, 0.3, 40, "liver"),
    LabTest("albumin", "Albumin", "g/dL", 3.5, 5.0, 10, "liver"),
    LabTest("inr", "INR", "", 0.8, 1.2, 20, "liver"),
    LabTest("platelets", "Platelets", "×10³/µL", 150, 450, 3000, "blood"),
    LabTest("hemoglobin", "Haemoglobin", "g/dL", 12.0, 17.5, 30, "blood"),
    LabTest("wbc", "White cells (WBC)", "×10³/µL", 4.0, 11.0, 500, "blood"),
    LabTest("creatinine", "Creatinine", "mg/dL", 0.6, 1.3, 30, "kidney"),
    LabTest("sodium", "Sodium", "mmol/L", 135, 145, 200, "kidney"),
    LabTest("afp", "AFP", "ng/mL", 0, 10, 1_000_000, "tumour"),
)
LAB_BY_CODE = {t.code: t for t in LAB_TESTS}

# A change smaller than this (relative) is "stable".
STABLE_FRACTION = 0.05
# Labs older than this are flagged as out of date in the summary.
LABS_OUTDATED_DAYS = 90

HISTORY_KINDS = ("procedure", "medication", "condition", "allergy")


def lab_catalog() -> list[dict[str, Any]]:
    return [{"code": t.code, "name": t.name, "unit": t.unit, "low": t.low, "high": t.high, "group": t.group}
            for t in LAB_TESTS]


def lab_status(code: str, value: float | None) -> Literal["low", "normal", "high"] | None:
    test = LAB_BY_CODE.get(code)
    if test is None or value is None:
        return None
    if test.low is not None and value < test.low:
        return "low"
    if test.high is not None and value > test.high:
        return "high"
    return "normal"


def _distance(code: str, value: float) -> float:
    """How far outside the usual range ``value`` is (0 inside), relative to the range's edge."""
    test = LAB_BY_CODE[code]
    if test.low is not None and value < test.low:
        return (test.low - value) / (test.low or 1)
    if test.high is not None and value > test.high:
        return (value - test.high) / (test.high or 1)
    return 0.0


def compare_value(code: str, previous: float | None, current: float | None) -> dict[str, Any]:
    """One row of the lab comparison. ``trend``: improved (closer to the range, or back in it),
    worsened (further from it, or out of it), stable (under 5% change) or changed (moved within the
    range); ``new`` / ``missing`` when only one side has the test."""
    test = LAB_BY_CODE[code]
    row: dict[str, Any] = {"code": code, "name": test.name, "unit": test.unit, "low": test.low, "high": test.high,
                           "previous": previous, "current": current,
                           "previous_status": lab_status(code, previous), "current_status": lab_status(code, current),
                           "delta": None, "delta_percent": None, "trend": None}
    if previous is None and current is None:
        return row
    if previous is None:
        row["trend"] = "new"
        return row
    if current is None:
        row["trend"] = "missing"
        return row
    delta = current - previous
    row["delta"] = round(delta, 4)
    row["delta_percent"] = round(delta / previous * 100, 1) if previous else None
    before, after = _distance(code, previous), _distance(code, current)
    small = abs(delta) <= STABLE_FRACTION * max(abs(previous), 1e-9)
    if small:
        row["trend"] = "stable"
    elif after < before:
        row["trend"] = "improved"
    elif after > before:
        row["trend"] = "worsened"
    else:
        row["trend"] = "changed"
    return row


def compare_labs(previous, current) -> list[dict[str, Any]]:
    """Every test in either result, in catalogue order. ``previous``/``current``: LabResult rows or None."""
    a = previous.results if previous is not None else {}
    b = current.results if current is not None else {}
    return [compare_value(t.code, a.get(t.code), b.get(t.code)) for t in LAB_TESTS if t.code in a or t.code in b]


def abnormal_values(result) -> list[dict[str, Any]]:
    out = []
    for test in LAB_TESTS:
        value = result.results.get(test.code)
        status = lab_status(test.code, value)
        if status in ("low", "high"):
            out.append({"code": test.code, "name": test.name, "unit": test.unit, "value": value, "status": status,
                        "low": test.low, "high": test.high})
    return out


# ---- imaging -----------------------------------------------------------------------------------------

def _mention(field: dict[str, Any]) -> str | None:
    """yes / no (read by the presence model), or stated_absent, unclear, not_mentioned."""
    state = field.get("state")
    if state == "inferred":
        return "yes" if field.get("value") == "Yes" else "no"
    return state


def case_brief(case, review=None, viewer_id: int | None = None) -> dict[str, Any]:
    """What the comparison and the summary show of one examination. ``review``: its newest
    ClinicalReview, if any (the doctor's interpretation and next action)."""
    report = (case.content or {}).get("report") or {}
    mentioned = report.get("lesion_mentioned") or {}
    count = report.get("lesion_count") or {}
    return {
        "id": case.id, "created_at": case.created_at, "image_name": case.image_name,
        "image_status": case.image_status, "image_label": case.image_label,
        "report_status": case.report_status,
        "lesion_mentioned": _mention(mentioned) if report.get("fields_shown") else None,
        "lesion_count": count.get("value") if report.get("fields_shown") else None,
        "flag_count": case.flag_count, "flag_fields": list(case.flag_fields or []),
        "review_state": case.review_state,
        "interpretation": review.interpretation if review is not None else None,
        "next_action": review.next_action if review is not None else None,
        "reviewed_at": review.created_at if review is not None else None,
        "doctor_name": case.doctor_name, "filed_by_me": viewer_id is not None and case.user_id == viewer_id,
    }


IMAGING_FIELDS = ("image_status", "image_label", "report_status", "lesion_mentioned", "lesion_count", "flag_count",
                  "next_action")


def compare_imaging(previous: dict[str, Any], current: dict[str, Any]) -> list[dict[str, Any]]:
    """Field by field, what changed between two examinations (``case_brief`` of each)."""
    rows = []
    for field in IMAGING_FIELDS:
        a, b = previous.get(field), current.get(field)
        rows.append({"field": field, "previous": a, "current": b, "changed": a != b})
    return rows


# ---- the summary -------------------------------------------------------------------------------------

def age_from(birth_year: int | None, today: date) -> int | None:
    return today.year - birth_year if birth_year else None


def attention_points(briefs: list[dict[str, Any]], labs: list, lab_rows: list[dict[str, Any]],
                     today: date) -> list[dict[str, Any]]:
    """Things for the doctor to look at, as codes with values (the apps word them in each language).
    ``briefs``: examinations newest first; ``labs``: lab results newest first; ``lab_rows``: the
    comparison of the two newest lab results."""
    points: list[dict[str, Any]] = []
    if not briefs:
        points.append({"code": "no_imaging"})
    else:
        latest = briefs[0]
        if latest["flag_count"]:
            points.append({"code": "latest_flags", "n": latest["flag_count"], "case_id": latest["id"]})
        waiting = [b for b in briefs if b["review_state"] == "NOT_STARTED" and b["image_status"] == "ok"]
        if waiting:
            points.append({"code": "unreviewed", "n": len(waiting)})
        if len(briefs) > 1:
            previous = briefs[1]
            if (latest["image_label"] and previous["image_label"]
                    and latest["image_label"] != previous["image_label"]):
                points.append({"code": "image_label_changed", "previous": previous["image_label"],
                               "current": latest["image_label"]})
            if (latest["lesion_count"] is not None and previous["lesion_count"] is not None
                    and str(latest["lesion_count"]) != str(previous["lesion_count"])):
                points.append({"code": "lesion_count_changed", "previous": previous["lesion_count"],
                               "current": latest["lesion_count"]})
    if not labs:
        points.append({"code": "no_labs"})
    else:
        days = (today - labs[0].taken_on).days
        if days > LABS_OUTDATED_DAYS:
            points.append({"code": "labs_outdated", "days": days})
        worse = [row for row in lab_rows if row["trend"] == "worsened"]
        if len(worse) == 1:
            row = worse[0]
            points.append({"code": "lab_worsened", "test": row["name"], "test_code": row["code"],
                           "previous": row["previous"], "current": row["current"]})
        elif worse:
            points.append({"code": "labs_worsened", "n": len(worse), "tests": ", ".join(r["name"] for r in worse),
                           "test_codes": [r["code"] for r in worse]})
        afp = labs[0].results.get("afp")
        if afp is not None and lab_status("afp", afp) == "high":
            points.append({"code": "afp_high", "value": afp})
    return points
