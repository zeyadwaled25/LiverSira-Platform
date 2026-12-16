"""The patient's whole record for the doctor (Phase 2): medical history, medicines, lab results,
side-by-side comparisons and the status summary.

Behind ``LIVERSIRA_PHASE2_REGISTRY`` like every patient route, synthetic patients only. A doctor
reaches the record only through an ACTIVE care link with consent (``care.accessible_patient``, a
non-disclosing 404 otherwise). What a doctor sees follows the shared-history rule of the cases: with
consent v2 every linked doctor sees everything the care team recorded; on an older consent, only what
they recorded themselves. Any linked doctor adds to the record; only the doctor who recorded an entry
removes it, with a reason, and the row stays. The audit trail keeps ids, never the medical content.
"""

from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from liversira_api import audit
from liversira_api.deps import ActorDep, DbDep
from liversira_api.identity.patients import now
from liversira_api.models import Case, ClinicalReview, LabResult, MedicalHistoryEntry, PatientProfile, User
from liversira_api.policies import DOCTOR, forbidden, not_found, require
from liversira_api.policies.patients import shares_history
from liversira_api.records import (
    LAB_BY_CODE, abnormal_values, age_from, attention_points, case_brief, compare_imaging,
    compare_labs, lab_catalog)
from liversira_api.routers.care import accessible_patient, phase2_enabled

router = APIRouter(prefix="/api", tags=["patient record (Phase 2)"], dependencies=[Depends(phase2_enabled)])


# ---- schemas --------------------------------------------------------------------------------------

def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class HistoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["procedure", "medication", "condition", "allergy"]
    name: str = Field(..., min_length=1, max_length=200,
                      description="For example: Microwave ablation, Sofosbuvir 400 mg, Hepatitis C, Penicillin")
    detail: str | None = Field(default=None, max_length=2000,
                               description="Procedure: site, size, result. Medicine: dose and how often.")
    started_on: date | None = Field(default=None, description="A procedure's date; when a medicine or condition began")
    ended_on: date | None = Field(default=None, description="When a medicine was stopped (empty: still taken)")

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name is empty")
        return value

    @field_validator("detail")
    @classmethod
    def _detail(cls, value: str | None) -> str | None:
        return _clean(value)

    @model_validator(mode="after")
    def _dates(self):
        today = date.today()
        for value in (self.started_on, self.ended_on):
            if value is not None and value > today:
                raise ValueError("dates cannot be in the future")
        if self.started_on and self.ended_on and self.ended_on < self.started_on:
            raise ValueError("ended_on is before started_on")
        return self


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    name: str
    detail: str | None = None
    started_on: date | None = None
    ended_on: date | None = None
    active: bool = Field(..., description="A medicine still taken, a condition not ended")
    created_at: datetime
    recorded_by_name: str | None = None
    recorded_by_me: bool = False


class StopIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ended_on: date

    @field_validator("ended_on")
    @classmethod
    def _past(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("the date cannot be in the future")
        return value


class RemoveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=500, description="Why the entry is wrong")


class LabIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    taken_on: date
    results: dict[str, float] = Field(..., description="Test code (see /api/lab-tests) to value, in its unit")
    note: str | None = Field(default=None, max_length=500)

    @field_validator("taken_on")
    @classmethod
    def _past(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("the date cannot be in the future")
        return value

    @field_validator("results")
    @classmethod
    def _results(cls, value: dict[str, float]) -> dict[str, float]:
        if not value:
            raise ValueError("enter at least one result")
        for code, number in value.items():
            test = LAB_BY_CODE.get(code)
            if test is None:
                raise ValueError(f"unknown test {code!r}")
            if not (0 <= number <= test.max_value):
                raise ValueError(f"{test.name}: {number} is out of the possible range")
        return value

    @field_validator("note")
    @classmethod
    def _note(cls, value: str | None) -> str | None:
        return _clean(value)


class LabOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    taken_on: date
    results: dict[str, float]
    note: str | None = None
    created_at: datetime
    recorded_by_name: str | None = None
    recorded_by_me: bool = False


class LabTestOut(BaseModel):
    code: str
    name: str
    unit: str
    low: float | None
    high: float | None
    group: str


class TimelineItem(BaseModel):
    on: date
    kind: Literal["examination", "procedure", "medication_start", "medication_stop", "condition", "allergy", "labs"]
    title: str
    ref_id: int


class RecordOut(BaseModel):
    patient_id: int
    shared_history: bool = Field(..., description="False on an older consent: only what you recorded is shown")
    history: list[HistoryOut]
    labs: list[LabOut] = Field(..., description="Newest first")
    timeline: list[TimelineItem] = Field(..., description="Everything dated, newest first, examinations included")


class LabRow(BaseModel):
    code: str
    name: str
    unit: str
    low: float | None
    high: float | None
    previous: float | None
    current: float | None
    previous_status: str | None
    current_status: str | None
    delta: float | None
    delta_percent: float | None
    trend: str | None = Field(..., description="improved, worsened, stable, changed, new or missing")


class LabComparisonOut(BaseModel):
    previous: LabOut | None
    current: LabOut | None
    rows: list[LabRow]


class CaseBrief(BaseModel):
    id: int
    created_at: datetime
    image_name: str
    image_status: str
    image_label: str | None
    report_status: str | None
    lesion_mentioned: str | None
    lesion_count: str | None
    flag_count: int
    flag_fields: list[str]
    review_state: str
    interpretation: str | None
    next_action: str | None
    reviewed_at: datetime | None
    doctor_name: str | None
    filed_by_me: bool


class ImagingRow(BaseModel):
    field: str
    previous: Any
    current: Any
    changed: bool


class ImagingComparisonOut(BaseModel):
    previous: CaseBrief | None
    current: CaseBrief | None
    rows: list[ImagingRow]
    examinations: list[CaseBrief] = Field(..., description="Every examination you can see, newest first, to pick from")


class AbnormalValue(BaseModel):
    code: str
    name: str
    unit: str
    value: float
    status: str
    low: float | None
    high: float | None


class SummaryOut(BaseModel):
    patient_id: int
    public_ref: str
    display_name: str
    age: int | None
    sex: str | None
    generated_at: datetime
    shared_history: bool
    examinations: int
    latest_examination: CaseBrief | None
    previous_examination: CaseBrief | None
    imaging_changes: list[ImagingRow]
    labs_count: int
    latest_labs: LabOut | None
    abnormal: list[AbnormalValue]
    lab_changes: list[LabRow] = Field(..., description="The newest lab result against the one before it")
    medications: list[HistoryOut] = Field(..., description="Taken now")
    past_medications: list[HistoryOut]
    procedures: list[HistoryOut] = Field(..., description="Newest first")
    conditions: list[HistoryOut]
    allergies: list[HistoryOut]
    attention: list[dict[str, Any]] = Field(..., description="Points to check, as codes the apps word: no_imaging, "
                                                             "latest_flags, unreviewed, image_label_changed, "
                                                             "lesion_count_changed, no_labs, labs_outdated, "
                                                             "lab_worsened, labs_worsened, afp_high")


# ---- loading what the doctor may see --------------------------------------------------------------

def _doctor_patient(db, actor, patient_id: int, request: Request, action: str) -> PatientProfile:
    require(actor.is_(DOCTOR), forbidden("Only a doctor reads a patient's record"))
    try:
        patient, _link = accessible_patient(db, actor, patient_id)
    except HTTPException:
        audit.record(db, action, actor=actor, target_type="patient", target_id=patient_id, outcome=audit.DENIED,
                     request=request, commit=True)
        raise
    return patient


def _names(db, ids) -> dict[int, str]:
    ids = {i for i in ids if i is not None}
    if not ids:
        return {}
    return {u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_(ids)))}


def _history_rows(db, actor, patient) -> list[MedicalHistoryEntry]:
    where = [MedicalHistoryEntry.patient_id == patient.id, MedicalHistoryEntry.removed_at.is_(None)]
    if not shares_history(patient):
        where.append(MedicalHistoryEntry.recorded_by_user_id == actor.user_id)
    return list(db.scalars(select(MedicalHistoryEntry).where(*where)
                           .order_by(MedicalHistoryEntry.started_on.desc(), MedicalHistoryEntry.id.desc())))


def _lab_rows(db, actor, patient) -> list[LabResult]:
    where = [LabResult.patient_id == patient.id, LabResult.removed_at.is_(None)]
    if not shares_history(patient):
        where.append(LabResult.recorded_by_user_id == actor.user_id)
    return list(db.scalars(select(LabResult).where(*where).order_by(LabResult.taken_on.desc(), LabResult.id.desc())))


def _cases(db, actor, patient) -> list[Case]:
    """The patient's examinations the doctor may read, newest first (the same rule as /api/cases)."""
    where = [Case.patient_id == patient.id]
    if not shares_history(patient):
        where.append(Case.user_id == actor.user_id)
    return list(db.scalars(select(Case).where(*where).order_by(Case.created_at.desc(), Case.id.desc())
                           .options(joinedload(Case.user))))


def _briefs(db, actor, cases: list[Case]) -> list[dict[str, Any]]:
    newest: dict[int, ClinicalReview] = {}
    if cases:
        for review in db.scalars(select(ClinicalReview).where(ClinicalReview.case_id.in_([c.id for c in cases]))
                                 .order_by(ClinicalReview.id)):
            newest[review.case_id] = review
    return [case_brief(c, newest.get(c.id), actor.user_id) for c in cases]


def _history_out(entry: MedicalHistoryEntry, names: dict[int, str], actor) -> HistoryOut:
    active = entry.kind in ("medication", "condition") and entry.ended_on is None
    return HistoryOut(id=entry.id, kind=entry.kind, name=entry.name, detail=entry.detail, started_on=entry.started_on,
                      ended_on=entry.ended_on, active=active, created_at=entry.created_at,
                      recorded_by_name=names.get(entry.recorded_by_user_id),
                      recorded_by_me=entry.recorded_by_user_id == actor.user_id)


def _lab_out(lab: LabResult | None, names: dict[int, str], actor) -> LabOut | None:
    if lab is None:
        return None
    return LabOut(id=lab.id, taken_on=lab.taken_on, results=lab.results, note=lab.note, created_at=lab.created_at,
                  recorded_by_name=names.get(lab.recorded_by_user_id),
                  recorded_by_me=lab.recorded_by_user_id == actor.user_id)


def _timeline(history, labs, cases) -> list[TimelineItem]:
    items: list[TimelineItem] = []
    for c in cases:
        items.append(TimelineItem(on=c.created_at.date(), kind="examination", title=c.image_name, ref_id=c.id))
    for e in history:
        if e.kind == "medication":
            if e.started_on:
                items.append(TimelineItem(on=e.started_on, kind="medication_start", title=e.name, ref_id=e.id))
            if e.ended_on:
                items.append(TimelineItem(on=e.ended_on, kind="medication_stop", title=e.name, ref_id=e.id))
        elif e.started_on:
            items.append(TimelineItem(on=e.started_on, kind=e.kind, title=e.name, ref_id=e.id))
    for lab in labs:
        items.append(TimelineItem(on=lab.taken_on, kind="labs", title=", ".join(LAB_BY_CODE[c].name for c in lab.results
                                                                               if c in LAB_BY_CODE), ref_id=lab.id))
    return sorted(items, key=lambda i: (i.on, i.kind == "examination"), reverse=True)


# ---- routes ---------------------------------------------------------------------------------------

@router.get("/lab-tests", response_model=list[LabTestOut])
def lab_tests(actor: ActorDep) -> list[dict]:
    """The lab tests the record takes, with their unit and the typical adult range used for the
    low/high marks (a lab's own printed range wins)."""
    require(actor.is_(DOCTOR), forbidden("Only a doctor records lab results"))
    return lab_catalog()


@router.get("/patients/{patient_id}/record", response_model=RecordOut)
def get_record(patient_id: int, actor: ActorDep, request: Request, db: DbDep) -> RecordOut:
    """The patient's medical history (procedures, medicines, conditions, allergies), lab results and a
    timeline of everything dated, examinations included."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.record_read")
    history, labs, cases = _history_rows(db, actor, patient), _lab_rows(db, actor, patient), _cases(db, actor, patient)
    names = _names(db, [e.recorded_by_user_id for e in history] + [lab.recorded_by_user_id for lab in labs])
    audit.record(db, "patient.record_read", actor=actor, target_type="patient", target_id=patient.id, request=request,
                 commit=True)
    return RecordOut(patient_id=patient.id, shared_history=shares_history(patient),
                     history=[_history_out(e, names, actor) for e in history],
                     labs=[_lab_out(lab, names, actor) for lab in labs], timeline=_timeline(history, labs, cases))


@router.post("/patients/{patient_id}/history", response_model=HistoryOut, status_code=status.HTTP_201_CREATED)
def add_history(patient_id: int, body: HistoryIn, actor: ActorDep, request: Request, db: DbDep) -> HistoryOut:
    """Add a procedure (microwave ablation, RFA, TACE, resection...), a medicine, a condition or an allergy."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.history_add")
    if body.kind not in ("medication", "condition") and body.ended_on is not None:
        raise HTTPException(422, "Only a medicine or a condition has an end date")
    entry = MedicalHistoryEntry(patient_id=patient.id, kind=body.kind, name=body.name, detail=body.detail,
                                started_on=body.started_on, ended_on=body.ended_on,
                                recorded_by_user_id=actor.user_id,
                                ended_by_user_id=actor.user_id if body.ended_on else None)
    db.add(entry)
    db.flush()
    audit.record(db, "patient.history_add", actor=actor, target_type="patient", target_id=patient.id, request=request,
                 details={"entry_id": entry.id, "kind": entry.kind})
    db.commit()
    return _history_out(entry, _names(db, [actor.user_id]), actor)


def _entry(db, patient, entry_id: int) -> MedicalHistoryEntry:
    entry = db.get(MedicalHistoryEntry, entry_id)
    require(entry is not None and entry.patient_id == patient.id and entry.removed_at is None,
            not_found("Entry not found"))
    return entry


@router.post("/patients/{patient_id}/history/{entry_id}/stop", response_model=HistoryOut)
def stop_history(patient_id: int, entry_id: int, body: StopIn, actor: ActorDep, request: Request,
                 db: DbDep) -> HistoryOut:
    """A medicine was stopped, or a condition ended, on ``ended_on``. Any linked doctor may record it."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.history_stop")
    entry = _entry(db, patient, entry_id)
    if not shares_history(patient):
        require(entry.recorded_by_user_id == actor.user_id, not_found("Entry not found"))
    if entry.kind not in ("medication", "condition"):
        raise HTTPException(422, "Only a medicine or a condition can be stopped")
    if entry.ended_on is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "It is already stopped")
    if entry.started_on and body.ended_on < entry.started_on:
        raise HTTPException(422, "The stop date is before the start date")
    entry.ended_on, entry.ended_by_user_id = body.ended_on, actor.user_id
    audit.record(db, "patient.history_stop", actor=actor, target_type="patient", target_id=patient.id,
                 request=request, details={"entry_id": entry.id})
    db.commit()
    return _history_out(entry, _names(db, [entry.recorded_by_user_id]), actor)


@router.post("/patients/{patient_id}/history/{entry_id}/remove", status_code=status.HTTP_204_NO_CONTENT)
def remove_history(patient_id: int, entry_id: int, body: RemoveIn, actor: ActorDep, request: Request,
                   db: DbDep) -> None:
    """Remove a wrong entry. Only the doctor who recorded it; the row is kept with the reason."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.history_remove")
    entry = _entry(db, patient, entry_id)
    require(entry.recorded_by_user_id == actor.user_id,
            forbidden("Only the doctor who recorded this entry can remove it"))
    entry.removed_at, entry.removed_by_user_id, entry.removed_reason = now(), actor.user_id, body.reason.strip()
    audit.record(db, "patient.history_remove", actor=actor, target_type="patient", target_id=patient.id,
                 request=request, details={"entry_id": entry.id})
    db.commit()


@router.post("/patients/{patient_id}/labs", response_model=LabOut, status_code=status.HTTP_201_CREATED)
def add_labs(patient_id: int, body: LabIn, actor: ActorDep, request: Request, db: DbDep) -> LabOut:
    """Record one day's lab results (liver panel, blood count, kidney, AFP)."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.labs_add")
    lab = LabResult(patient_id=patient.id, taken_on=body.taken_on, results=body.results, note=body.note,
                    recorded_by_user_id=actor.user_id)
    db.add(lab)
    db.flush()
    audit.record(db, "patient.labs_add", actor=actor, target_type="patient", target_id=patient.id, request=request,
                 details={"lab_id": lab.id, "tests": sorted(body.results)})
    db.commit()
    return _lab_out(lab, _names(db, [actor.user_id]), actor)


@router.post("/patients/{patient_id}/labs/{lab_id}/remove", status_code=status.HTTP_204_NO_CONTENT)
def remove_labs(patient_id: int, lab_id: int, body: RemoveIn, actor: ActorDep, request: Request, db: DbDep) -> None:
    """Remove a wrong lab result. Only the doctor who recorded it; the row is kept with the reason."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.labs_remove")
    lab = db.get(LabResult, lab_id)
    require(lab is not None and lab.patient_id == patient.id and lab.removed_at is None, not_found("Result not found"))
    require(lab.recorded_by_user_id == actor.user_id, forbidden("Only the doctor who recorded this result can remove it"))
    lab.removed_at, lab.removed_by_user_id, lab.removed_reason = now(), actor.user_id, body.reason.strip()
    audit.record(db, "patient.labs_remove", actor=actor, target_type="patient", target_id=patient.id,
                 request=request, details={"lab_id": lab.id})
    db.commit()


def _pick(rows: list, wanted: int | None, default_index: int, what: str):
    if wanted is None:
        return rows[default_index] if len(rows) > default_index else None
    found = next((r for r in rows if r.id == wanted), None)
    require(found is not None, not_found(f"{what} not found"))
    return found


@router.get("/patients/{patient_id}/compare/labs", response_model=LabComparisonOut)
def compare_lab_results(patient_id: int, actor: ActorDep, request: Request, db: DbDep,
                        previous: Annotated[int | None, Query(description="A lab result id (default: the second newest)")] = None,
                        current: Annotated[int | None, Query(description="A lab result id (default: the newest)")] = None,
                        ) -> LabComparisonOut:
    """Two lab results side by side: each value, its change, whether it is inside the usual range, and
    whether it moved towards the range (improved) or away from it (worsened)."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.compare_labs")
    labs = _lab_rows(db, actor, patient)
    a, b = _pick(labs, previous, 1, "Lab result"), _pick(labs, current, 0, "Lab result")
    if a is not None and b is not None and (a.taken_on, a.id) > (b.taken_on, b.id):
        a, b = b, a  # always older -> newer
    names = _names(db, [x.recorded_by_user_id for x in (a, b) if x is not None])
    return LabComparisonOut(previous=_lab_out(a, names, actor), current=_lab_out(b, names, actor),
                            rows=compare_labs(a, b) if b is not None else [])


@router.get("/patients/{patient_id}/compare/imaging", response_model=ImagingComparisonOut)
def compare_examinations(patient_id: int, actor: ActorDep, request: Request, db: DbDep,
                         previous: Annotated[int | None, Query(description="A case id (default: the second newest)")] = None,
                         current: Annotated[int | None, Query(description="A case id (default: the newest)")] = None,
                         ) -> ImagingComparisonOut:
    """Two examinations side by side: what the image model, the report reader and the doctor's review
    recorded for each, and which of those changed. The images themselves come from
    ``/api/cases/{id}/image``. Nothing measures the lesion: the doctor compares the images."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.compare_imaging")
    cases = _cases(db, actor, patient)
    a, b = _pick(cases, previous, 1, "Examination"), _pick(cases, current, 0, "Examination")
    if a is not None and b is not None and (a.created_at, a.id) > (b.created_at, b.id):
        a, b = b, a
    briefs = _briefs(db, actor, cases)
    by_id = {x["id"]: x for x in briefs}
    pa, pb = (by_id[a.id] if a else None), (by_id[b.id] if b else None)
    for row in (a, b):
        if row is not None and row.user_id != actor.user_id:
            audit.record(db, "case.view_shared", actor=actor, target_type="case", target_id=row.id, request=request,
                         details={"patient_id": patient.id, "filed_by": row.user_id})
    db.commit()
    return ImagingComparisonOut(previous=pa, current=pb, rows=compare_imaging(pa, pb) if pa and pb else [],
                                examinations=briefs)


@router.get("/patients/{patient_id}/summary", response_model=SummaryOut)
def patient_summary(patient_id: int, actor: ActorDep, request: Request, db: DbDep) -> SummaryOut:
    """The patient's whole status on one screen: the latest examination and what changed since the
    one before, the latest labs with the values outside the usual range and their change, the medicines
    taken now, past procedures, conditions, allergies, and points to check. Built from what was
    recorded: it does not diagnose or score."""
    patient = _doctor_patient(db, actor, patient_id, request, "patient.summary_read")
    history, labs, cases = _history_rows(db, actor, patient), _lab_rows(db, actor, patient), _cases(db, actor, patient)
    briefs = _briefs(db, actor, cases)
    names = _names(db, [e.recorded_by_user_id for e in history] + [lab.recorded_by_user_id for lab in labs])
    lab_rows = compare_labs(labs[1], labs[0]) if len(labs) > 1 else []
    today = date.today()
    out = [_history_out(e, names, actor) for e in history]
    audit.record(db, "patient.summary_read", actor=actor, target_type="patient", target_id=patient.id, request=request,
                 commit=True)
    return SummaryOut(
        patient_id=patient.id, public_ref=patient.public_ref, display_name=patient.display_name,
        age=age_from(patient.birth_year, today), sex=patient.sex, generated_at=now(),
        shared_history=shares_history(patient), examinations=len(briefs),
        latest_examination=briefs[0] if briefs else None,
        previous_examination=briefs[1] if len(briefs) > 1 else None,
        imaging_changes=compare_imaging(briefs[1], briefs[0]) if len(briefs) > 1 else [],
        labs_count=len(labs), latest_labs=_lab_out(labs[0], names, actor) if labs else None,
        abnormal=abnormal_values(labs[0]) if labs else [], lab_changes=lab_rows,
        medications=[e for e in out if e.kind == "medication" and e.active],
        past_medications=[e for e in out if e.kind == "medication" and not e.active],
        procedures=[e for e in out if e.kind == "procedure"],
        conditions=[e for e in out if e.kind == "condition"],
        allergies=[e for e in out if e.kind == "allergy"],
        attention=attention_points(briefs, labs, lab_rows, today),
    )

