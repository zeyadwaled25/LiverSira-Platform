"""Deny-by-default permission functions (audit Slice 3, baseline §3.3, R-SEC-01).

Every route resolves an ``Actor`` from the database (never from token claims alone) and asks a
policy function before it reads or writes. Policies are pure: they take the actor and the record and
return True only for what is explicitly allowed; anything else is False.

When the actor may not even know a record exists, the route answers a non-disclosing 404
(``not_found``); when the record is the actor's own but the action is not allowed, 403 (``forbidden``).
"""

from dataclasses import dataclass, field

from fastapi import HTTPException, status

DOCTOR, COORDINATOR, PATIENT, SYSTEM_ADMIN = "DOCTOR", "COORDINATOR", "PATIENT", "SYSTEM_ADMIN"
ROLES = (DOCTOR, COORDINATOR, PATIENT, SYSTEM_ADMIN)
# Roles anyone may sign up for. SYSTEM_ADMIN is provisioned out of band; COORDINATOR waits for D-06;
# PATIENT accounts come only from a doctor's invitation (Slice 5, D-04).
SELF_REGISTRABLE = (DOCTOR,)

ACTIVE, SUSPENDED, DISABLED = "ACTIVE", "SUSPENDED", "DISABLED"
ACCOUNT_STATUSES = (ACTIVE, SUSPENDED, DISABLED)

# Doctor verification (Slice 4).
NOT_SUBMITTED, PENDING, APPROVED, REJECTED, REVOKED = "NOT_SUBMITTED", "PENDING", "APPROVED", "REJECTED", "REVOKED"
VERIFICATION_STATUSES = (NOT_SUBMITTED, PENDING, APPROVED, REJECTED, REVOKED)


@dataclass(frozen=True)
class Actor:
    user_id: int
    role: str
    status: str
    verification: str = NOT_SUBMITTED
    flags: frozenset[str] = field(default_factory=frozenset)

    @property
    def active(self) -> bool:
        return self.status == ACTIVE and self.role in ROLES

    def is_(self, role: str) -> bool:
        return self.active and self.role == role

    @property
    def verified_doctor(self) -> bool:
        return self.is_(DOCTOR) and self.verification == APPROVED


def not_found(what: str = "Not found") -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, what)


def forbidden(message: str = "You are not allowed to do this") -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, message)


def require(allowed: bool, error: HTTPException) -> None:
    if not allowed:
        raise error
