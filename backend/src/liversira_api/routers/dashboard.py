"""The doctor's dashboard: counts of their cases and patients, and the newest cases, in one call.

Only what the doctor may already open is counted: their own research cases, and patients' cases
while the care link and consent are open (the same rule as ``GET /api/cases``).
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from liversira_api.deps import ActorDep, DbDep, SettingsDep
from liversira_api.identity.patients import accessible_patient_ids, expire_if_due
from liversira_api.cases import CRITICAL
from liversira_api.models import Case, CareLink
from liversira_api.policies import forbidden, require
from liversira_api.policies.cases import can_list_own_cases
from liversira_api.policies.patients import INVITED
from liversira_api.routers.cases import priority_order
from liversira_api.schemas import CaseSummary

router = APIRouter(prefix="/api", tags=["dashboard"])


class DashboardOut(BaseModel):
    cases_total: int
    cases_this_week: int
    cases_flagged: int = Field(..., description="Cases that need checking first: a review flag, or a count above 0 "
                                                "from C3 with no flag")
    cases_critical: int = Field(0, description="Not reviewed yet, with a critical flag")
    cases_to_review: int = Field(..., description="Cases with a usable result and no review yet")
    patient_cases: int
    patients_linked: int = Field(..., description="Patients the doctor may open now (active link and consent)")
    requests_waiting: int = Field(..., description="Invitations and link requests not answered yet")
    verification_status: str
    recent: list[CaseSummary]
    review_first: list[CaseSummary] = Field(default_factory=list, description=(
        "Not reviewed yet and needing a check, in the review order: critical flags, review flags, then counts "
        "above 0 from C3 (newest first within each)"))


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(actor: ActorDep, db: DbDep, settings: SettingsDep) -> DashboardOut:
    require(can_list_own_cases(actor), forbidden("Only a doctor's account has a dashboard"))
    patients = accessible_patient_ids(db, actor) if settings.phase2_registry else []
    mine = [Case.user_id == actor.user_id, or_(Case.patient_id.is_(None), Case.patient_id.in_(patients))]

    def count(*where) -> int:
        return db.scalar(select(func.count()).select_from(Case).where(*mine, *where)) or 0

    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    waiting = 0
    if settings.phase2_registry:
        links = db.scalars(select(CareLink).where(CareLink.doctor_user_id == actor.user_id,
                                                  CareLink.status == INVITED)).all()
        if any(expire_if_due(link) for link in links):
            db.commit()
        waiting = sum(1 for link in links if link.status == INVITED)
    recent = db.scalars(select(Case).where(*mine).order_by(Case.created_at.desc(), Case.id.desc()).limit(6)
                        .options(joinedload(Case.user))).all()
    unreviewed = (Case.review_state == "NOT_STARTED", Case.review_priority.is_not(None))
    review_first = db.scalars(select(Case).where(*mine, *unreviewed)
                              .order_by(*priority_order(), Case.created_at.desc(), Case.id.desc()).limit(5)
                              .options(joinedload(Case.user))).all()
    return DashboardOut(
        cases_total=count(), cases_this_week=count(Case.created_at >= week_ago),
        cases_flagged=count(Case.review_priority.is_not(None)),
        cases_critical=count(Case.review_state == "NOT_STARTED", Case.review_priority == CRITICAL),
        cases_to_review=count(Case.review_state == "NOT_STARTED", Case.image_status == "ok"),
        patient_cases=count(Case.patient_id.is_not(None)), patients_linked=len(patients), requests_waiting=waiting,
        verification_status=actor.verification, recent=recent, review_first=review_first)
