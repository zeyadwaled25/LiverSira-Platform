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
  visibility_state?: string;
  case_type?: string;
  review_state?: string;
  inferences?: InferenceSummary[];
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

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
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
    throw new ApiError(response.status, errorMessage(response.status, body));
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
  register: (email: string, full_name: string, password: string) =>
    request<TokenResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password }),
    }),
  login: (email: string, password: string) =>
    request<TokenResponse>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: () => request<User>("/api/auth/me"),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),
  models: () => request<ModelInfo[]>("/api/models"),
  validateImage: (image: File) => {
    const form = new FormData();
    form.append("image", image);
    return request<ImageValidation>("/api/cases/validate", { method: "POST", body: form });
  },
  createCase: (image: File, reportText: string, sameExam: boolean, liverConfirmed = true, deidentified = true) => {
    const form = new FormData();
    form.append("image", image);
    if (reportText.trim()) form.append("report_text", reportText);
    form.append("same_exam", String(sameExam && reportText.trim().length > 0));
    // The server refuses a case without it (no model checks the organ); the button needs the tick.
    form.append("liver_confirmed", String(liverConfirmed));
    // MVP-1: synthetic or de-identified data only; the server records this and refuses a case without it.
    form.append("deidentified_confirmed", String(deidentified));
    return request<Case>("/api/cases", { method: "POST", body: form });
  },
  cases: (params: { flagged?: boolean; q?: string; limit?: number; offset?: number }) =>
    request<CasePage>(`/api/cases?${queryString(params)}`),
  getCase: (id: number) => request<Case>(`/api/cases/${id}`),
  caseImage: async (id: number) => (await send(`/api/cases/${id}/image`)).blob(),
  removeCase: (id: number) => request<void>(`/api/cases/${id}`, { method: "DELETE" }),
  exportMe: async () => (await send("/api/auth/me/export")).blob(),
  deleteMe: (password: string) =>
    request<void>("/api/auth/me", { method: "DELETE", body: JSON.stringify({ password }) }),
};
