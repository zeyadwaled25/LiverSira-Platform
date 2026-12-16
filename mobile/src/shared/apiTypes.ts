// Copied from frontend/src by mobile/scripts/sync-shared.mjs. Do not edit: change the web file and run
// `npm run sync-shared`.

// The API's request and response shapes. Shared with the mobile app
// (mobile/scripts/sync-shared.mjs copies this file): types only.

export type Role = "DOCTOR" | "COORDINATOR" | "PATIENT" | "SYSTEM_ADMIN";

export interface User {
  id: number;
  email: string;
  full_name: string;
  created_at: string;
  role?: Role;
  account_status?: string;
  /** False for an account made with Google that never set a password. */
  has_password?: boolean;
  /** A Google account signs in to this account. */
  google_linked?: boolean;
  /** Only from /api/auth/me. The web app uses them to show screens; the server checks every request. */
  verification_status?: string;
  capabilities?: string[];
  features?: Record<string, boolean>;
}

/** What the sign-in screens may offer on this server (GET /api/auth/config). */
export interface AuthConfig {
  google: boolean;
  registration_open: boolean;
  patient_signup: boolean;
  remember_days: number;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface ImageResult {
  status: "ok" | "rejected";
  decision: "HCC" | "Hemangioma" | null;
  p_hcc: number | null;
  threshold: number;
  colored_fraction: number;
  warning: string | null;
  note: string;
  explanation: string[];
  caveats: string[];
  model: string;
}

export interface FieldResult {
  field: "presence" | "count" | "segments" | "attenuation" | "diameter_cm";
  status: "extracted" | "abstained" | "not_ready";
  system?: string | null;
  source?: string | null;
  value?: string | number | boolean | number[] | null;
  score?: number | null;
  reason?: string | null;
}

export interface EvidenceSpan {
  target_field: string;
  text: string;
  start: number;
  end: number;
  original_start: number | null;
  original_end: number | null;
}

export interface ReviewFlag {
  code: string;
  detail: string;
  severity: "critical" | "review" | "info";
}

export interface ReportResult {
  status: "ok";
  liver_text: string;
  liver_described: boolean | null;
  has_lesion: boolean;
  presence_score: number | null;
  lesion_count: string | null;
  count_reason: string | null;
  count_source: string | null;
  fields: FieldResult[];
  evidence_spans: EvidenceSpan[];
  review_flags: ReviewFlag[];
  needs_review: boolean;
  lesion_statement?: { stated: boolean | null; reason: string | null };
  explanation: string[];
  caveats: string[];
  model: string;
}

export interface Quote {
  text: string;
  start: number | null;
  end: number | null;
}

export interface LesionMentioned {
  state: "stated_absent" | "unclear" | "not_mentioned" | "inferred";
  value: string;
  quote: Quote | null;
  source: string;
  detail?: string;
}

export interface LesionCount {
  state: "value" | "estimated" | "not_stated" | "not_shown";
  value: string | null;
  quote: Quote | null;
  label: string;
  detail?: string;
}

export type CaseField = "lesion_mentioned" | "lesion_count" | "report" | "image";

export interface CaseFlag {
  code: string;
  field: CaseField;
  field_name: string;
  message: string;
  pipeline_code: string | null;
}

export interface CaseImage {
  status: "ok" | "rejected";
  label: "HCC-like" | "hemangioma-like" | null;
  message: string;
  note: string | null;
  model_details: string;
  input_name: string | null;
  result: ImageResult;
}

export type CaseReport =
  | {
      status: "ok";
      text: string;
      fields_shown: boolean;
      lesion_mentioned: LesionMentioned | null;
      lesion_count: LesionCount | null;
      pipeline_flags: ReviewFlag[];
      model_details: string;
      result: ReportResult;
    }
  | { status: "unavailable"; text: string; detail: string };

export interface InferenceSummary {
  id: string;
  kind: "cv" | "nlp";
  status: "succeeded" | "rejected_input" | "failed" | "not_ready" | "abstained";
  model_version: string | null;
  provenance_completeness: "complete" | "partial" | "legacy_partial";
  created_at: string;
}

export interface Case {
  id: number;
  created_at: string;
  same_exam: boolean;
  compared: boolean;
  image: CaseImage;
  report: CaseReport | null;
  flags: CaseFlag[];
  notes: Partial<Record<CaseField, string>>;
  liver_confirmed?: boolean | null;
  data_attestation?: string | null;
  /** What the server removed from the report automatically (null on older cases). */
  deidentification?: {
    version: string;
    removed: Record<string, number>;
    image_metadata_stripped: boolean;
    image_burned_in_text?: "not_checked";
  } | null;
  /** What "same examination" rests on: the uploader's statement; the system never verifies it. */
  same_exam_basis?: { same_exam: boolean; source: "uploader_statement"; verified_by_system: false } | null;
  visibility_state?: string;
  case_type?: string;
  review_state?: string;
  inferences?: InferenceSummary[];
  /** Phase 2: the patient this examination is for (null for a private research case). */
  patient_id?: number | null;
  doctor_user_id?: number;
  doctor_name?: string | null;
}

export type CheckId = "file" | "resolution" | "colour" | "sharpness" | "exposure" | "layout" | "liver";

export interface ImageCheck {
  id: CheckId;
  status: "pass" | "warn" | "fail" | "manual";
  heuristic: boolean;
  value: number | null;
  message: string;
}

export interface ImageValidation {
  ok: boolean;
  checks: ImageCheck[];
  width: number | null;
  height: number | null;
  format: string | null;
}

export interface CaseSummary {
  id: number;
  created_at: string;
  image_name: string;
  image_status: "ok" | "rejected";
  image_label: string | null;
  report_status: "ok" | "unavailable" | null;
  same_exam: boolean;
  flag_count: number;
  flag_fields: string[];
  expires_at?: string | null;
  review_state?: string;
  case_type?: string;
  patient_id?: number | null;
  /** The doctor who filed the case; other doctors linked to the patient may only read it. */
  doctor_user_id?: number;
  doctor_name?: string | null;
  /** The review order: 1 critical flag, 2 review flag, 3 a count above 0 the model (C3) estimated with no
   * flag; null when nothing needs checking first. */
  review_priority?: 1 | 2 | 3 | null;
}

export interface CasePage {
  items: CaseSummary[];
  total: number;
  limit: number;
  offset: number;
  /** Pass as `cursor` for the next page (newer servers); null on the last page. */
  next_cursor?: string | null;
}

export interface ModelInfo {
  name: string;
  task: string;
  input: string;
  loaded: boolean;
  available: boolean;
  detail: string | null;
  kind?: "cv" | "nlp" | null;
  version?: string | null;
  version_label?: string | null;
  release?: string | null;
  validation_status?: string | null;
}

export interface DoctorProfile {
  user_id: number;
  license_number: string | null;
  license_authority: string | null;
  specialty: string | null;
  institution: string | null;
  country: string | null;
  verification_status: "NOT_SUBMITTED" | "PENDING" | "APPROVED" | "REJECTED" | "REVOKED";
  submitted_at: string | null;
  decided_at: string | null;
  history: {
    from_status: string;
    to_status: string;
    event: string;
    actor_user_id: number | null;
    reason: string | null;
    created_at: string;
  }[];
}

export interface ProfileInput {
  license_number: string;
  license_authority: string;
  specialty: string;
  institution?: string | null;
}

export interface QueueItem extends DoctorProfile {
  full_name: string;
  email: string;
}

export interface Account {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  account_status: string;
  verification_status: string;
  created_at: string;
  last_login_at: string | null;
}

export interface AuditEvent {
  id: number;
  occurred_at: string;
  actor_user_id: number | null;
  actor_role: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  outcome: string;
  correlation_id: string | null;
  details: Record<string, unknown> | null;
}

export type CareLinkStatus = "INVITED" | "ACTIVE" | "DECLINED" | "CANCELLED" | "EXPIRED" | "ENDED" | "REVOKED";

export interface CareLink {
  id: number;
  status: CareLinkStatus;
  created_at: string;
  invite_expires_at: string | null;
  accepted_at: string | null;
  ended_at: string | null;
  end_reason: string | null;
}

export interface Patient {
  id: number;
  public_ref: string;
  display_name: string;
  birth_year: number | null;
  sex: string | null;
  synthetic: boolean;
  has_account: boolean;
  consent: "GRANTED" | "WITHDRAWN" | null;
  access: boolean;
  link: CareLink;
}

export interface PatientInput {
  display_name: string;
  birth_year?: number | null;
  sex?: "female" | "male" | "other" | null;
  synthetic: true;
}

export interface Invitation {
  patient: Patient;
  invite_token: string;
  invite_expires_at: string;
}

export interface InvitationPreview {
  doctor_name: string;
  patient_display_name: string;
  invite_expires_at: string;
  consent_version: string;
}

export interface MyCareLink extends CareLink {
  doctor_name: string;
  doctor_specialty?: string | null;
  doctor_institution?: string | null;
  doctor_verified?: boolean;
}

export interface MyPatient {
  public_ref: string;
  display_name: string;
  birth_year: number | null;
  sex: string | null;
}

export interface Dashboard {
  cases_total: number;
  cases_this_week: number;
  cases_flagged: number;
  cases_critical?: number;
  cases_to_review: number;
  patient_cases: number;
  patients_linked: number;
  requests_waiting: number;
  verification_status: string;
  recent: CaseSummary[];
  review_first?: CaseSummary[];
}

export interface Consents {
  current: Record<string, "GRANTED" | "WITHDRAWN" | null>;
  history: {
    purpose: string;
    version: string;
    status: string;
    method: string;
    created_at: string;
  }[];
  version: string;
}

export type NextAction = "none" | "follow_up" | "further_imaging" | "refer" | "discuss";
export type DecisionKind = "MANUAL_REVIEW" | "NO_FURTHER_ACTION" | "FOLLOW_UP" | "REFER";

export interface ReviewState {
  case_id: number;
  review_state: string;
  flag_codes: string[];
  reviews: {
    id: number;
    reviewer_user_id: number | null;
    acknowledged_flags: string[];
    interpretation: string;
    next_action: NextAction;
    created_at: string;
  }[];
  decisions: {
    id: number;
    decided_by_user_id: number | null;
    kind: DecisionKind;
    rationale: string;
    created_at: string;
  }[];
  patient_report: {
    status: "DRAFT" | "PUBLISHED";
    published_at: string | null;
    published_revision_no: number | null;
    revisions: { id: number; revision_no: number; body: string; reason: string | null; created_at: string }[];
  } | null;
  publish_blockers: string[];
}

/** What a patient sees of an examination: never the AI output. */
export interface Examination {
  id: number;
  examined_at: string;
  status: "IN_PROGRESS" | "REPORT_AVAILABLE";
  doctor_name: string;
  report: { body: string; published_at: string; revision_no: number; corrected: boolean } | null;
}

// ── The patient's whole record (Phase 2): history, medicines, labs, comparisons, summary ──

export type HistoryKind = "procedure" | "medication" | "condition" | "allergy";

export interface HistoryEntry {
  id: number;
  kind: HistoryKind;
  name: string;
  detail: string | null;
  started_on: string | null;
  ended_on: string | null;
  /** A medicine still taken, a condition not ended. */
  active: boolean;
  created_at: string;
  recorded_by_name: string | null;
  recorded_by_me: boolean;
}

export interface HistoryInput {
  kind: HistoryKind;
  name: string;
  detail?: string | null;
  started_on?: string | null;
  ended_on?: string | null;
}

export interface LabTest {
  code: string;
  name: string;
  unit: string;
  low: number | null;
  high: number | null;
  group: "liver" | "blood" | "kidney" | "tumour";
}

export interface LabResultSet {
  id: number;
  taken_on: string;
  /** Test code to value, in the test's unit. */
  results: Record<string, number>;
  note: string | null;
  created_at: string;
  recorded_by_name: string | null;
  recorded_by_me: boolean;
}

export type LabTrend = "improved" | "worsened" | "stable" | "changed" | "new" | "missing";

export interface LabRow {
  code: string;
  name: string;
  unit: string;
  low: number | null;
  high: number | null;
  previous: number | null;
  current: number | null;
  previous_status: "low" | "normal" | "high" | null;
  current_status: "low" | "normal" | "high" | null;
  delta: number | null;
  delta_percent: number | null;
  trend: LabTrend | null;
}

export interface TimelineItem {
  on: string;
  kind: "examination" | "procedure" | "medication_start" | "medication_stop" | "condition" | "allergy" | "labs";
  title: string;
  ref_id: number;
}

export interface PatientRecord {
  patient_id: number;
  /** False on an older consent: only what this doctor recorded is shown. */
  shared_history: boolean;
  history: HistoryEntry[];
  labs: LabResultSet[];
  timeline: TimelineItem[];
}

export interface LabComparison {
  previous: LabResultSet | null;
  current: LabResultSet | null;
  rows: LabRow[];
}

export interface CaseBrief {
  id: number;
  created_at: string;
  image_name: string;
  image_status: "ok" | "rejected";
  image_label: string | null;
  report_status: "ok" | "unavailable" | null;
  lesion_mentioned: string | null;
  lesion_count: string | null;
  flag_count: number;
  flag_fields: string[];
  review_state: string;
  interpretation: string | null;
  next_action: NextAction | null;
  reviewed_at: string | null;
  doctor_name: string | null;
  filed_by_me: boolean;
}

export interface ImagingRow {
  field: "image_status" | "image_label" | "report_status" | "lesion_mentioned" | "lesion_count" | "flag_count" | "next_action";
  previous: string | number | null;
  current: string | number | null;
  changed: boolean;
}

export interface ImagingComparison {
  previous: CaseBrief | null;
  current: CaseBrief | null;
  rows: ImagingRow[];
  examinations: CaseBrief[];
}

export interface AttentionPoint {
  code:
    | "no_imaging"
    | "latest_flags"
    | "unreviewed"
    | "image_label_changed"
    | "lesion_count_changed"
    | "no_labs"
    | "labs_outdated"
    | "lab_worsened"
    | "labs_worsened"
    | "afp_high";
  [key: string]: string | number | string[] | null | undefined;
}

export interface PatientSummary {
  patient_id: number;
  public_ref: string;
  display_name: string;
  age: number | null;
  sex: string | null;
  generated_at: string;
  shared_history: boolean;
  examinations: number;
  latest_examination: CaseBrief | null;
  previous_examination: CaseBrief | null;
  imaging_changes: ImagingRow[];
  labs_count: number;
  latest_labs: LabResultSet | null;
  abnormal: {
    code: string;
    name: string;
    unit: string;
    value: number;
    status: "low" | "high";
    low: number | null;
    high: number | null;
  }[];
  lab_changes: LabRow[];
  medications: HistoryEntry[];
  past_medications: HistoryEntry[];
  procedures: HistoryEntry[];
  conditions: HistoryEntry[];
  allergies: HistoryEntry[];
  attention: AttentionPoint[];
}

/** A case analysed in the background: POST /api/cases with Prefer: respond-async, then
 * GET /api/cases/jobs/{id} until it is done (with the case) or failed (with the request's error). */
export interface AnalysisJob {
  id: string;
  status: "pending" | "done" | "failed";
  case_id: number | null;
  error_status: number | null;
  error_detail: string | null;
  created_at: string;
  finished_at: string | null;
}

/** GET /api/admin/monitoring: counts and rates only, never a report, image, case or patient. */
export interface MonitoringMeasure {
  measure: string;
  count: number;
  rate: number | null;
  baseline_count: number | null;
  baseline_rate: number | null;
  watch: boolean;
  must_be_zero: boolean;
}

export interface Monitoring {
  generated_at: string;
  days: number | null;
  nlp: {
    reports: number;
    failed: number;
    measures: MonitoringMeasure[];
    versions: Record<string, number>;
    model_versions: Record<string, number>;
    baseline: { reports: number; source: string; note: string; versions: Record<string, number> } | null;
  };
  liver_filter: {
    reports: number;
    measured: number;
    not_measured: number;
    empty_output: number;
    dropped_any: number;
    dropped_lesion_sentence: number;
    kept_share_median: number | null;
    kept_share_under_half: number;
  };
  cv: {
    images: number;
    statuses: Record<string, number>;
    decisions: Record<string, number>;
    versions: Record<string, number>;
  };
  review_order: Record<"critical" | "review" | "c3_count" | "none", number>;
  /** Response times per route template in this server process; null when timing is off. */
  latency?: {
    since: string;
    window: number;
    routes: RouteLatency[];
  } | null;
}

export interface RouteLatency {
  route: string;
  count: number;
  window: number;
  errors: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  max_ms: number;
}
