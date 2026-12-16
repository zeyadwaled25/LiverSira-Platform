"""Request and response bodies of the API."""

from datetime import datetime
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, field_validator

from liversira_api.security import MAX_PASSWORD_BYTES


def check_new_password(value: str) -> str:
    """The rule for every new password: 8 characters or more, a letter and a digit, at most 72 bytes."""
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError(f"password is longer than {MAX_PASSWORD_BYTES} bytes")
    if not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
        raise ValueError("password needs at least one letter and one digit")
    return value


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    full_name: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=8, description="At least 8 characters, with a letter and a digit")
    role: Literal["DOCTOR", "PATIENT"] = Field(
        default="DOCTOR", description="DOCTOR (default) or PATIENT. A patient account can be linked to doctors "
                                      "later; SYSTEM_ADMIN is never self-registered")
    remember: bool = Field(default=False, description="Remember me on this device: the token lasts "
                                                      "LIVERSIRA_REMEMBER_DAYS days instead of LIVERSIRA_TOKEN_MINUTES")

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("full name is empty")
        return value

    @field_validator("password")
    @classmethod
    def strong_enough(cls, value: str) -> str:
        return check_new_password(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(..., min_length=1)
    role: Literal["DOCTOR", "PATIENT", "SYSTEM_ADMIN"] | None = Field(
        default=None, description="The account type chosen on the sign-in screen. When given, an account of "
                                  "another type is refused (403, code wrong_role) so each type has its own door")
    remember: bool = Field(default=False, description="Remember me on this device: the token lasts "
                                                      "LIVERSIRA_REMEMBER_DAYS days instead of LIVERSIRA_TOKEN_MINUTES")


class DeleteAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: str | None = Field(default=None, description="The account's password, asked again")
    confirm_email: str | None = Field(default=None, max_length=320,
                                      description="An account with no password (made with Google) types its "
                                                  "e-mail instead")


class PasswordChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: str | None = Field(default=None, description="Required when the account has a password")
    new_password: str = Field(..., min_length=8, description="At least 8 characters, with a letter and a digit")
    remember: bool = Field(default=False, description="Whether the new token is a remembered one")

    @field_validator("new_password")
    @classmethod
    def strong_enough(cls, value: str) -> str:
        return check_new_password(value)


class GoogleExchangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket: str = Field(..., min_length=1, max_length=2048, description="The ticket the sign-in came back with")
    verifier: str = Field(..., min_length=43, max_length=128,
                          description="The PKCE verifier whose S256 challenge started the sign-in")


class AuthConfigOut(BaseModel):
    google: bool = Field(..., description="Google sign-in is set up on this server")
    registration_open: bool
    patient_signup: bool = Field(..., description="Patients may create accounts")
    remember_days: int = Field(..., description="How long a remembered sign-in lasts (0: no remember me)")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    created_at: datetime
    role: str = Field(default="DOCTOR", validation_alias=AliasChoices("primary_role", "role"),
                      description="DOCTOR, COORDINATOR, PATIENT or SYSTEM_ADMIN (read from the database)")
    account_status: str = "ACTIVE"
    has_password: bool = Field(default=True, description="False for an account made with Google that never "
                                                         "set a password")
    google_linked: bool = Field(default=False, description="A Google account signs in to this account")


class MeOut(UserOut):
    verification_status: str = Field(default="NOT_SUBMITTED", description="Doctors: the verification status")
    capabilities: list[str] = Field(default_factory=list, description="What this account may do (UX only)")
    features: dict[str, bool] = Field(default_factory=dict, description="This server's feature flags")


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(..., description="Seconds until the token expires")
    user: UserOut


class ReportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, description="The radiology report text (plain text)")
    patient_label: str | None = Field(default=None, max_length=120, description="Optional label, e.g. 'Case 12'")

    @field_validator("text")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("report text is empty")
        return value


class PredictionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: Literal["image", "report"]
    patient_label: str | None
    status: str
    summary: str
    score: float | None
    needs_review: bool
    input_name: str | None
    created_at: datetime


class PredictionOut(PredictionSummary):
    input_text: str | None
    result: dict[str, Any]


class PredictionPage(BaseModel):
    items: list[PredictionSummary]
    total: int
    limit: int
    offset: int


class ModelInfo(BaseModel):
    name: str
    task: str
    input: str
    loaded: bool
    available: bool
    detail: str | None = None
    kind: str | None = Field(default=None, description="cv or nlp")
    version: str | None = Field(default=None, description="The model version, from the AI package's frozen files")
    version_label: str | None = None
    release: str | None = Field(default=None, description="The NLP release (1.0.0), for the report model")
    validation_status: str | None = Field(default=None, description="RESEARCH_ONLY for every model today")


class ErrorOut(BaseModel):
    detail: Any


class CaseFlag(BaseModel):
    code: str = Field(..., description="Pipeline flag code, or report_no_lesion_image_lesion for the image-report check")
    field: Literal["lesion_mentioned", "lesion_count", "report", "image"]
    field_name: str
    message: str
    pipeline_code: str | None = None


class CaseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    image_name: str
    image_status: str
    image_label: str | None
    report_status: str | None = Field(..., description="ok, unavailable, or null when no report was added")
    same_exam: bool
    flag_count: int
    flag_fields: list[str]
    expires_at: datetime | None = Field(default=None, description="When the demo retention deletes the case")
    case_type: str = "research"
    review_state: str = "NOT_STARTED"
    patient_id: int | None = None
    doctor_user_id: int = Field(..., description="The doctor who filed the case")
    doctor_name: str | None = None
    review_priority: int | None = Field(default=None, description="Review order: 1 critical flag, 2 review flag, "
                                        "3 a count above 0 from C3 with no flag; null: nothing to check first")


class InferenceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: Literal["cv", "nlp"]
    status: str = Field(..., description="succeeded, rejected_input, failed, not_ready or abstained")
    model_version: str | None
    provenance_completeness: str = Field(..., description="complete, partial or legacy_partial")
    created_at: datetime


class InferenceOut(InferenceSummary):
    """The full, immutable inference record: the AI output and what it can be traced to."""

    model_name: str | None
    artifact_checksums: dict[str, Any] | None
    preprocessing_version: str | None
    calibration_version: str | None
    pipeline_versions: dict[str, Any] | None
    upstream_preprocessing: dict[str, Any] | None
    input_sha256: str | None
    input_validation: dict[str, Any] | None
    runtime: dict[str, Any] | None
    ai_repo_commit: str | None
    correlation_id: str | None
    output: dict[str, Any] | None


class CaseOut(BaseModel):
    id: int
    created_at: datetime
    same_exam: bool
    compared: bool = Field(..., description="True when the image and report results were cross-checked")
    image: dict[str, Any] = Field(..., description="label, message, note, model_details and the model's output")
    report: dict[str, Any] | None = Field(..., description="null when no report was added")
    flags: list[CaseFlag]
    notes: dict[str, str]
    liver_confirmed: bool | None = Field(default=None, description="null on cases saved before it was required")
    visibility_state: str = "PRIVATE"
    case_type: str = "research"
    review_state: str = "NOT_STARTED"
    data_attestation: str | None = Field(default=None, description="What the uploader confirmed about the data")
    deidentification: dict[str, Any] | None = Field(
        default=None, description="What was removed from the report automatically (null on older cases). "
                                  "image_burned_in_text is always not_checked: text printed on the image stays")
    same_exam_basis: dict[str, Any] | None = Field(
        default=None, description="What same_exam rests on: the uploader's statement, never verified by the system")
    expires_at: datetime | None = Field(default=None, description="When the demo retention deletes the case")
    inferences: list[InferenceSummary] = Field(default_factory=list,
                                               description="The immutable AI inference records of this case")
    patient_id: int | None = Field(default=None, description="Phase 2: the patient's case; null for research cases")
    doctor_user_id: int = Field(..., description="The doctor who filed the case. Another doctor linked to the "
                                                 "patient may read it, but only this one reviews, changes or deletes it")
    doctor_name: str | None = None


class CasePage(BaseModel):
    items: list[CaseSummary]
    total: int
    limit: int
    offset: int
    # The position after the last item: pass it as ``cursor`` for the next page; null on the last page.
    next_cursor: str | None = None
