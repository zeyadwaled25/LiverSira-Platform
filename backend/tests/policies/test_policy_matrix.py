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
from liversira_api.policies.admin import can_decide_verification, can_manage_accounts, can_view_audit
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
    (actor(DOCTOR), lambda a: can_manage_accounts(a, 9), False),
    (actor(COORDINATOR), lambda a: can_create_research_case(a), False),
    (actor(COORDINATOR), lambda a: can_read_case(a, own_case), False),
    (actor(PATIENT), lambda a: can_create_research_case(a), False),
    (actor(PATIENT), lambda a: can_read_case(a, own_case), False),
    (actor(SYSTEM_ADMIN), lambda a: can_create_research_case(a), False),
    (actor(SYSTEM_ADMIN), lambda a: can_read_case(a, own_case), False),
    (actor(SYSTEM_ADMIN), lambda a: can_view_audit(a), True),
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
