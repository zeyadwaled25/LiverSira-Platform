"""What the signed-in actor may do, as a list the web app reads (``/api/auth/me``, ``/api/capabilities``).

The web app only uses it to show or hide screens; the server checks the policies on every request.
"""

from liversira_api.config import Settings
from liversira_api.policies import DOCTOR, PATIENT, SYSTEM_ADMIN, Actor


def capabilities(actor: Actor, settings: Settings) -> list[str]:
    caps: list[str] = []
    if not actor.active:
        return caps
    caps.append("account:manage_own")
    if actor.role == DOCTOR:
        caps += ["cases:create_research", "cases:read_own", "doctor:verification_apply"]
        if settings.phase2_registry and actor.verified_doctor:
            caps += ["patients:invite", "patients:read_linked", "cases:review", "reports:publish"]
    if actor.role == PATIENT and settings.phase2_registry:
        caps += ["patient:read_released_reports", "patient:manage_care_links", "patient:manage_consent"]
    if actor.role == SYSTEM_ADMIN:
        caps += ["admin:accounts", "admin:verifications", "admin:audit"]
    return caps


def feature_flags(settings: Settings) -> dict[str, bool]:
    """Gated capabilities of this server (all default to off). Phase 2 features are PENDING_APPROVAL."""
    return {
        "phase2_registry": settings.phase2_registry,
        "legacy_predictions": settings.legacy_predictions_enabled,
        "registration_open": settings.registration_open,
        "demo_retention": settings.demo_retention_days > 0,
        # Not built: they wait for the decisions named in the audit plan (§12).
        "coordinator_workflow": False,  # D-06
        "eligibility_and_registry": False,  # D-10, physician-approved criteria
        "surveillance_and_appointments": False,  # D-10
        "notifications": False,  # Phase 3
        "risk_scores": False,  # Phase 3, NOT_AVAILABLE until the scientific gate
    }
