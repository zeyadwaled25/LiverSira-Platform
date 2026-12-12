"""Doctor verification: the state machine (baseline §4.1, R-DV-01, Slice 4).

    NOT_SUBMITTED --submit--> PENDING --approve--> APPROVED --revoke--> REVOKED
                                 |                     |
                                 +--reject--> REJECTED  +--credential_change--> PENDING (D-07)
    REJECTED --submit--> PENDING          REVOKED --submit--> PENDING

Only a SYSTEM_ADMIN decides (approve, reject, revoke), never about their own account, always with a
reason. Every change is appended to ``doctor_verifications`` with a snapshot of the details it was
based on. Real verification of real doctors is PENDING_APPROVAL (decision D-02: who verifies).
"""

from datetime import datetime, timezone

from liversira_api.models import DoctorProfile, DoctorVerification
from liversira_api.policies import APPROVED, NOT_SUBMITTED, PENDING, REJECTED, REVOKED

TRANSITIONS = {
    "submit": ({NOT_SUBMITTED, REJECTED, REVOKED}, PENDING),
    "approve": ({PENDING}, APPROVED),
    "reject": ({PENDING}, REJECTED),
    "revoke": ({APPROVED}, REVOKED),
    "credential_change": ({APPROVED}, PENDING),
}
CREDENTIAL_FIELDS = ("license_number", "license_authority", "specialty")


class TransitionError(ValueError):
    """The change is not allowed from the profile's current status."""


def snapshot(profile: DoctorProfile) -> dict:
    return {k: getattr(profile, k) for k in ("license_number", "license_authority", "specialty", "institution",
                                             "country")}


def transition(profile: DoctorProfile, event: str, actor_user_id: int | None, reason: str | None = None) -> str:
    sources, target = TRANSITIONS[event]
    current = profile.verification_status
    if current not in sources:
        raise TransitionError(f"cannot {event.replace('_', ' ')} a profile that is {current}")
    now = datetime.now(timezone.utc)
    profile.verification_status = target
    if event == "submit" or event == "credential_change":
        profile.submitted_at = now
    if event in ("approve", "reject", "revoke"):
        profile.decided_at = now
    profile.history.append(DoctorVerification(from_status=current, to_status=target, event=event,
                                              actor_user_id=actor_user_id, reason=reason, snapshot=snapshot(profile)))
    return target


def update_details(profile: DoctorProfile, details: dict, actor_user_id: int, reverify: bool) -> bool:
    """Apply new details. Returns True when an approved doctor's credentials changed and, with
    ``reverify`` (D-07), the profile went back to PENDING."""
    changed = any(getattr(profile, k) != details.get(k, getattr(profile, k)) for k in CREDENTIAL_FIELDS)
    for key, value in details.items():
        setattr(profile, key, value)
    if changed and reverify and profile.verification_status == APPROVED:
        transition(profile, "credential_change", actor_user_id, "licence or specialty changed")
        return True
    return False
