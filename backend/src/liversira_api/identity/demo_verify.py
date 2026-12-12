"""Demo only: mark named doctor accounts as verified at start-up (Space variable
``LIVERSIRA_DEMO_VERIFIED_DOCTORS``, comma-separated e-mails). Off unless set.

Doctor verification stays synthetic in this project (decision D-02 is open), and a tester often has
no licence to type in. The account's empty licence fields are filled with values that say "demo",
the request goes PENDING -> APPROVED through the normal state machine, and each change is in the
audit trail as ``doctor.verification.demo``. Nothing else changes: an approved doctor is left as is,
and the same rules apply afterwards (a credential change sends them back to review).
"""

from sqlalchemy import func, select

from liversira_api import audit
from liversira_api.db import Database
from liversira_api.identity.doctor import transition
from liversira_api.models import DoctorProfile, User
from liversira_api.policies import APPROVED, DOCTOR, PENDING

REASON = "Demo verification from the Space setting LIVERSIRA_DEMO_VERIFIED_DOCTORS (no licence checked)"


def demo_verify(db, email: str) -> str:
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None or user.primary_role != DOCTOR:
        return f"{email}: no doctor account with this e-mail yet (sign up as a doctor, then restart)"
    profile = db.scalar(select(DoctorProfile).where(DoctorProfile.user_id == user.id))
    if profile is None:
        profile = DoctorProfile(user_id=user.id, license_number="", license_authority="", specialty="",
                                verification_status="NOT_SUBMITTED")
        db.add(profile)
    if profile.verification_status == APPROVED:
        return f"{email}: already verified"
    profile.license_number = profile.license_number or f"DEMO-{user.id}"
    profile.license_authority = profile.license_authority or "Demo only: no licence checked"
    profile.specialty = profile.specialty or "Demo"
    if profile.verification_status != PENDING:
        transition(profile, "submit", None, REASON)
    transition(profile, "approve", None, REASON)
    db.flush()
    audit.record(db, "doctor.verification.demo", actor=None, target_type="user", target_id=user.id,
                 details={"via": "LIVERSIRA_DEMO_VERIFIED_DOCTORS"})
    db.commit()
    return f"{email}: verified (demo)"


def demo_verify_all(database_url: str, emails: str) -> list[str]:
    database = Database(database_url)
    with database.sessions() as db:
        return [demo_verify(db, email.strip()) for email in emails.split(",") if email.strip()]
