"""Identity: roles, account status and (Slice 4) doctor verification.

``actor_of`` turns a ``users`` row into the ``Actor`` the policies use. It is read from the database
on every request, so a suspension, a role change or a verification decision applies at once.
"""

from liversira_api.policies import NOT_SUBMITTED, Actor


def actor_of(user) -> Actor:
    profile = getattr(user, "doctor_profile", None)
    verification = getattr(profile, "verification_status", None) or NOT_SUBMITTED
    return Actor(user_id=user.id, role=user.primary_role, status=user.account_status, verification=verification)
