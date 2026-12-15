"""System administration: account status, doctor verification, the audit trail (metadata only) and model
monitoring (aggregates only)."""

from liversira_api.policies import SYSTEM_ADMIN, Actor


def can_view_audit(actor: Actor) -> bool:
    return actor.is_(SYSTEM_ADMIN)


def can_manage_accounts(actor: Actor, target_user_id: int | None = None) -> bool:
    # An admin cannot suspend or demote themselves (no lock-out by accident).
    return actor.is_(SYSTEM_ADMIN) and target_user_id != actor.user_id


def can_decide_verification(actor: Actor, doctor_user_id: int | None = None) -> bool:
    return actor.is_(SYSTEM_ADMIN) and doctor_user_id != actor.user_id


def can_view_monitoring(actor: Actor) -> bool:
    return actor.is_(SYSTEM_ADMIN)
