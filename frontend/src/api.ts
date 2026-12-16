// Typed client for the LiverSira AI API.

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
const TOKEN_KEY = "liversira.token";

export * from "./apiTypes";
import type {
  AnalysisJob,
  AuthConfig,
  CareLink,
  Case,
  CasePage,
  Consents,
  Dashboard,
  DecisionKind,
  DoctorProfile,
  Examination,
  ImageValidation,
  Invitation,
  InvitationPreview,
  MyCareLink,
  MyPatient,
  ModelInfo,
  NextAction,
  Patient,
  PatientInput,
  ProfileInput,
  QueueItem,
  Account,
  AuditEvent,
  HistoryEntry,
  HistoryInput,
  ImagingComparison,
  LabComparison,
  LabResultSet,
  LabTest,
  PatientRecord,
  PatientSummary,
  Monitoring,
  ReviewState,
  Role,
  TokenResponse,
  User,
} from "./apiTypes";

/** Where each account type starts. */
export function homeFor(role: Role | undefined): string {
  if (role === "SYSTEM_ADMIN") return "/admin";
  if (role === "PATIENT") return "/care";
  return "/dashboard";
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

/** The token: kept in localStorage with "Remember me" (it outlives the browser), else in
 * sessionStorage (closing the tab signs out). */
export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY) ?? localStorage.getItem(TOKEN_KEY),
  /** Whether the current token is a remembered one. */
  remembered: () => localStorage.getItem(TOKEN_KEY) !== null,
  set: (token: string, remember = true) => {
    tokenStore.clear();
    (remember ? localStorage : sessionStorage).setItem(TOKEN_KEY, token);
  },
  clear: () => {
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
  },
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
    // Only a refused token signs out (its 401 says WWW-Authenticate: Bearer), not a mistyped password.
    if (response.status === 401 && token && response.headers.get("WWW-Authenticate")) onUnauthorized();
    const detail = (body as { detail?: { code?: string; role?: Role } } | null)?.detail;
    const extra = detail && typeof detail === "object" && !Array.isArray(detail) ? detail : {};
    throw new ApiError(response.status, errorMessage(response.status, body), extra.code, extra.role);
  }
  return response;
}

async function load<T>(path: string, init: RequestInit): Promise<T> {
  const response = await send(path, init);
  if (response.status === 204) return undefined as T;
  return (await response.json().catch(() => null)) as T;
}

/** GET requests on their way, by account and path. Two screens that ask for the same thing at the same
 * time (or React running an effect twice) share one request. Only while it is on its way: nothing is
 * kept once it has answered, so the next look always asks the server. */
const inFlight = new Map<string, Promise<unknown>>();

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  // Changes (POST, PUT, DELETE) are never shared, and neither is a request its caller may cancel.
  const shareable = (init.method ?? "GET").toUpperCase() === "GET" && !init.body && !init.signal;
  if (!shareable) return load<T>(path, init);
  const key = `${tokenStore.get() ?? ""} ${path}`;
  let pending = inFlight.get(key);
  if (!pending) {
    pending = load<unknown>(path, init).finally(() => inFlight.delete(key));
    inFlight.set(key, pending);
  }
  // Each caller gets its own copy, so one screen changing its data cannot change another's.
  return structuredClone(await pending) as T;
}

function queryString(params: Record<string, string | number | boolean | undefined>): string {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => v !== undefined && v !== "" && query.set(k, String(v)));
  return query.toString();
}

/** The address that starts a Google sign-in in the browser (see googleSignIn.ts). */
export function googleStartUrl(params: {
  role: "DOCTOR" | "PATIENT";
  remember: boolean;
  returnTo: string;
  challenge: string;
}): string {
  const query = queryString({
    role: params.role,
    remember: params.remember,
    return_to: params.returnTo,
    challenge: params.challenge,
  });
  return `${BASE}/api/auth/google/start?${query}`;
}

/** Waits between two looks at a background analysis (a case takes a few seconds): about half a second at
 * first, then every second. Each look is a small GET (a few ms on the server). */
export const POLL_MS = [300, 500, 500, 750, 750, 1000];

function pause(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException("Aborted", "AbortError"));
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    });
  });
}

/** Poll a background analysis until it ends: the new case's id, or the error the upload would have had. */
async function waitForAnalysis(job: AnalysisJob, signal?: AbortSignal): Promise<{ id: number }> {
  for (let i = 0; job.status === "pending"; i++) {
    await pause(POLL_MS[Math.min(i, POLL_MS.length - 1)], signal);
    job = await request<AnalysisJob>(`/api/cases/jobs/${job.id}`, { signal });
  }
  if (job.status === "failed" || job.case_id === null)
    throw new ApiError(job.error_status ?? 500, job.error_detail ?? errorMessage(job.error_status ?? 500, null));
  return { id: job.case_id };
}

/** True when the API is on another origin than the web app (VITE_API_URL). */
export const apiElsewhere = BASE !== "";

export const api = {
  register: (
    email: string,
    full_name: string,
    password: string,
    role: "DOCTOR" | "PATIENT" = "DOCTOR",
    remember = false,
  ) =>
    request<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password, role, remember }),
    }),
  /** With a role, the server refuses an account of another type (403, code "wrong_role"). */
  login: (email: string, password: string, role?: Role, remember = false) =>
    request<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(role ? { email, password, role, remember } : { email, password, remember }),
    }),
  authConfig: () => request<AuthConfig>("/api/auth/config"),
  /** Trade the ticket a Google sign-in came back with for a token. */
  googleExchange: (ticket: string, verifier: string) =>
    request<TokenResponse>("/api/auth/google/exchange", {
      method: "POST",
      body: JSON.stringify({ ticket, verifier }),
    }),
  /** Change the password, or set the first one of a Google account. Other sessions end. */
  changePassword: (currentPassword: string | null, newPassword: string, remember: boolean) =>
    request<TokenResponse>("/api/auth/password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword, remember }),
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
  /** Upload a case. The server checks it at once, then analyses it in the background (202 and a job,
   * polled here); an older server answers with the case itself (201). Resolves with the case's id. */
  createCase: async (
    image: File,
    reportText: string,
    sameExam: boolean,
    patientId: number | null = null,
    signal?: AbortSignal,
  ): Promise<{ id: number }> => {
    const form = new FormData();
    form.append("image", image);
    if (reportText.trim()) form.append("report_text", reportText);
    form.append("same_exam", String(sameExam && reportText.trim().length > 0));
    if (patientId !== null) form.append("patient_id", String(patientId));
    const response = await send("/api/cases", {
      method: "POST",
      body: form,
      headers: { Prefer: "respond-async" },
      signal,
    });
    const body = (await response.json()) as Case | AnalysisJob;
    if (response.status !== 202) return body as Case;
    return waitForAnalysis(body as AnalysisJob, signal);
  },
  cases: (
    params: {
      flagged?: boolean;
      review?: "pending" | "done";
      sort?: "newest" | "priority";
      days?: number;
      q?: string;
      limit?: number;
      offset?: number;
      patient_id?: number;
    },
    signal?: AbortSignal,
  ) => request<CasePage>(`/api/cases?${queryString(params)}`, { signal }),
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
  monitoring: (days: number | null = null) =>
    request<Monitoring>(`/api/admin/monitoring?${queryString({ days: days ?? undefined })}`),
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
  // The patient's whole record (Phase 2).
  labTests: () => request<LabTest[]>("/api/lab-tests"),
  patientRecord: (patientId: number) => request<PatientRecord>(`/api/patients/${patientId}/record`),
  patientSummary: (patientId: number) => request<PatientSummary>(`/api/patients/${patientId}/summary`),
  addHistory: (patientId: number, entry: HistoryInput) =>
    request<HistoryEntry>(`/api/patients/${patientId}/history`, { method: "POST", body: JSON.stringify(entry) }),
  stopHistory: (patientId: number, entryId: number, ended_on: string) =>
    request<HistoryEntry>(`/api/patients/${patientId}/history/${entryId}/stop`, {
      method: "POST",
      body: JSON.stringify({ ended_on }),
    }),
  removeHistory: (patientId: number, entryId: number, reason: string) =>
    request<void>(`/api/patients/${patientId}/history/${entryId}/remove`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  addLabs: (patientId: number, body: { taken_on: string; results: Record<string, number>; note?: string | null }) =>
    request<LabResultSet>(`/api/patients/${patientId}/labs`, { method: "POST", body: JSON.stringify(body) }),
  removeLabs: (patientId: number, labId: number, reason: string) =>
    request<void>(`/api/patients/${patientId}/labs/${labId}/remove`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  compareLabs: (patientId: number, previous?: number, current?: number) =>
    request<LabComparison>(`/api/patients/${patientId}/compare/labs?${queryString({ previous, current })}`),
  compareImaging: (patientId: number, previous?: number, current?: number) =>
    request<ImagingComparison>(`/api/patients/${patientId}/compare/imaging?${queryString({ previous, current })}`),
  exportMe: async () => (await send("/api/auth/me/export")).blob(),
  /** The password, or for an account with none (made with Google) its e-mail typed again. */
  deleteMe: (confirmation: { password: string } | { confirm_email: string }) =>
    request<void>("/api/auth/me", {
      method: "DELETE",
      body: JSON.stringify(confirmation),
    }),
};
