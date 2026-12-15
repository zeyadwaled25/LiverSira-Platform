"""The permission matrix (baseline §3.2), table-driven: every role and status against every action."""

from types import SimpleNamespace

import pytest

from liversira_api.policies import (
    ACTIVE,
    APPROVED,
    COORDINATOR,
    DOCTOR,
    NOT_SUBMITTED,
    PATIENT,
    SUSPENDED,
    SYSTEM_ADMIN,
    Actor,
)
from liversira_api.policies.admin import (can_decide_verification, can_manage_accounts, can_view_audit,
                                          can_view_monitoring)
from liversira_api.policies.cases import can_create_research_case, can_delete_case, can_read_case

OWNER = 1
own_case = SimpleNamespace(user_id=OWNER, patient_id=None)
others_case = SimpleNamespace(user_id=2, patient_id=None)
patient_case = SimpleNamespace(user_id=OWNER, patient_id=10)


def actor(role, status=ACTIVE, verification=NOT_SUBMITTED, user_id=OWNER):
    return Actor(user_id=user_id, role=role, status=status, verification=verification)


MATRIX = [
    # (actor, action, expected)
    (actor(DOCTOR), lambda a: can_create_research_case(a), True),
    (actor(DOCTOR), lambda a: can_read_case(a, own_case), True),
    (actor(DOCTOR), lambda a: can_delete_case(a, own_case), True),
    (actor(DOCTOR), lambda a: can_read_case(a, others_case), False),
    (actor(DOCTOR), lambda a: can_delete_case(a, others_case), False),
    (actor(DOCTOR), lambda a: can_read_case(a, patient_case, care_access=True), False),  # not verified
    (actor(DOCTOR, verification=APPROVED), lambda a: can_read_case(a, patient_case, care_access=True), True),
    (actor(DOCTOR, verification=APPROVED), lambda a: can_read_case(a, patient_case, care_access=False), False),
    (actor(DOCTOR, verification=APPROVED), lambda a: can_delete_case(a, patient_case), False),
    (actor(DOCTOR, status=SUSPENDED), lambda a: can_create_research_case(a), False),
    (actor(DOCTOR, status=SUSPENDED), lambda a: can_read_case(a, own_case), False),
    (actor(DOCTOR), lambda a: can_view_audit(a), False),
    (actor(DOCTOR, verification=APPROVED), lambda a: can_view_monitoring(a), False),
    (actor(PATIENT), lambda a: can_view_monitoring(a), False),
    (actor(DOCTOR), lambda a: can_manage_accounts(a, 9), False),
    (actor(COORDINATOR), lambda a: can_create_research_case(a), False),
    (actor(COORDINATOR), lambda a: can_read_case(a, own_case), False),
    (actor(PATIENT), lambda a: can_create_research_case(a), False),
    (actor(PATIENT), lambda a: can_read_case(a, own_case), False),
    (actor(SYSTEM_ADMIN), lambda a: can_create_research_case(a), False),
    (actor(SYSTEM_ADMIN), lambda a: can_read_case(a, own_case), False),
    (actor(SYSTEM_ADMIN), lambda a: can_view_audit(a), True),
    (actor(SYSTEM_ADMIN), lambda a: can_view_monitoring(a), True),
    (actor(SYSTEM_ADMIN), lambda a: can_manage_accounts(a, 9), True),
    (actor(SYSTEM_ADMIN), lambda a: can_manage_accounts(a, OWNER), False),  # not themselves
    (actor(SYSTEM_ADMIN), lambda a: can_decide_verification(a, 9), True),
    (actor(SYSTEM_ADMIN), lambda a: can_decide_verification(a, OWNER), False),
    (actor(SYSTEM_ADMIN, status=SUSPENDED), lambda a: can_view_audit(a), False),
    (actor("ROOT"), lambda a: can_view_audit(a), False),  # unknown roles get nothing
]


@pytest.mark.parametrize("who,action,expected", MATRIX)
def test_policy(who, action, expected):
    assert action(who) is expected


# ---- Slice 5: patient access ------------------------------------------------------------------

def _patient(consents=("GRANTED",), user_id=50):
    from types import SimpleNamespace as NS
    return NS(id=7, user_id=user_id, consents=[NS(id=i, purpose="care_link_access", status=s)
                                               for i, s in enumerate(consents)])


def _link(status="ACTIVE", doctor=1, patient_id=7):
    from types import SimpleNamespace as NS
    return NS(doctor_user_id=doctor, patient_id=patient_id, status=status)


@pytest.mark.parametrize("verification,status,consents,doctor,expected", [
    ("APPROVED", "ACTIVE", ("GRANTED",), 1, True),
    ("PENDING", "ACTIVE", ("GRANTED",), 1, False),
    ("REVOKED", "ACTIVE", ("GRANTED",), 1, False),
    ("APPROVED", "INVITED", ("GRANTED",), 1, False),
    ("APPROVED", "ENDED", ("GRANTED",), 1, False),
    ("APPROVED", "REVOKED", ("GRANTED",), 1, False),
    ("APPROVED", "EXPIRED", ("GRANTED",), 1, False),
    ("APPROVED", "ACTIVE", ("GRANTED", "WITHDRAWN"), 1, False),
    ("APPROVED", "ACTIVE", ("GRANTED", "WITHDRAWN", "GRANTED"), 1, True),
    ("APPROVED", "ACTIVE", (), 1, False),
    ("APPROVED", "ACTIVE", ("GRANTED",), 2, False),  # someone else's link
])
def test_care_access(verification, status, consents, doctor, expected):
    from liversira_api.policies import Actor
    from liversira_api.policies.patients import has_care_access

    actor = Actor(user_id=1, role="DOCTOR", status="ACTIVE", verification=verification)
    assert has_care_access(actor, _patient(consents), _link(status, doctor)) is expected


def test_care_access_needs_an_active_doctor_account_and_a_link():
    from liversira_api.policies import Actor
    from liversira_api.policies.patients import has_care_access, is_own_patient_record

    suspended = Actor(user_id=1, role="DOCTOR", status="SUSPENDED", verification="APPROVED")
    assert has_care_access(suspended, _patient(), _link()) is False
    assert has_care_access(Actor(user_id=1, role="DOCTOR", status="ACTIVE", verification="APPROVED"),
                           _patient(), None) is False
    for role in ("PATIENT", "SYSTEM_ADMIN", "COORDINATOR"):
        assert has_care_access(Actor(user_id=1, role=role, status="ACTIVE"), _patient(), _link()) is False
    assert is_own_patient_record(Actor(user_id=50, role="PATIENT", status="ACTIVE"), _patient()) is True
    assert is_own_patient_record(Actor(user_id=51, role="PATIENT", status="ACTIVE"), _patient()) is False
    assert is_own_patient_record(Actor(user_id=50, role="DOCTOR", status="ACTIVE"), _patient()) is False
