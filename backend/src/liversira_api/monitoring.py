"""Model monitoring for the administrator: what the models gave on this Platform, beside the AI's own
Validation baseline. Aggregates only: no report text, no image, no case or patient id leaves here.

The report pipeline's measures are the ones LiverSira-AI's monitoring script computes
(``scripts/nlp/monitor.py``, ``summarize``), with the same names, so each sits beside its rate in
``results/nlp/phase10/monitor_validation.json``. They are read from the stored inference records
(``ai_inferences.output``: the pipeline's own record, verbatim). The liver-text filter's measures come
from the counts the Platform stores with each record (``ai.adapter.liver_filter_stats``).
"""

from collections import Counter
from statistics import median
from typing import Any, Iterable

# The measures the NLP model card says to watch first. A change here from the baseline is the signal.
WATCH = ("flag presence_count_conflict", "count_from_c3_above_0", "empty_input", "not_ready_field_with_value")
# Must stay 0 (a field the pipeline marks not ready never has a value).
MUST_BE_ZERO = ("not_ready_field_with_value",)


def _count_field(output: dict[str, Any]) -> dict[str, Any]:
    return next((f for f in output.get("fields") or [] if f.get("field") == "count"), {})


def version_line(versions: dict[str, Any] | None) -> str:
    """The versions line of ``monitor.summarize``: pipeline, schema, P1 and C3."""
    v = versions or {}
    return (f"pipeline {v.get('pipeline', '?')}, schema {v.get('record_schema', '?')}, "
            f"P1 {(v.get('presence_model_sha256') or '?')[:12]}, {v.get('count_fallback_model', '?')}")


def nlp_summary(outputs: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """``scripts/nlp/monitor.py``'s ``summarize``, on the stored outputs of the report pipeline."""
    outputs = list(outputs)
    counts = [_count_field(o) for o in outputs]
    flags = Counter(f.get("code") for o in outputs for f in o.get("review_flags") or [])
    return {
        "reports": len(outputs),
        "rates": {
            "needs_review": sum(bool(o.get("needs_review")) for o in outputs),
            "empty_input": sum(o.get("liver_described") is False for o in outputs),
            "p1_lesion": sum(bool(o.get("has_lesion")) for o in outputs),
            "count_empty": sum(c.get("value") is None for c in counts),
            "count_from_c3_above_0": sum(c.get("source") == "C3" and c.get("value") not in (None, "0")
                                         for c in counts),
            "not_ready_field_with_value": sum(f.get("status") == "not_ready" and f.get("value") is not None
                                              for o in outputs for f in o.get("fields") or []),
            **{f"flag {k}": v for k, v in sorted(flags.items())},
            **{f"count reason {k}": v for k, v in sorted(Counter(str(c.get("reason")) for c in counts).items())},
            **{f"count source {k}": v for k, v in sorted(Counter(str(c.get("source")) for c in counts).items())},
            **{f"count value {k}": v for k, v in sorted(Counter(str(c.get("value")) for c in counts).items())},
        },
        "versions": dict(Counter(version_line(o.get("versions")) for o in outputs)),
    }


def measures(summary: dict[str, Any], baseline: dict[str, Any] | None) -> list[dict[str, Any]]:
    """One row per measure: the Platform's count and rate beside the baseline's (as ``monitor.render``)."""
    n = summary["reports"]
    base_rates = (baseline or {}).get("rates", {})
    base_n = (baseline or {}).get("reports") or 0
    keys = list(summary["rates"]) + [k for k in base_rates if k not in summary["rates"]]
    rows = []
    for key in keys:
        value = summary["rates"].get(key, 0)
        base = base_rates.get(key, 0) if baseline else None
        rows.append({"measure": key, "count": value, "rate": value / n if n else None,
                     "baseline_count": base, "baseline_rate": (base / base_n) if base is not None and base_n else None,
                     "watch": key in WATCH, "must_be_zero": key in MUST_BE_ZERO})
    return rows


def liver_filter_summary(runs: Iterable[dict[str, Any] | None]) -> dict[str, Any]:
    """How often the liver-text filter, which the Platform runs before the pipeline, dropped content."""
    runs = list(runs)
    measured = [r for r in runs if r]
    shares = [r["kept_share"] for r in measured if r.get("kept_share") is not None]
    return {
        "reports": len(runs),
        "measured": len(measured),
        "not_measured": len(runs) - len(measured),  # saved before the Platform stored these counts
        "empty_output": sum(bool(r.get("empty_output")) for r in measured),
        "dropped_any": sum((r.get("dropped_sentences") or 0) > 0 for r in measured),
        "dropped_lesion_sentence": sum((r.get("dropped_lesion_sentences") or 0) > 0 for r in measured),
        "kept_share_median": median(shares) if shares else None,
        "kept_share_under_half": sum(s < 0.5 for s in shares),
    }


def cv_summary(rows: Iterable[tuple[str, dict[str, Any] | None, str | None]]) -> dict[str, Any]:
    """The image model: runs by status, decisions, and versions. ``rows``: (status, output, model_version)."""
    rows = list(rows)
    return {
        "images": len(rows),
        "statuses": dict(Counter(status for status, _, _ in rows)),
        "decisions": dict(Counter((output or {}).get("decision") for status, output, _ in rows
                                  if status == "succeeded")),
        "versions": dict(Counter(version or "unknown" for _, _, version in rows)),
    }


# ── the optional cache (cache.py): the monitoring aggregates change when cases or model runs do ──

NAMESPACE = "monitoring"
WRITES = ("Case", "AIInference")  # added, changed or deleted
DELETES = ("User",)  # a deleted account takes its cases with it


def invalidate_on_writes(sessions, cache) -> None:
    """After a commit that added, changed or deleted a case or a model run (or deleted an account), the
    cached monitoring aggregates are not read again. Writes outside the ORM would be missed: none exist,
    and the time to live bounds it anyway."""
    from sqlalchemy import event

    def changed(session) -> bool:
        written = {type(o).__name__ for o in (*session.new, *session.dirty, *session.deleted)}
        deleted = {type(o).__name__ for o in session.deleted}
        return bool(written & set(WRITES) or deleted & set(DELETES))

    @event.listens_for(sessions, "after_flush")
    def remember(session, flush_context):
        if changed(session):
            session.info["monitoring_changed"] = True

    @event.listens_for(sessions, "after_commit")
    def forget(session):
        if session.info.pop("monitoring_changed", False):
            cache.bump(NAMESPACE)

    @event.listens_for(sessions, "after_rollback")
    def drop(session):
        session.info.pop("monitoring_changed", None)
