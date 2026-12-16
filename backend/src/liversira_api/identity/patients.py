"""Patients, invitations, care links and consent rows (audit Slice 5). Synthetic data only.

An invitation is a random token shown once to the inviting doctor; only its SHA-256 is stored.
Lifecycle (baseline §4.2): INVITED -> ACTIVE | DECLINED | CANCELLED | EXPIRED, ACTIVE -> ENDED | REVOKED.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from liversira_api.models import CareLink, ConsentRecord, PatientProfile
from liversira_api.policies.patients import (
    CANCELLED, CONSENT_VERSION, DECLINED, ENDED, EXPIRED, INVITED, LINK_ACTIVE, LINK_REVOKED)

INVITE_TTL = timedelta(days=7)
TRANSITIONS = {
    "accept": ({INVITED}, LINK_ACTIVE),
    "decline": ({INVITED}, DECLINED),
    "cancel": ({INVITED}, CANCELLED),
    "expire": ({INVITED}, EXPIRED),
    "end": ({LINK_ACTIVE}, ENDED),  # the doctor ends care
    "revoke": ({LINK_ACTIVE}, LINK_REVOKED),  # the patient withdraws the doctor's access
}


class LinkTransitionError(ValueError):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


def aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite drops the zone


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_public_ref(db: Session) -> str:
    while True:
        ref = "P-" + secrets.token_hex(4).upper()
        if db.scalar(select(PatientProfile.id).where(PatientProfile.public_ref == ref)) is None:
            return ref


def invite(db: Session, patient: PatientProfile, doctor_user_id: int) -> tuple[CareLink, str]:
    token = secrets.token_urlsafe(24)
    link = CareLink(patient=patient, doctor_user_id=doctor_user_id, status=INVITED,
                    invite_token_hash=hash_token(token), invite_expires_at=now() + INVITE_TTL)
    db.add(link)
    return link, token


def transition(link: CareLink, event: str, by_user_id: int | None, reason: str | None = None) -> str:
    allowed, target = TRANSITIONS[event]
    if link.status not in allowed:
        raise LinkTransitionError(f"Cannot {event} a care link that is {link.status}")
    link.status = target
    if event == "accept":
        link.accepted_at = now()
    else:
        link.ended_at, link.ended_by_user_id, link.end_reason = now(), by_user_id, reason
    link.invite_token_hash = None  # an invitation is used once, whatever happens to it
    return target


def expire_if_due(link: CareLink) -> bool:
    """Invitations expire lazily, when read: there is no scheduler to depend on."""
    if link.status == INVITED and link.invite_expires_at is not None and aware(link.invite_expires_at) <= now():
        transition(link, "expire", None, "invitation expired")
        return True
    return False


def find_invitation(db: Session, token: str) -> CareLink | None:
    """The INVITED link for ``token``, or None (unknown, used or expired: callers cannot tell which)."""
    link = db.scalar(select(CareLink).where(CareLink.invite_token_hash == hash_token(token)))
    if link is None or expire_if_due(link) or link.status != INVITED:
        return None
    return link


def doctor_link(db: Session, doctor_user_id: int, patient_id: int) -> CareLink | None:
    """The doctor's newest link to the patient (any status)."""
    return db.scalar(select(CareLink).where(CareLink.doctor_user_id == doctor_user_id,
                                            CareLink.patient_id == patient_id)
                     .order_by(CareLink.id.desc()).limit(1))


def record_consent(db: Session, patient: PatientProfile, purpose: str, status: str, method: str,
                   by_user_id: int | None) -> ConsentRecord:
    row = ConsentRecord(patient=patient, purpose=purpose, version=CONSENT_VERSION, status=status, method=method,
                        recorded_by_user_id=by_user_id)
    db.add(row)
    return row


def care_access_for(db: Session, actor, case) -> bool:
    """Whether ``actor`` has care access to ``case``'s patient now (False for research cases)."""
    from liversira_api.policies.patients import has_care_access

    if getattr(case, "patient_id", None) is None:
        return False
    patient = db.get(PatientProfile, case.patient_id)
    link = doctor_link(db, actor.user_id, case.patient_id)
    return patient is not None and has_care_access(actor, patient, link)


def view_access_for(db: Session, actor, case) -> tuple[bool, bool]:
    """(care access to the case's patient, the patient shares their whole history) for ``actor``."""
    from liversira_api.policies.patients import shares_history

    access = care_access_for(db, actor, case)
    return access, access and shares_history(db.get(PatientProfile, case.patient_id))


def history_patient_ids(db: Session, actor) -> list[int]:
    """The patients whose whole history ``actor`` may read: open now, and consent v2 or later."""
    from liversira_api.policies.patients import shares_history

    return [p.id for p in accessible_patients(db, actor) if shares_history(p)]


def with_patient_and_consents():
    """Load option: each link's patient and the patient's consent rows, in two queries for any number of
    links (the access check reads both; lazily that is two queries per link)."""
    return selectinload(CareLink.patient).selectinload(PatientProfile.consents)


def accessible_patient_ids(db: Session, actor) -> list[int]:
    """The patients ``actor`` (a doctor) may open now."""
    return [p.id for p in accessible_patients(db, actor)]


def accessible_patients(db: Session, actor) -> list[PatientProfile]:
    """The patients ``actor`` (a doctor) may open now, with their consent rows loaded (3 queries)."""
    from liversira_api.policies.patients import has_care_access

    if not actor.verified_doctor:
        return []
    links = db.scalars(select(CareLink).where(CareLink.doctor_user_id == actor.user_id,
                                              CareLink.status == LINK_ACTIVE)
                       .options(with_patient_and_consents())).all()
    return [link.patient for link in links if has_care_access(actor, link.patient, link)]
