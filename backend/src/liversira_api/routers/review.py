"""Clinical review, decisions and patient reports (audit Slice 6).

The doctor's review and decisions work on every case of their own, private research cases included
(the MVP's review). Patient reports, and the patient's own "my examinations" view, are Phase 2:
behind ``LIVERSIRA_PHASE2_REGISTRY`` and synthetic patients only (PENDING_APPROVAL, D-01, D-09).

The patient view is built from an allowlist (``PatientExamination``): no model output, label,
probability, flag or model version can reach a patient, whatever the case holds.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from liversira_api import audit
from liversira_api.deps import ActorDep, DbDep
from liversira_api.identity.patients import care_access_for, now, view_access_for
from liversira_api.models import Case, ClinicalDecision, ClinicalReview, PatientReport, ReportRevision
from liversira_api.policies import not_found, require
from liversira_api.policies.cases import can_review_case, can_view_case
from liversira_api.policies.review import (
    DECISION_KINDS, DRAFT, NEXT_ACTIONS, PUBLISHED, RELEASED, REVIEWED, can_write_patient_report, flag_codes,
    publish_blockers)
from liversira_api.routers.care import my_patient, phase2_enabled

router = APIRouter(prefix="/api", tags=["clinical review"])
CASE_NOT_FOUND = "Case not found"


# ---- schemas --------------------------------------------------------------------------------------

def _text(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("is empty")
    return value


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    acknowledged_flags: list[str] = Field(default_factory=list,
                                          description="The codes of the case's review flags the doctor has read")
    interpretation: str = Field(..., min_length=1, max_length=5000, description="The doctor's own interpretation")
    next_action: Literal[NEXT_ACTIONS]  # type: ignore[valid-type]

    _strip = field_validator("interpretation")(_text)


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reviewer_user_id: int | None
    acknowledged_flags: list[str]
    interpretation: str
    next_action: str
    created_at: datetime


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal[DECISION_KINDS]  # type: ignore[valid-type]
    rationale: str = Field(..., min_length=3, max_length=2000)

    _strip = field_validator("rationale")(_text)


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    decided_by_user_id: int | None
    kind: str
    rationale: str
    created_at: datetime


class RevisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(..., min_length=1, max_length=10000, description="Plain language, written for the patient")
    reason: str | None = Field(default=None, max_length=500, description="Required to correct a published report")

    _strip = field_validator("body")(_text)


class RevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    revision_no: int
    body: str
    reason: str | None
    author_user_id: int | None
    created_at: datetime


class PatientReportOut(BaseModel):
    status: str
    published_at: datetime | None
    published_revision_no: int | None
    revisions: list[RevisionOut]


class ReviewStateOut(BaseModel):
    case_id: int
    review_state: str
    flag_codes: list[str]
    reviews: list[ReviewOut]
    decisions: list[DecisionOut]
    patient_report: PatientReportOut | None
    publish_blockers: list[str] = Field(..., description="Why a patient report cannot be published yet")


class PatientReportView(BaseModel):
    """What a patient reads: the doctor's published text only."""

    body: str
    published_at: datetime
    revision_no: int
    corrected: bool


class PatientExamination(BaseModel):
    """The patient-safe projection of a case (an allowlist): never the AI output."""

    model_config = ConfigDict(extra="forbid")

    id: int
    examined_at: datetime
    status: Literal["IN_PROGRESS", "REPORT_AVAILABLE"]
    doctor_name: str
    report: PatientReportView | None = None


# ---- the doctor -----------------------------------------------------------------------------------

def reviewable_case(db, actor, case_id: int) -> tuple[Case, bool]:
    case = db.get(Case, case_id)
    access = care_access_for(db, actor, case) if case is not None else False
    require(case is not None and can_review_case(actor, case, access), not_found(CASE_NOT_FOUND))
    return case, access


def _reviews(db, case_id):
    return db.scalars(select(ClinicalReview).where(ClinicalReview.case_id == case_id).order_by(ClinicalReview.id)).all()


def _decisions(db, case_id):
    return db.scalars(select(ClinicalDecision).where(ClinicalDecision.case_id == case_id)
                      .order_by(ClinicalDecision.id)).all()


def _report(db, case_id) -> PatientReport | None:
    return db.scalar(select(PatientReport).where(PatientReport.case_id == case_id))


def _report_out(report: PatientReport | None) -> PatientReportOut | None:
    if report is None:
        return None
    published = next((r.revision_no for r in report.revisions if r.id == report.published_revision_id), None)
    return PatientReportOut(status=report.status, published_at=report.published_at, published_revision_no=published,
                            revisions=[RevisionOut.model_validate(r) for r in report.revisions])


def _state(db, case: Case) -> ReviewStateOut:
    reviews, decisions = _reviews(db, case.id), _decisions(db, case.id)
    return ReviewStateOut(case_id=case.id, review_state=case.review_state, flag_codes=sorted(flag_codes(case)),
                          reviews=[ReviewOut.model_validate(r) for r in reviews],
                          decisions=[DecisionOut.model_validate(d) for d in decisions],
                          patient_report=_report_out(_report(db, case.id)),
                          publish_blockers=publish_blockers(case, reviews, decisions))


@router.get("/cases/{case_id}/review", response_model=ReviewStateOut)
def get_review(case_id: int, actor: ActorDep, db: DbDep) -> ReviewStateOut:
    """The case's reviews, decisions, patient report (if any) and what still blocks publishing. Another
    linked doctor may read it; only the filing doctor adds to it."""
    case = db.get(Case, case_id)
    require(case is not None and can_view_case(actor, case, *view_access_for(db, actor, case)),
            not_found(CASE_NOT_FOUND))
    return _state(db, case)


@router.post("/cases/{case_id}/reviews", response_model=ReviewStateOut, status_code=status.HTTP_201_CREATED)
def add_review(case_id: int, body: ReviewIn, actor: ActorDep, request: Request, db: DbDep) -> ReviewStateOut:
    """Record a review. Acknowledging a flag the case does not have is refused (422)."""
    case, _ = reviewable_case(db, actor, case_id)
    unknown = set(body.acknowledged_flags) - flag_codes(case)
    if unknown:
        raise HTTPException(422, f"The case has no flag {sorted(unknown)[0]}")
    db.add(ClinicalReview(case_id=case.id, reviewer_user_id=actor.user_id,
                          acknowledged_flags=sorted(set(body.acknowledged_flags)),
                          interpretation=body.interpretation, next_action=body.next_action))
    if case.review_state != RELEASED:
        case.review_state = REVIEWED
    audit.record(db, "case.review", actor=actor, target_type="case", target_id=case.id, request=request,
                 details={"next_action": body.next_action,
                          "all_flags_acknowledged": flag_codes(case) <= set(body.acknowledged_flags)})
    db.commit()
    return _state(db, case)


@router.post("/cases/{case_id}/decisions", response_model=ReviewStateOut, status_code=status.HTTP_201_CREATED)
def add_decision(case_id: int, body: DecisionIn, actor: ActorDep, request: Request, db: DbDep) -> ReviewStateOut:
    """Record a decision with its rationale (append-only)."""
    case, _ = reviewable_case(db, actor, case_id)
    db.add(ClinicalDecision(case_id=case.id, decided_by_user_id=actor.user_id, kind=body.kind,
                            rationale=body.rationale))
    audit.record(db, "case.decision", actor=actor, target_type="case", target_id=case.id, request=request,
                 details={"kind": body.kind})
    db.commit()
    return _state(db, case)


def _report_case(db, actor, case_id: int) -> Case:
    case, access = reviewable_case(db, actor, case_id)
    require(can_write_patient_report(actor, case, access),
            HTTPException(status.HTTP_409_CONFLICT, "Only a patient's case has a patient report"))
    return case


@router.post("/cases/{case_id}/patient-report/revisions", response_model=ReviewStateOut,
             status_code=status.HTTP_201_CREATED, dependencies=[Depends(phase2_enabled)])
def add_revision(case_id: int, body: RevisionIn, actor: ActorDep, request: Request, db: DbDep) -> ReviewStateOut:
    """Write the patient report (a new revision each time; nothing is edited). Once the report is
    published, a new revision is a correction and needs a ``reason``; the patient keeps seeing the
    published revision until the correction is published."""
    case = _report_case(db, actor, case_id)
    report = _report(db, case.id)
    if report is None:
        report = PatientReport(case_id=case.id, patient_id=case.patient_id, status=DRAFT,
                               created_by_user_id=actor.user_id)
        db.add(report)
    if report.status == PUBLISHED and not (body.reason and body.reason.strip()):
        raise HTTPException(422, "A correction to a published report needs a reason")
    number = max((r.revision_no for r in report.revisions), default=0) + 1
    report.revisions.append(ReportRevision(revision_no=number, body=body.body, reason=body.reason,
                                           author_user_id=actor.user_id))
    db.flush()
    audit.record(db, "patient_report.revision", actor=actor, target_type="case", target_id=case.id, request=request,
                 details={"revision_no": number, "correction": report.status == PUBLISHED})
    db.commit()
    return _state(db, case)


@router.post("/cases/{case_id}/patient-report/publish", response_model=ReviewStateOut,
             dependencies=[Depends(phase2_enabled)])
def publish(case_id: int, actor: ActorDep, request: Request, db: DbDep) -> ReviewStateOut:
    """Release the newest revision to the patient. Refused (409, with the reasons) without a review
    that acknowledged every flag, or when the image model gave no usable result and no MANUAL_REVIEW
    decision was recorded."""
    case = _report_case(db, actor, case_id)
    report = _report(db, case.id)
    if report is None or not report.revisions:
        raise HTTPException(status.HTTP_409_CONFLICT, "Write the patient report first")
    blockers = publish_blockers(case, _reviews(db, case.id), _decisions(db, case.id))
    if blockers:
        audit.record(db, "patient_report.publish", actor=actor, target_type="case", target_id=case.id,
                     outcome=audit.DENIED, request=request, details={"blockers": blockers}, commit=True)
        raise HTTPException(status.HTTP_409_CONFLICT, {"message": "The report cannot be published yet",
                                                       "blockers": blockers})
    latest = report.revisions[-1]
    if report.published_revision_id == latest.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "This revision is already published")
    report.status, report.published_revision_id, report.published_at = PUBLISHED, latest.id, now()
    case.review_state = RELEASED
    audit.record(db, "patient_report.publish", actor=actor, target_type="case", target_id=case.id, request=request,
                 details={"revision_no": latest.revision_no})
    db.commit()
    return _state(db, case)


# ---- the patient ----------------------------------------------------------------------------------

def _examination(db, case: Case, with_report: bool, report=False) -> PatientExamination:
    """``report``: the case's PatientReport when the caller loaded it already (None: it has none)."""
    report = _report(db, case.id) if report is False else report
    published = None
    if report is not None and report.published_revision_id is not None:
        published = next(r for r in report.revisions if r.id == report.published_revision_id)
    view = None
    if with_report and published is not None:
        view = PatientReportView(body=published.body, published_at=report.published_at,
                                 revision_no=published.revision_no, corrected=published.revision_no > 1)
    doctor = case.user
    return PatientExamination(id=case.id, examined_at=case.created_at,
                              status="REPORT_AVAILABLE" if published is not None else "IN_PROGRESS",
                              doctor_name=doctor.full_name if doctor else "", report=view)


@router.get("/me/examinations", response_model=list[PatientExamination], dependencies=[Depends(phase2_enabled)])
def my_examinations(actor: ActorDep, db: DbDep) -> list[PatientExamination]:
    """The patient's examinations, newest first, with a neutral status only."""
    patient = my_patient(db, actor)
    cases = db.scalars(select(Case).where(Case.patient_id == patient.id)
                       .order_by(Case.created_at.desc(), Case.id.desc()).options(joinedload(Case.user))).all()
    # Every case's report and revisions at once, not two queries per case.
    reports = {r.case_id: r for r in db.scalars(select(PatientReport).where(
        PatientReport.case_id.in_([c.id for c in cases])).options(selectinload(PatientReport.revisions)))} \
        if cases else {}
    return [_examination(db, c, with_report=False, report=reports.get(c.id)) for c in cases]


@router.get("/me/examinations/{case_id}", response_model=PatientExamination, dependencies=[Depends(phase2_enabled)])
def my_examination(case_id: int, actor: ActorDep, request: Request, db: DbDep) -> PatientExamination:
    """One examination with its published report, if any (never a draft)."""
    patient = my_patient(db, actor)
    case = db.get(Case, case_id)
    require(case is not None and case.patient_id == patient.id, not_found("Examination not found"))
    audit.record(db, "patient_report.read", actor=actor, target_type="case", target_id=case.id, request=request,
                 commit=True)
    return _examination(db, case, with_report=True)
