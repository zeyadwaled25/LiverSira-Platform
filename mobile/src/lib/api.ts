// Typed client for the LiverSira API: the same calls as the web app (frontend/src/api.ts), with the
// token kept in the phone's secure store and images sent from the camera or the photo library.
import { File as FsFile, Paths } from "expo-file-system";
import { Platform } from "react-native";
import type {
  AuthConfig,
  CareLink,
  Case,
  CasePage,
  Consents,
  Dashboard,
  DecisionKind,
  DoctorProfile,
  Examination,
  HistoryEntry,
  HistoryInput,
  ImageValidation,
  ImagingComparison,
  LabComparison,
  LabResultSet,
  LabTest,
  PatientRecord,
  PatientSummary,
  Invitation,
  MyCareLink,
  MyPatient,
  NextAction,
  Patient,
  PatientInput,
  ProfileInput,
  ReviewState,
  Role,
  TokenResponse,
  User,
} from "../shared/apiTypes";
import { API_URL } from "./config";
import { storage, TOKEN_KEY } from "./storage";

export * from "../shared/apiTypes";

/** An image picked from the camera or the library, ready to upload. */
export interface PickedImage {
  uri: string;
  name: string;
  type: "image/jpeg" | "image/png";
  size?: number;
  width?: number;
  height?: number;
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

// The token is read from the secure store once at start-up and kept in memory. Without "Remember me"
// it stays in memory only, so closing the app signs out.
let token: string | null = null;
export const tokenStore = {
  get: () => token,
  load: async () => (token = await storage.get(TOKEN_KEY)),
  /** Whether the current sign-in is kept on the phone ("Remember me"). */
  remembered: async () => (await storage.get(TOKEN_KEY)) !== null,
  set: async (value: string, remember = true) => {
    token = value;
    if (remember) await storage.set(TOKEN_KEY, value);
    else await storage.remove(TOKEN_KEY);
  },
  clear: async () => {
    token = null;
    await storage.remove(TOKEN_KEY);
  },
};

let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

export function errorMessage(status: number, body: unknown): string {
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
  if (status === 0) return "Cannot reach the server. Check your connection and try again.";
  return `Request failed (${status})`;
}

async function send(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const current = tokenStore.get();
  if (current) headers.set("Authorization", `Bearer ${current}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  headers.set("Accept", "application/json");
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch (e) {
    // Kept in development logs: a failure before the request is sent looks the same to the user.
    if (__DEV__) console.warn(`${init.method ?? "GET"} ${path} failed`, e);
    throw new ApiError(0, errorMessage(0, null));
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    // Only a refused token signs out (its 401 says WWW-Authenticate: Bearer), not a mistyped password.
    if (response.status === 401 && current && response.headers.get("WWW-Authenticate")) onUnauthorized();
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

/**
 * The image as a FormData part. Expo's fetch (the app's global fetch since SDK 52) cannot send
 * React Native's `{ uri, name, type }` parts: it throws before any request, which looked like
 * "Cannot reach the server". It sends any part that has `bytes()`, so the file is read from its uri
 * with expo-file-system, keeping the name and type the picker gave. The web preview sends a File.
 */
export async function appendImage(form: FormData, image: PickedImage) {
  if (Platform.OS === "web") {
    const blob = await (await fetch(image.uri)).blob();
    form.append("image", new File([blob], image.name, { type: image.type }));
  } else {
    const file = new FsFile(image.uri);
    const part = { name: image.name, type: image.type, bytes: () => file.bytes() };
    form.append("image", part as unknown as Blob);
  }
}

/** The stored image of a case: a uri with the sign-in header on a phone, a blob URL on the web. */
export async function caseImageSource(id: number): Promise<{ uri: string; headers?: Record<string, string> }> {
  const uri = `${API_URL}/api/cases/${id}/image`;
  if (Platform.OS !== "web") return { uri, headers: { Authorization: `Bearer ${tokenStore.get() ?? ""}` } };
  const blob = await (await send(`/api/cases/${id}/image`)).blob();
  return { uri: URL.createObjectURL(blob) };
}

/** A local copy of a case's image, so "Add a report" can send it again with the new report. */
export async function caseImageFile(id: number, name: string): Promise<PickedImage> {
  const type = /\.png$/i.test(name) ? "image/png" : "image/jpeg";
  if (Platform.OS === "web") return { ...(await caseImageSource(id)), name, type };
  const target = new FsFile(Paths.cache, `case-${id}${type === "image/png" ? ".png" : ".jpg"}`);
  const file = await FsFile.downloadFileAsync(`${API_URL}/api/cases/${id}/image`, target, {
    headers: { Authorization: `Bearer ${tokenStore.get() ?? ""}` },
    idempotent: true,
  });
  return { uri: file.uri, name, type };
}

export const api = {
  /** With `remember`, the server gives a token that lasts days ("Remember me on this phone"). */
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
  me: () => request<User>("/api/auth/me"),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),
  dashboard: () => request<Dashboard>("/api/dashboard"),
  validateImage: async (image: PickedImage) => {
    const form = new FormData();
    await appendImage(form, image);
    return request<ImageValidation>("/api/cases/validate", { method: "POST", body: form });
  },
  /** The organ check and the de-identification are automatic on the server: nothing to tick. */
  createCase: async (image: PickedImage, reportText: string, sameExam: boolean, patientId: number | null = null) => {
    const form = new FormData();
    await appendImage(form, image);
    if (reportText.trim()) form.append("report_text", reportText);
    form.append("same_exam", String(sameExam && reportText.trim().length > 0));
    if (patientId !== null) form.append("patient_id", String(patientId));
    return request<Case>("/api/cases", { method: "POST", body: form });
  },
  cases: (params: {
    flagged?: boolean;
    review?: "pending" | "done";
    sort?: "newest" | "priority";
    days?: number;
    q?: string;
    limit?: number;
    offset?: number;
    patient_id?: number;
  }) => request<CasePage>(`/api/cases?${queryString(params)}`),
  getCase: (id: number) => request<Case>(`/api/cases/${id}`),
  removeCase: (id: number) => request<void>(`/api/cases/${id}`, { method: "DELETE" }),
  doctorProfile: () => request<DoctorProfile>("/api/doctor/profile"),
  saveDoctorProfile: (profile: ProfileInput) =>
    request<DoctorProfile>("/api/doctor/profile", { method: "PUT", body: JSON.stringify(profile) }),
  submitDoctorProfile: () => request<DoctorProfile>("/api/doctor/profile/submit", { method: "POST" }),
  // Phase 2 (behind the server's phase2_registry flag; synthetic patients only).
  patients: () => request<Patient[]>("/api/patients"),
  addPatient: (patient: PatientInput) =>
    request<Invitation>("/api/patients", { method: "POST", body: JSON.stringify(patient) }),
  reinvite: (patientId: number) => request<Invitation>(`/api/patients/${patientId}/invitation`, { method: "POST" }),
  linkPatient: (email: string) =>
    request<Patient>("/api/patients/link", { method: "POST", body: JSON.stringify({ email }) }),
  patient: (id: number) => request<Patient>(`/api/patients/${id}`),
  cancelInvitation: (linkId: number) => request<CareLink>(`/api/care-links/${linkId}/cancel`, { method: "POST" }),
  endCare: (linkId: number, reason: string) =>
    request<CareLink>(`/api/care-links/${linkId}/end`, { method: "POST", body: JSON.stringify({ reason }) }),
  acceptInvitation: (invite: string, consent_version: string) =>
    request<CareLink>("/api/care/invitations/accept", {
      method: "POST",
      body: JSON.stringify({ token: invite, consent: true, consent_version }),
    }),
  myCareLinks: () => request<MyCareLink[]>("/api/me/care-links"),
  revokeCareLink: (linkId: number, reason: string) =>
    request<CareLink>(`/api/me/care-links/${linkId}/revoke`, { method: "POST", body: JSON.stringify({ reason }) }),
  myPatient: () => request<MyPatient>("/api/me/patient"),
  acceptCareLink: (linkId: number, consent_version: string) =>
    request<CareLink>(`/api/me/care-links/${linkId}/accept`, {
      method: "POST",
      body: JSON.stringify({ consent: true, consent_version }),
    }),
  declineCareLink: (linkId: number) => request<CareLink>(`/api/me/care-links/${linkId}/decline`, { method: "POST" }),
  myConsents: () => request<Consents>("/api/me/consents"),
  setConsent: (status: "GRANTED" | "WITHDRAWN", version: string) =>
    request<Consents>("/api/me/consents", { method: "POST", body: JSON.stringify({ status, version }) }),
  review: (caseId: number) => request<ReviewState>(`/api/cases/${caseId}/review`),
  addReview: (caseId: number, body: { acknowledged_flags: string[]; interpretation: string; next_action: NextAction }) =>
    request<ReviewState>(`/api/cases/${caseId}/reviews`, { method: "POST", body: JSON.stringify(body) }),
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
  // The patient's whole record (Phase 2): the same calls as the web app.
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
  /** The password, or for an account with none (made with Google) its e-mail typed again. */
  deleteMe: (confirmation: { password: string } | { confirm_email: string }) =>
    request<void>("/api/auth/me", { method: "DELETE", body: JSON.stringify(confirmation) }),
  authConfig: () => request<AuthConfig>("/api/auth/config"),
  /** Trade the ticket a Google sign-in came back with for a token (see googleSignIn.ts). */
  googleExchange: (ticket: string, verifier: string) =>
    request<TokenResponse>("/api/auth/google/exchange", { method: "POST", body: JSON.stringify({ ticket, verifier }) }),
  /** Change the password, or set the first one of a Google account. Other sessions end. */
  changePassword: (currentPassword: string | null, newPassword: string, remember: boolean) =>
    request<TokenResponse>("/api/auth/password", {
      method: "POST",
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword, remember }),
    }),
};

/** The address that starts a Google sign-in in a browser. */
export function googleStartUrl(params: { role: "DOCTOR" | "PATIENT"; remember: boolean; returnTo: string; challenge: string }) {
  const query = queryString({ role: params.role, remember: params.remember, return_to: params.returnTo, challenge: params.challenge });
  return `${API_URL}/api/auth/google/start?${query}`;
}
