"""Database tables: users, their cases, the AI inference records of each case, and the legacy predictions."""

import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String, Text,
                        event)
from sqlalchemy import true as sa_true
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from liversira_api.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Always stored lower-case (sign-up and sign-in lower-case it), so the unique index is
    # case-insensitive in practice (audit F-23).
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    # Empty for an account made with Google sign-in that never set a password (no password signs in).
    password_hash: Mapped[str] = mapped_column(String(100))
    # Migration 0008: the Google account ("sub" of its ID token) linked to this account, if any.
    google_sub: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Slice 3 (migration 0004). One primary role per account (D-12); every account made before it is
    # a DOCTOR with full access to their own private research cases and nothing else (N-06).
    primary_role: Mapped[str] = mapped_column(String(16), default="DOCTOR", server_default="DOCTOR")
    account_status: Mapped[str] = mapped_column(String(16), default="ACTIVE", server_default="ACTIVE")
    # Bumped to end every session of the account at once (sign-out everywhere, suspension).
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, onupdate=utcnow)

    predictions: Mapped[list["Prediction"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    cases: Mapped[list["Case"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    @property
    def has_password(self) -> bool:
        return bool(self.password_hash)

    @property
    def google_linked(self) -> bool:
        return self.google_sub is not None

    doctor_profile: Mapped["DoctorProfile | None"] = relationship(back_populates="user", cascade="all, delete-orphan",
                                                                  uselist=False)


class Prediction(Base):
    """One run of a model for a user. ``result`` keeps the model's full output as JSON."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # "image" or "report"
    patient_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(16))  # "ok" or "rejected"
    summary: Mapped[str] = mapped_column(String(200))
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    input_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    input_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    input_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    user: Mapped[User] = relationship(back_populates="predictions")


class Case(Base):
    """One case: an ultrasound image and, optionally, the report from the same examination.

    ``content`` is what the Case review screen shows (``cases.build_case``), with both models' outputs.
    The image is kept so the case can be reviewed again from the history; deleting the case deletes it.
    """

    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Indexed with created_at and id (``__table_args__``, migration 0011): a doctor's list, newest first.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    image_name: Mapped[str] = mapped_column(String(255))
    image_type: Mapped[str] = mapped_column(String(32))
    image_sha256: Mapped[str] = mapped_column(String(64))
    # Deferred: the history list does not load the images. Cases saved before Slice 2 (migration 0003)
    # keep their bytes here as well as in image_assets; new cases store them in image_assets only.
    image_data: Mapped[bytes | None] = deferred(mapped_column(LargeBinary, nullable=True))
    report_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    same_exam: Mapped[bool] = mapped_column(Boolean, default=False)
    image_label: Mapped[str | None] = mapped_column(String(32), nullable=True)  # "HCC-like", "hemangioma-like"
    image_status: Mapped[str] = mapped_column(String(16))  # "ok" or "rejected"
    report_status: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "ok", "unavailable" or None
    flag_count: Mapped[int] = mapped_column(Integer, default=0)
    flag_fields: Mapped[list[str]] = mapped_column(JSON, default=list)
    content: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    # Slice 1 (migration 0002). Null on cases saved before the server required the confirmation.
    liver_confirmed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # Every case so far is a doctor's private research case (baseline D-05): no patient, never shown to one.
    visibility_state: Mapped[str] = mapped_column(String(16), default="PRIVATE", server_default="PRIVATE")
    case_type: Mapped[str] = mapped_column(String(16), default="research", server_default="research")
    review_state: Mapped[str] = mapped_column(String(24), default="NOT_STARTED", server_default="NOT_STARTED")
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, onupdate=utcnow)
    # Slice 2 (migration 0003): what the uploader confirmed about the data, and when the research-demo
    # retention deletes the case (null: kept until the owner deletes it).
    data_attestation: Mapped[str | None] = mapped_column(String(48), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    # Slice 6 (migration 0007, Phase 2): a case made for a patient through a care link. Null on research
    # cases, which no patient ever sees.
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patient_profiles.id", ondelete="RESTRICT"),
                                                   nullable=True)  # indexed with created_at, id (0011)
    care_link_id: Mapped[int | None] = mapped_column(ForeignKey("care_links.id", ondelete="SET NULL"),
                                                     nullable=True)
    # Migration 0010: the review order (``cases.review_priority``): 1 critical flag, 2 review flag,
    # 3 a count above 0 from C3 with no flag; null when nothing needs checking first.
    review_priority: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)

    user: Mapped[User] = relationship(back_populates="cases")

    @property
    def doctor_user_id(self) -> int:
        """The doctor who filed the case: only they review, change or delete it."""
        return self.user_id

    @property
    def doctor_name(self) -> str | None:
        return self.user.full_name if self.user is not None else None

    asset: Mapped["ImageAsset | None"] = relationship(back_populates="case", cascade="all, delete-orphan",
                                                      uselist=False)
    inferences: Mapped[list["AIInference"]] = relationship(back_populates="case", cascade="all, delete-orphan",
                                                           order_by="AIInference.created_at")

    # Migration 0011. The lists order by (created_at DESC, id DESC) within one doctor (GET /api/cases, the
    # dashboard) or one patient (a patient's history, record and examinations): each index reads the
    # first page in order and stops, instead of filtering every case by date. They also serve the
    # foreign keys, so they replace the single-column indexes on user_id and patient_id.
    __table_args__ = (
        Index("ix_cases_user_id_created_at_id", "user_id", created_at.desc(), id.desc()),
        Index("ix_cases_patient_id_created_at_id", "patient_id", created_at.desc(), id.desc()),
    )


class ImageAsset(Base):
    """The stored copy of a case's image (baseline §2.2 ImageAsset), behind ``storage.ImageStorage``.

    New uploads are re-encoded without metadata (EXIF, text chunks; ``metadata_stripped``) after their
    orientation is applied, so ``stored_sha256`` differs from ``original_sha256``, the hash of the
    upload the model read (kept for provenance). Burned-in text in the pixels is not removed (N-12).
    """

    __tablename__ = "image_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), unique=True)
    storage_backend: Mapped[str] = mapped_column(String(16))  # "database"; object storage later
    storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_type: Mapped[str] = mapped_column(String(32))
    original_sha256: Mapped[str] = mapped_column(String(64))
    stored_sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata_stripped: Mapped[bool] = mapped_column(Boolean)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    data: Mapped[bytes | None] = deferred(mapped_column(LargeBinary, nullable=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped[Case] = relationship(back_populates="asset")


def new_uuid() -> str:
    return str(uuid.uuid4())


NullableJSON = JSON(none_as_null=True)  # a missing value is SQL NULL, not the JSON text 'null'


class AIInference(Base):
    """One run of one model on one input: immutable (baseline §2.1.4, constitution §5).

    ``output`` is the AI package's own output, verbatim; the provenance columns trace it to the exact
    artifacts (``liversira_api.ai.registry``). A re-run is a new row. Rows backfilled from cases saved
    before Slice 1 have ``provenance_completeness = 'legacy_partial'`` and null checksums.
    """

    __tablename__ = "ai_inferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(8))  # "cv" or "nlp"
    status: Mapped[str] = mapped_column(String(16))  # ai.contracts.INFERENCE_STATUSES
    model_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model_version: Mapped[str | None] = mapped_column(String(160), nullable=True)
    artifact_checksums: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)
    preprocessing_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    calibration_version: Mapped[str | None] = mapped_column(String(80), nullable=True)
    pipeline_versions: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)
    upstream_preprocessing: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)
    input_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    input_validation: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)
    runtime: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)
    output: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)
    ai_repo_commit: Mapped[str | None] = mapped_column(String(40), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provenance_completeness: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    case: Mapped[Case] = relationship(back_populates="inferences")


class ImmutableRecordError(RuntimeError):
    """An insert-only record was about to be changed."""


@event.listens_for(AIInference, "before_update")
def _inference_is_immutable(mapper, connection, target) -> None:
    raise ImmutableRecordError("AI inference records are immutable: record a new attempt instead")


class ModelVersion(Base):
    """A model version this Platform has served (baseline §2.2), seeded from the AI package's files."""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(8))
    name: Mapped[str] = mapped_column(String(120))
    version: Mapped[str] = mapped_column(String(160), unique=True)
    artifact_checksum: Mapped[str] = mapped_column(String(64))  # sha256 of the sorted artifact checksums
    model_card_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    validation_status: Mapped[str] = mapped_column(String(32), default="RESEARCH_ONLY",
                                                   server_default="RESEARCH_ONLY")
    release_status: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    """Append-only audit trail (baseline §2.2, constitution §11). The ORM refuses updates and deletes.

    It records who did what to which record, never medical content: ``details`` holds identifiers and
    outcomes only. ``actor_user_id`` is a plain number, not a foreign key, so deleting an account
    leaves its trail in place.
    """

    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    actor_role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    target_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    outcome: Mapped[str] = mapped_column(String(16))  # success, denied or failure
    correlation_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    client: Mapped[str | None] = mapped_column(String(64), nullable=True)  # a hash of the address, not the address
    details: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)


@event.listens_for(AuditEvent, "before_update")
@event.listens_for(AuditEvent, "before_delete")
def _audit_is_append_only(mapper, connection, target) -> None:
    raise ImmutableRecordError("audit events are append-only")


class DoctorProfile(Base):
    """A doctor's professional details and current verification status (baseline §2.2, §4.1, Slice 4).

    The status changes only through ``identity.doctor`` (the state machine), each change recorded in
    ``doctor_verifications``. Accounts made before Slice 4 have no profile: NOT_SUBMITTED, never
    verified silently (R-DV-02).
    """

    __tablename__ = "doctor_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    license_number: Mapped[str] = mapped_column(String(64))
    license_authority: Mapped[str] = mapped_column(String(120))
    specialty: Mapped[str] = mapped_column(String(120))
    institution: Mapped[str | None] = mapped_column(String(200), nullable=True)
    country: Mapped[str] = mapped_column(String(2), default="EG", server_default="EG")
    verification_status: Mapped[str] = mapped_column(String(16), default="NOT_SUBMITTED",
                                                     server_default="NOT_SUBMITTED")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="doctor_profile")
    history: Mapped[list["DoctorVerification"]] = relationship(back_populates="profile", cascade="all, delete-orphan",
                                                               order_by="DoctorVerification.id")


class DoctorVerification(Base):
    """One change of a doctor's verification status: who, when, why, and the details it was based on.

    Append-only: a decision is never edited, a later one is added.
    """

    __tablename__ = "doctor_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("doctor_profiles.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str] = mapped_column(String(16))
    to_status: Mapped[str] = mapped_column(String(16))
    event: Mapped[str] = mapped_column(String(24))  # submit, approve, reject, revoke, credential_change
    actor_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(NullableJSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profile: Mapped[DoctorProfile] = relationship(back_populates="history")


@event.listens_for(DoctorVerification, "before_update")
def _verification_history_is_append_only(mapper, connection, target) -> None:
    raise ImmutableRecordError("verification history is append-only")


# ── Phase 2 (Slices 5-6): behind LIVERSIRA_PHASE2_REGISTRY, synthetic data only (PENDING_APPROVAL) ──

class PatientProfile(Base):
    """A patient (baseline §2.2): an internal ID, a pseudonymous reference and minimal fields only.

    ``public_ref`` is what screens and exports show; the AI never receives any of these fields
    (R-DP-04). ``synthetic`` must be true while Phase 2 is not approved for real patients.
    """

    __tablename__ = "patient_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    public_ref: Mapped[str] = mapped_column(String(16), unique=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
                                                unique=True)
    display_name: Mapped[str] = mapped_column(String(120))
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sex: Mapped[str | None] = mapped_column(String(8), nullable=True)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True, server_default=sa_true())
    created_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    care_links: Mapped[list["CareLink"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    consents: Mapped[list["ConsentRecord"]] = relationship(back_populates="patient", cascade="all, delete-orphan",
                                                           order_by="ConsentRecord.id")


class ConsentRecord(Base):
    """One consent event (baseline §4.7): explicit, versioned, per purpose. Append-only: a withdrawal
    is a new WITHDRAWN row; the newest row for a purpose is the current state."""

    __tablename__ = "consent_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(32))  # care_link_access
    version: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))  # GRANTED or WITHDRAWN
    method: Mapped[str] = mapped_column(String(24))  # portal (the patient) or ...
    recorded_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    patient: Mapped[PatientProfile] = relationship(back_populates="consents")


@event.listens_for(ConsentRecord, "before_update")
def _consent_is_append_only(mapper, connection, target) -> None:
    raise ImmutableRecordError("consent records are append-only")


class CareLink(Base):
    """The doctor-patient relationship that gates every access to a patient (baseline §4.2).

    INVITED -> ACTIVE | DECLINED | CANCELLED | EXPIRED;  ACTIVE -> ENDED (doctor) | REVOKED (patient).
    Only ACTIVE grants access; anything else denies at once. The invitation token is stored hashed.
    """

    __tablename__ = "care_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    doctor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16))
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    patient: Mapped[PatientProfile] = relationship(back_populates="care_links")


class ClinicalReview(Base):
    """A doctor's review of a case (audit Slice 6): which review flags were acknowledged, the doctor's
    own interpretation and the next action. Append-only: a new review is a new row; the newest counts."""

    __tablename__ = "clinical_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    reviewer_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    acknowledged_flags: Mapped[list[str]] = mapped_column(JSON, default=list)
    interpretation: Mapped[str] = mapped_column(Text)
    next_action: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ClinicalDecision(Base):
    """A recorded decision about a case (audit Slice 6), with its rationale. Append-only.
    ``MANUAL_REVIEW``: the doctor reviewed the case without a usable AI result (it failed or was
    refused), which is what allows a patient report to be published in that case."""

    __tablename__ = "clinical_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)
    decided_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    kind: Mapped[str] = mapped_column(String(32))
    rationale: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PatientReport(Base):
    """The report a patient may read for a case (audit Slice 6): DRAFT until published. Its text is
    in ``ReportRevision`` rows (append-only, decision D-09); ``published_revision_id`` is the one the
    patient sees. A correction is a new revision, published again."""

    __tablename__ = "patient_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), unique=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16))  # DRAFT or PUBLISHED
    created_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_revision_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    revisions: Mapped[list["ReportRevision"]] = relationship(back_populates="report", cascade="all, delete-orphan",
                                                             order_by="ReportRevision.revision_no")


class ReportRevision(Base):
    __tablename__ = "report_revisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_report_id: Mapped[int] = mapped_column(ForeignKey("patient_reports.id", ondelete="CASCADE"), index=True)
    revision_no: Mapped[int] = mapped_column(Integer)
    body: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)  # required for a correction
    author_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    report: Mapped[PatientReport] = relationship(back_populates="revisions")


for _model, _what in ((ClinicalReview, "clinical reviews"), (ClinicalDecision, "clinical decisions"),
                      (ReportRevision, "report revisions")):
    def _refuse(mapper, connection, target, what=_what) -> None:
        raise ImmutableRecordError(f"{what} are append-only: add a new one instead")

    event.listen(_model, "before_update", _refuse)


# ── The patient's medical record (Phase 2): history, medicines and lab results ──────────────────────

class MedicalHistoryEntry(Base):
    """One item of a patient's medical history, entered by a doctor of the care team: a procedure
    (microwave ablation, RFA, TACE, resection, transplant...), a medicine the patient takes, a
    condition or an allergy. Not AI output: what a doctor recorded.

    An entry is never edited. A medicine is stopped by setting ``ended_on``; a wrong entry is removed
    by the doctor who recorded it, with a reason (``removed_at``), and stays in the database.
    """

    __tablename__ = "medical_history_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # procedure, medication, condition, allergy
    name: Mapped[str] = mapped_column(String(200))
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_on: Mapped[date | None] = mapped_column(Date, nullable=True)  # a procedure's date
    ended_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    recorded_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    ended_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    removed_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    removed_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)


class LabResult(Base):
    """One set of lab results from one day (liver panel, blood count, AFP...), entered by a doctor.

    ``results`` maps a test code of ``liversira_api.records.LAB_TESTS`` to its number, in that test's
    unit. Removed like a history entry (``removed_at``), never edited.
    """

    __tablename__ = "lab_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient_profiles.id", ondelete="CASCADE"), index=True)
    taken_on: Mapped[date] = mapped_column(Date)
    results: Mapped[dict[str, float]] = mapped_column(JSON)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    removed_by_user_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    removed_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)


class AnalysisJob(Base):
    """One case analysis run in the background (``POST /api/cases`` with ``Prefer: respond-async``).

    The upload waits in memory in the API process; this row only says how it went, for the app that
    polls ``GET /api/cases/jobs/{id}``: pending, then done (with the case it made) or failed (with the
    same status and message the synchronous request would have answered). No image, report or result
    is stored here. Kept one day after it finishes.
    """

    __tablename__ = "analysis_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)  # random, not guessable
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16))  # pending, done, failed
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), nullable=True)
    error_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_detail: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
