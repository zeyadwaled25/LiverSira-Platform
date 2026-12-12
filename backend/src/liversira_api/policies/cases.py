"""Who may do what with a case.

Today every case is a doctor's PRIVATE research case (baseline D-05): only its owner, an active
DOCTOR, sees or deletes it. A SYSTEM_ADMIN sees audit metadata only, never case content. A verified
doctor's patient-associated cases (Slice 6) also need an active CareLink with consent.

A patient's history follows the patient: every verified doctor the patient has linked to, with
consent, may READ all of the patient's cases, whoever filed them (decision of 2026-12-12, consent
v2). Reviewing, deciding, writing the patient report and deleting stay with the filing doctor.
"""

from liversira_api.policies import DOCTOR, Actor

PRIVATE = "PRIVATE"


def can_create_research_case(actor: Actor) -> bool:
    return actor.is_(DOCTOR)


def can_list_own_cases(actor: Actor) -> bool:
    return actor.is_(DOCTOR)


def can_read_case(actor: Actor, case, care_access: bool = False) -> bool:
    """``care_access``: the caller checked an active CareLink with consent for the case's patient."""
    if not actor.is_(DOCTOR) or case.user_id != actor.user_id:
        return False
    if getattr(case, "patient_id", None) is None:
        return True  # the doctor's own private research case
    return actor.verified_doctor and care_access


def can_view_case(actor: Actor, case, care_access: bool = False, shares_history: bool = False) -> bool:
    """Read only: the filing doctor, or another verified doctor with care access to the case's patient
    when the patient's consent covers their whole history (``shares_history``, consent v2)."""
    if can_read_case(actor, case, care_access):
        return True
    return (actor.is_(DOCTOR) and actor.verified_doctor and care_access and shares_history
            and getattr(case, "patient_id", None) is not None)


def can_delete_case(actor: Actor, case, care_access: bool = False) -> bool:
    # A patient-associated case is part of a clinical record: it follows the retention policy (D-08),
    # not a delete button.
    return can_read_case(actor, case, care_access) and getattr(case, "patient_id", None) is None


def can_review_case(actor: Actor, case, care_access: bool = False) -> bool:
    return can_read_case(actor, case, care_access)
