"""Review, decisions and patient reports (audit Slice 6, baseline §4.5–4.6).

A doctor reviews their own cases (private research cases too: that is the MVP's review). A patient
report exists only for a patient-associated case and is published only by its verified doctor with
care access, after a review that acknowledged every review flag, and, when the image model gave no
usable result, only after a recorded MANUAL_REVIEW decision. Nothing about the AI reaches a patient.
"""

from liversira_api.policies import Actor
from liversira_api.policies.cases import can_review_case

NEXT_ACTIONS = ("none", "follow_up", "further_imaging", "refer", "discuss")
DECISION_KINDS = ("MANUAL_REVIEW", "NO_FURTHER_ACTION", "FOLLOW_UP", "REFER")
MANUAL_REVIEW = "MANUAL_REVIEW"
NOT_STARTED, REVIEWED, RELEASED = "NOT_STARTED", "REVIEWED", "RELEASED"
DRAFT, PUBLISHED = "DRAFT", "PUBLISHED"


def flag_codes(case) -> set[str]:
    return {f["code"] for f in (case.content or {}).get("flags", [])}


def can_write_patient_report(actor: Actor, case, care_access: bool) -> bool:
    return case.patient_id is not None and actor.verified_doctor and can_review_case(actor, case, care_access)


def publish_blockers(case, reviews, decisions) -> list[str]:
    """Why a patient report cannot be published yet (empty: it can)."""
    blockers = []
    latest = max(reviews, key=lambda r: r.id) if reviews else None
    if latest is None:
        blockers.append("review_missing")
    elif not flag_codes(case) <= set(latest.acknowledged_flags or []):
        blockers.append("flags_not_acknowledged")
    cv = [i for i in case.inferences if i.kind == "cv"]
    cv_ok = bool(cv) and max(cv, key=lambda i: i.created_at).status == "succeeded"
    if not cv_ok and not any(d.kind == MANUAL_REVIEW for d in decisions):
        blockers.append("ai_result_unusable_without_manual_review")
    return blockers
