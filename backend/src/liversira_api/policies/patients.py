"""Who may see a patient (audit Slice 5, baseline §4.2, R-SEC-02).

A doctor reaches a patient only through an ACTIVE CareLink of their own, while the patient's
newest ``care_link_access`` consent is GRANTED, and only while the doctor's verification is
APPROVED. Anything else (an invitation, a declined, cancelled, expired, ended or revoked link, a
withdrawn consent, a suspended or unverified doctor) denies at once, as a non-disclosing 404.
A patient sees only their own profile, links and consents. A SYSTEM_ADMIN sees none of it.
"""

from liversira_api.policies import PATIENT, Actor

# Consent (baseline §4.7). The wording of the consent text is PENDING_APPROVAL (decision D-04/N-05):
# the version is recorded with every row so a new text means a new version, never an edit.
CARE_LINK_ACCESS = "care_link_access"
CONSENT_PURPOSES = (CARE_LINK_ACCESS,)
CONSENT_VERSION = "v1-draft"
GRANTED, WITHDRAWN = "GRANTED", "WITHDRAWN"

INVITED, LINK_ACTIVE, DECLINED, CANCELLED, EXPIRED, ENDED, LINK_REVOKED = (
    "INVITED", "ACTIVE", "DECLINED", "CANCELLED", "EXPIRED", "ENDED", "REVOKED")
LINK_STATUSES = (INVITED, LINK_ACTIVE, DECLINED, CANCELLED, EXPIRED, ENDED, LINK_REVOKED)


def current_consent(patient, purpose: str = CARE_LINK_ACCESS) -> str | None:
    """The newest consent row for ``purpose`` decides (rows are append-only)."""
    rows = [c for c in patient.consents if c.purpose == purpose]
    return max(rows, key=lambda c: c.id).status if rows else None


def can_invite_patient(actor: Actor) -> bool:
    return actor.verified_doctor


def has_care_access(actor: Actor, patient, link) -> bool:
    """``link``: the doctor's CareLink to ``patient`` (or None)."""
    return (actor.verified_doctor and link is not None and link.doctor_user_id == actor.user_id
            and link.patient_id == patient.id and link.status == LINK_ACTIVE
            and current_consent(patient) == GRANTED)


def is_own_patient_record(actor: Actor, patient) -> bool:
    return actor.is_(PATIENT) and patient is not None and patient.user_id == actor.user_id
