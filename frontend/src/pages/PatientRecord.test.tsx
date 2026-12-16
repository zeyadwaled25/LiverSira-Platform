import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import {
  api,
  tokenStore,
  type CaseBrief,
  type HistoryEntry,
  type Patient,
  type PatientRecord,
  type PatientSummary,
  type User,
} from "../api";
import App from "../App";
import { AuthProvider } from "../auth";
import { CaseDraftProvider } from "../caseDraft";
import { I18nProvider } from "../i18n";
import type { Lang } from "../strings";

beforeAll(async () => {
  await import("./PatientPage");
});

afterEach(() => {
  vi.restoreAllMocks();
  tokenStore.clear();
});

const doctor: User = {
  id: 1,
  email: "doc@example.com",
  full_name: "Dr A",
  created_at: "2026-12-01T00:00:00Z",
  role: "DOCTOR",
  verification_status: "APPROVED",
  features: { phase2_registry: true },
  capabilities: ["patients:invite"],
};

const patient: Patient = {
  id: 7,
  public_ref: "P-ABC123",
  display_name: "Synthetic Patient",
  birth_year: 1965,
  sex: "male",
  synthetic: true,
  has_account: true,
  consent: "GRANTED",
  access: true,
  link: {
    id: 3,
    status: "ACTIVE",
    created_at: "2026-12-01T00:00:00Z",
    invite_expires_at: null,
    accepted_at: "2026-12-01T00:00:00Z",
    ended_at: null,
    end_reason: null,
  },
};

const entry = (over: Partial<HistoryEntry>): HistoryEntry => ({
  id: 1,
  kind: "procedure",
  name: "Microwave ablation (MWA)",
  detail: "Segment VII, 2.5 cm",
  started_on: "2026-05-10",
  ended_on: null,
  active: false,
  created_at: "2026-12-01T00:00:00Z",
  recorded_by_name: "Dr A",
  recorded_by_me: true,
  ...over,
});

const brief = (over: Partial<CaseBrief>): CaseBrief => ({
  id: 11,
  created_at: "2026-12-10T10:00:00Z",
  image_name: "scan-2.png",
  image_status: "ok",
  image_label: "HCC-like",
  report_status: "ok",
  lesion_mentioned: "yes",
  lesion_count: "1",
  flag_count: 1,
  flag_fields: ["lesion_count"],
  review_state: "NOT_STARTED",
  interpretation: null,
  next_action: null,
  reviewed_at: null,
  doctor_name: "Dr A",
  filed_by_me: true,
  ...over,
});

const med = entry({ id: 2, kind: "medication", name: "Propranolol 40 mg", detail: "Twice daily", started_on: "2026-11-01", active: true });

const summary: PatientSummary = {
  patient_id: 7,
  public_ref: "P-ABC123",
  display_name: "Synthetic Patient",
  age: 61,
  sex: "male",
  generated_at: "2026-12-13T00:00:00Z",
  shared_history: true,
  examinations: 2,
  latest_examination: brief({}),
  previous_examination: brief({ id: 10, lesion_mentioned: "stated_absent", lesion_count: null, flag_count: 0 }),
  imaging_changes: [
    { field: "lesion_mentioned", previous: "stated_absent", current: "yes", changed: true },
    { field: "image_label", previous: "HCC-like", current: "HCC-like", changed: false },
  ],
  labs_count: 2,
  latest_labs: {
    id: 5,
    taken_on: "2026-12-08",
    results: { alt: 88, afp: 60 },
    note: null,
    created_at: "2026-12-08T00:00:00Z",
    recorded_by_name: "Dr A",
    recorded_by_me: true,
  },
  abnormal: [
    { code: "alt", name: "ALT", unit: "U/L", value: 88, status: "high", low: 7, high: 56 },
    { code: "afp", name: "AFP", unit: "ng/mL", value: 60, status: "high", low: 0, high: 10 },
  ],
  lab_changes: [
    {
      code: "afp",
      name: "AFP",
      unit: "ng/mL",
      low: 0,
      high: 10,
      previous: 5,
      current: 60,
      previous_status: "normal",
      current_status: "high",
      delta: 55,
      delta_percent: 1100,
      trend: "worsened",
    },
  ],
  medications: [med],
  past_medications: [],
  procedures: [entry({})],
  conditions: [entry({ id: 3, kind: "condition", name: "Hepatitis C", started_on: null, active: true })],
  allergies: [],
  attention: [
    { code: "latest_flags", n: 1, case_id: 11 },
    { code: "afp_high", value: 60 },
    { code: "lab_worsened", test: "AFP", test_code: "afp", previous: 5, current: 60 },
  ],
};

const record: PatientRecord = {
  patient_id: 7,
  shared_history: true,
  history: [entry({}), med],
  labs: [],
  timeline: [
    { on: "2026-12-10", kind: "examination", title: "scan-2.png", ref_id: 11 },
    { on: "2026-05-10", kind: "procedure", title: "Microwave ablation (MWA)", ref_id: 1 },
  ],
};

async function open(
  path: string,
  lang: Lang = "en",
  patientAnswer: Promise<Patient> = Promise.resolve(patient),
  summaryAnswer: Promise<PatientSummary> = Promise.resolve(summary),
) {
  tokenStore.set("token");
  vi.spyOn(api, "me").mockResolvedValue(doctor);
  vi.spyOn(api, "patient").mockReturnValue(patientAnswer);
  vi.spyOn(api, "patients").mockResolvedValue([patient]);
  vi.spyOn(api, "cases").mockResolvedValue({ items: [], total: 0, limit: 50, offset: 0 });
  vi.spyOn(api, "patientSummary").mockReturnValue(summaryAnswer);
  vi.spyOn(api, "patientRecord").mockResolvedValue(record);
  vi.spyOn(api, "labTests").mockResolvedValue([
    { code: "alt", name: "ALT", unit: "U/L", low: 7, high: 56, group: "liver" },
    { code: "afp", name: "AFP", unit: "ng/mL", low: 0, high: 10, group: "tumour" },
  ]);
  await act(async () => {
    render(
      <I18nProvider lang={lang}>
        <MemoryRouter initialEntries={[path]}>
          <AuthProvider>
            <CaseDraftProvider>
              <App />
            </CaseDraftProvider>
          </AuthProvider>
        </MemoryRouter>
      </I18nProvider>,
    );
  });
}

test("the patient page opens on the whole status summary", async () => {
  await open("/patients/7");
  expect(screen.getByRole("tab", { name: "Summary" })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByText("61 years · Male")).toBeInTheDocument();
  expect(screen.getByText("AFP is above the usual range (60 ng/mL).")).toBeInTheDocument();
  expect(screen.getByText("AFP moved away from the usual range: 5 → 60.")).toBeInTheDocument();
  expect(screen.getByText("Lesion in the report: Stated: no lesion → Yes")).toBeInTheDocument();
  expect(screen.getByText("Propranolol 40 mg")).toBeInTheDocument();
  expect(screen.getByText("Microwave ablation (MWA)")).toBeInTheDocument();
  expect(screen.getByText(/ALT 88 U\/L/)).toBeInTheDocument();
});

// Item 11: the summary is asked for beside the patient and the record, not once the patient is in.
test("the summary, the record and the patient are asked for together, the summary once", async () => {
  await open("/patients/7", "en", new Promise<Patient>(() => {}));
  expect(api.patient).toHaveBeenCalledWith(7);
  expect(api.patientRecord).toHaveBeenCalledWith(7);
  expect(api.patientSummary).toHaveBeenCalledWith(7); // while the patient is still on its way
});

test("the summary tab sends one summary request", async () => {
  await open("/patients/7");
  expect(screen.getByText("Propranolol 40 mg")).toBeInTheDocument();
  expect(api.patientSummary).toHaveBeenCalledTimes(1);
});

// Phase 5 (Lighthouse): on a phone the details card sits under the summary; it appears with the summary so
// the summary does not push it down as it replaces its placeholder.
test("the patient's details card appears with the summary, not before it", async () => {
  let answer: (s: PatientSummary) => void = () => {};
  await open("/patients/7", "en", Promise.resolve(patient), new Promise((resolve) => (answer = resolve)));
  expect(screen.getByRole("heading", { name: "Patient status summary" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "Patient details" })).not.toBeInTheDocument();
  await act(async () => answer(summary));
  expect(screen.getByRole("heading", { name: "Patient details" })).toBeInTheDocument();
});

test("the medical history tab adds a procedure with its date", async () => {
  await open("/patients/7?tab=history");
  const add = vi.spyOn(api, "addHistory").mockResolvedValue(entry({ id: 9, name: "TACE" }));
  expect(screen.getByRole("heading", { name: "Timeline" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "scan-2.png" })).toHaveAttribute("href", "/cases/11");
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "TACE" } });
  fireEvent.change(screen.getByLabelText("Date of the procedure"), { target: { value: "2026-10-01" } });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
  });
  expect(add).toHaveBeenCalledWith(7, { kind: "procedure", name: "TACE", detail: null, started_on: "2026-10-01", ended_on: null });
  expect(screen.getByRole("status")).toHaveTextContent("Saved.");
});

test("a medicine can be marked as stopped", async () => {
  await open("/patients/7?tab=history");
  const stop = vi.spyOn(api, "stopHistory").mockResolvedValue({ ...med, active: false, ended_on: "2026-12-12" });
  const item = screen.getByText("Propranolol 40 mg").closest("li")!;
  fireEvent.click(within(item).getByRole("button", { name: "Mark as stopped" }));
  fireEvent.change(within(item).getByLabelText("Stopped on"), { target: { value: "2026-12-12" } });
  await act(async () => {
    fireEvent.click(within(item).getByRole("button", { name: "Save" }));
  });
  expect(stop).toHaveBeenCalledWith(7, 2, "2026-12-12");
});

test("lab results are entered by test and compared with the trend", async () => {
  await open("/patients/7?tab=labs");
  expect(screen.getByText("Two lab results are needed to compare.")).toBeInTheDocument();
  const add = vi.spyOn(api, "addLabs").mockResolvedValue(summary.latest_labs!);
  fireEvent.change(screen.getByRole("textbox", { name: /AFP/ }), { target: { value: "١٢,5" } });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Save results" }));
  });
  expect(add).toHaveBeenCalledWith(7, expect.objectContaining({ results: { afp: 12.5 } }));
});

test("two examinations are compared side by side", async () => {
  vi.spyOn(api, "compareImaging").mockResolvedValue({
    previous: brief({ id: 10, image_name: "scan-1.png", lesion_mentioned: "stated_absent" }),
    current: brief({ interpretation: "Synthetic: new lesion", next_action: "further_imaging" }),
    rows: [{ field: "lesion_mentioned", previous: "stated_absent", current: "yes", changed: true }],
    examinations: [brief({}), brief({ id: 10, image_name: "scan-1.png" })],
  });
  vi.spyOn(api, "caseImage").mockResolvedValue(new Blob([""], { type: "image/png" }));
  await open("/patients/7?tab=compare");
  const row = screen.getByRole("row", { name: /Lesion in the report/ });
  expect(within(row).getByText("Stated: no lesion")).toBeInTheDocument();
  expect(within(row).getByText("Changed")).toBeInTheDocument();
  expect(screen.getByText("Synthetic: new lesion")).toBeInTheDocument();
  expect(screen.getAllByRole("figure")).toHaveLength(2);
});

test("New case shows the patient's status right under the report", async () => {
  await open("/new?patient=7");
  expect(screen.getByRole("heading", { name: "This patient's status before you add the examination" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Open the full record" })).toHaveAttribute("href", "/patients/7");
  expect(screen.getByText("Propranolol 40 mg")).toBeInTheDocument();
});

test("the summary reads in Arabic", async () => {
  await open("/patients/7", "ar");
  expect(screen.getByRole("tab", { name: "الملخص" })).toBeInTheDocument();
  expect(screen.getByText("نقاط تحتاج انتباهك")).toBeInTheDocument();
  expect(screen.getByText("الأدوية الحالية")).toBeInTheDocument();
});
