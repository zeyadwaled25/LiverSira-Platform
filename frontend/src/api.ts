// Typed client for the LiverSira AI API.

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
const TOKEN_KEY = "liversira.token";

export type Role = "DOCTOR" | "COORDINATOR" | "PATIENT" | "SYSTEM_ADMIN";

export interface User {
  id: number;
  email: string;
  full_name: string;
  created_at: string;
  role?: Role;
  account_status?: string;
  /** Only from /api/auth/me. The web app uses them to show screens; the server checks every request. */
  verification_status?: string;
  capabilities?: string[];
  features?: Record<string, boolean>;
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
}

export interface CasePage {
  items: CaseSummary[];
  total: number;
  limit: number;
  offset: number;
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
  cases_to_review: number;
  patient_cases: number;
  patients_linked: number;
  requests_waiting: number;
  verification_status: string;
  recent: CaseSummary[];
}

/** Where each account type starts. */
export function homeFor(role: Role | undefined): string {
  if (role === "SYSTEM_ADMIN") return "/admin";
  if (role === "PATIENT") return "/care";
  return "/dashboard";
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

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    /** A machine-readable reason some answers carry (for example "wrong_role"). */
    public code?: string,
    /** The account type the server named, with code "wrong_role". */
    public role?: Role,
  ) {
    super(message);
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  const message = (detail as { message?: unknown } | null)?.message;
  if (typeof message === "string") return message;
  if (Array.isArray(detail)) {
    // FastAPI validation errors: [{loc: [...], msg: "..."}]
    return detail
      .map((d: { loc?: (string | number)[]; msg?: string }) => {
        const field = d.loc?.filter((p) => p !== "body").join(".");
        const msg = (d.msg ?? "invalid").replace(/^Value error, /, "");
        return field ? `${field}: ${msg}` : msg;
      })
      .join("; ");
  }
  if (status === 0) return "Cannot reach the server. Is the API running?";
  return `Request failed (${status})`;
}

async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, errorMessage(0, null));
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    if (response.status === 401 && token) onUnauthorized();
    const detail = (body as { detail?: { code?: string; role?: Role } } | null)?.detail;
    const extra = detail && typeof detail === "object" && !Array.isArray(detail) ? detail : {};
    throw new ApiError(response.status, errorMessage(response.status, body), extra.code, extra.role);
  }
  return response;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await send(path, init);
  if (response.status === 204) return undefined as T;
  return (await response.json().catch(() => null)) as T;
}

function queryString(params: Record<string, string | number | boolean | undefined>): string {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => v !== undefined && v !== "" && query.set(k, String(v)));
  return query.toString();
}

export const api = {
  register: (email: string, full_name: string, password: string, role: "DOCTOR" | "PATIENT" = "DOCTOR") =>
    request<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password, role }),
    }),
  /** With a role, the server refuses an account of another type (403, code "wrong_role"). */
  login: (email: string, password: string, role?: Role) =>
    request<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(role ? { email, password, role } : { email, password }),
    }),
  dashboard: () => request<Dashboard>("/api/dashboard"),
  me: () => request<User>("/api/auth/me"),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),
  models: () => request<ModelInfo[]>("/api/models"),
  validateImage: (image: File) => {
    const form = new FormData();
    form.append("image", image);
    return request<ImageValidation>("/api/cases/validate", {
      method: "POST",
      body: form,
    });
  },
  /** The organ check and the de-identification are automatic on the server: nothing to tick. */
  createCase: (image: File, reportText: string, sameExam: boolean, patientId: number | null = null) => {
    const form = new FormData();
    form.append("image", image);
    if (reportText.trim()) form.append("report_text", reportText);
    form.append("same_exam", String(sameExam && reportText.trim().length > 0));
    if (patientId !== null) form.append("patient_id", String(patientId));
    return request<Case>("/api/cases", { method: "POST", body: form });
  },
  cases: (params: {
    flagged?: boolean;
    review?: "pending" | "done";
    days?: number;
    q?: string;
    limit?: number;
    offset?: number;
    patient_id?: number;
  }) => request<CasePage>(`/api/cases?${queryString(params)}`),
  getCase: (id: number) => request<Case>(`/api/cases/${id}`),
  caseImage: async (id: number) => (await send(`/api/cases/${id}/image`)).blob(),
  removeCase: (id: number) => request<void>(`/api/cases/${id}`, { method: "DELETE" }),
  doctorProfile: () => request<DoctorProfile>("/api/doctor/profile"),
  saveDoctorProfile: (profile: ProfileInput) =>
    request<DoctorProfile>("/api/doctor/profile", {
      method: "PUT",
      body: JSON.stringify(profile),
    }),
  submitDoctorProfile: () => request<DoctorProfile>("/api/doctor/profile/submit", { method: "POST" }),
  verificationQueue: (status = "PENDING") =>
    request<{ items: QueueItem[]; total: number }>(`/api/admin/verifications?${queryString({ status })}`),
  decideVerification: (userId: number, decision: "approve" | "reject" | "revoke", reason: string) =>
    request<DoctorProfile>(`/api/admin/verifications/${userId}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, reason }),
    }),
  accounts: (q = "") => request<{ items: Account[]; total: number }>(`/api/admin/users?${queryString({ q })}`),
  setAccountStatus: (userId: number, status: string, reason: string) =>
    request<Account>(`/api/admin/users/${userId}/status`, {
      method: "POST",
      body: JSON.stringify({ status, reason }),
    }),
  auditTrail: (action = "") =>
    request<{ items: AuditEvent[]; total: number }>(`/api/admin/audit?${queryString({ action, limit: 100 })}`),
  // Phase 2 (behind the server's phase2_registry flag; synthetic patients only).
  patients: () => request<Patient[]>("/api/patients"),
  addPatient: (patient: PatientInput) =>
    request<Invitation>("/api/patients", {
      method: "POST",
      body: JSON.stringify(patient),
    }),
  reinvite: (patientId: number) =>
    request<Invitation>(`/api/patients/${patientId}/invitation`, {
      method: "POST",
    }),
  linkPatient: (email: string) =>
    request<Patient>("/api/patients/link", { method: "POST", body: JSON.stringify({ email }) }),
  patient: (id: number) => request<Patient>(`/api/patients/${id}`),
  cancelInvitation: (linkId: number) => request<CareLink>(`/api/care-links/${linkId}/cancel`, { method: "POST" }),
  endCare: (linkId: number, reason: string) =>
    request<CareLink>(`/api/care-links/${linkId}/end`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  previewInvitation: (token: string) =>
    request<InvitationPreview>("/api/care/invitations/preview", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),
  claimInvitation: (body: {
    token: string;
    email: string;
    full_name: string;
    password: string;
    consent: boolean;
    consent_version: string;
  }) =>
    request<TokenResponse>("/api/care/invitations/claim", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  acceptInvitation: (token: string, consent_version: string) =>
    request<CareLink>("/api/care/invitations/accept", {
      method: "POST",
      body: JSON.stringify({ token, consent: true, consent_version }),
    }),
  declineInvitation: (token: string) =>
    request<void>("/api/care/invitations/decline", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),
  myCareLinks: () => request<MyCareLink[]>("/api/me/care-links"),
  revokeCareLink: (linkId: number, reason: string) =>
    request<CareLink>(`/api/me/care-links/${linkId}/revoke`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  myPatient: () => request<MyPatient>("/api/me/patient"),
  acceptCareLink: (linkId: number, consent_version: string) =>
    request<CareLink>(`/api/me/care-links/${linkId}/accept`, {
      method: "POST",
      body: JSON.stringify({ consent: true, consent_version }),
    }),
  declineCareLink: (linkId: number) => request<CareLink>(`/api/me/care-links/${linkId}/decline`, { method: "POST" }),
  myConsents: () => request<Consents>("/api/me/consents"),
  setConsent: (status: "GRANTED" | "WITHDRAWN", version: string) =>
    request<Consents>("/api/me/consents", {
      method: "POST",
      body: JSON.stringify({ status, version }),
    }),
  review: (caseId: number) => request<ReviewState>(`/api/cases/${caseId}/review`),
  addReview: (
    caseId: number,
    body: { acknowledged_flags: string[]; interpretation: string; next_action: NextAction },
  ) => request<ReviewState>(`/api/cases/${caseId}/reviews`, { method: "POST", body: JSON.stringify(body) }),
  addDecision: (caseId: number, kind: DecisionKind, rationale: string) =>
    request<ReviewState>(`/api/cases/${caseId}/decisions`, {
      method: "POST",
      body: JSON.stringify({ kind, rationale }),
    }),
  addReportRevision: (caseId: number, body: string, reason: string | null) =>
    request<ReviewState>(`/api/cases/${caseId}/patient-report/revisions`, {
      method: "POST",
      body: JSON.stringify({ body, reason }),
    }),
  publishReport: (caseId: number) =>
    request<ReviewState>(`/api/cases/${caseId}/patient-report/publish`, { method: "POST" }),
  myExaminations: () => request<Examination[]>("/api/me/examinations"),
  myExamination: (caseId: number) => request<Examination>(`/api/me/examinations/${caseId}`),
  exportMe: async () => (await send("/api/auth/me/export")).blob(),
  deleteMe: (password: string) =>
    request<void>("/api/auth/me", {
      method: "DELETE",
      body: JSON.stringify({ password }),
    }),
};
