import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import type { ReactNode } from "react";
import { HistoryView, LabsView, SummaryView } from "../components/RecordParts";
import type { PatientRecord, PatientSummary } from "../lib/api";
import { I18nProvider, type Lang } from "../lib/i18n";
import { toDay, toNumber } from "../lib/recordText";

function wrap(node: ReactNode, lang: Lang = "en") {
  return render(<I18nProvider lang={lang}>{node}</I18nProvider>);
}

function answer(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

const fetchMock = jest.fn();
beforeEach(() => {
  fetchMock.mockReset();
  globalThis.fetch = fetchMock as unknown as typeof fetch;
});

const summary: PatientSummary = {
  patient_id: 7,
  public_ref: "P-1",
  display_name: "Synthetic",
  age: 61,
  sex: "male",
  generated_at: "2026-12-13T00:00:00Z",
  shared_history: true,
  examinations: 0,
  latest_examination: null,
  previous_examination: null,
  imaging_changes: [],
  labs_count: 1,
  latest_labs: { id: 1, taken_on: "2026-12-08", results: { afp: 60 }, note: null, created_at: "2026-12-08T00:00:00Z", recorded_by_name: "Dr A", recorded_by_me: true },
  abnormal: [{ code: "afp", name: "AFP", unit: "ng/mL", value: 60, status: "high", low: 0, high: 10 }],
  lab_changes: [],
  medications: [
    { id: 2, kind: "medication", name: "Propranolol 40 mg", detail: null, started_on: "2026-11-01", ended_on: null, active: true, created_at: "2026-11-01T00:00:00Z", recorded_by_name: "Dr A", recorded_by_me: true },
  ],
  past_medications: [],
  procedures: [
    { id: 1, kind: "procedure", name: "Microwave ablation (MWA)", detail: "Segment VII", started_on: "2026-05-10", ended_on: null, active: false, created_at: "2026-05-10T00:00:00Z", recorded_by_name: "Dr A", recorded_by_me: true },
  ],
  conditions: [],
  allergies: [],
  attention: [{ code: "no_imaging" }, { code: "afp_high", value: 60 }],
};

test("the summary shows points to check, labs out of range, medicines and procedures", async () => {
  await wrap(<SummaryView summary={summary} />);
  expect(screen.getByText("61 years · Male")).toBeTruthy();
  expect(screen.getByText("AFP is above the usual range (60 ng/mL).")).toBeTruthy();
  expect(screen.getByText("AFP 60 ng/mL · High")).toBeTruthy();
  expect(screen.getByText("Propranolol 40 mg")).toBeTruthy();
  expect(screen.getByText("Microwave ablation (MWA)")).toBeTruthy();
});

test("the summary reads in Arabic", async () => {
  await wrap(<SummaryView summary={summary} />, "ar");
  expect(screen.getByText("الأدوية الحالية")).toBeTruthy();
  expect(screen.getByText("لم يُرفع أي فحص بعد.")).toBeTruthy();
});

const record: PatientRecord = { patient_id: 7, shared_history: true, history: [...summary.procedures, ...summary.medications], labs: [], timeline: [] };

test("a procedure is added with its date", async () => {
  fetchMock.mockImplementation(() => answer(201, { ...summary.procedures[0], id: 9, name: "TACE" }));
  const changed = jest.fn();
  await wrap(<HistoryView patientId={7} record={record} onChange={changed} />);
  await fireEvent.changeText(screen.getByTestId("history-name"), "TACE");
  await fireEvent.changeText(screen.getByTestId("history-date"), "2026-10-1");
  await fireEvent.press(screen.getByTestId("history-save"));
  await waitFor(() => expect(changed).toHaveBeenCalled());
  const [url, init] = fetchMock.mock.calls[0];
  expect(url).toMatch(/\/api\/patients\/7\/history$/);
  expect(JSON.parse(init.body)).toEqual({ kind: "procedure", name: "TACE", detail: null, started_on: "2026-10-01", ended_on: null });
});

test("lab results accept Arabic digits and a decimal comma", async () => {
  fetchMock.mockImplementation((url: string) =>
    url.endsWith("/api/lab-tests")
      ? answer(200, [{ code: "afp", name: "AFP", unit: "ng/mL", low: 0, high: 10, group: "tumour" }])
      : answer(201, summary.latest_labs),
  );
  const changed = jest.fn();
  await wrap(<LabsView patientId={7} labs={[]} onChange={changed} />);
  await fireEvent.changeText(await screen.findByTestId("lab-afp"), "١٢,5");
  await fireEvent.press(screen.getByTestId("labs-save"));
  await waitFor(() => expect(changed).toHaveBeenCalled());
  const post = fetchMock.mock.calls.find(([u]: [string]) => String(u).endsWith("/api/patients/7/labs"))!;
  expect(JSON.parse(post[1].body).results).toEqual({ afp: 12.5 });
});

test("typed numbers and dates are read safely", () => {
  expect(toNumber("")).toBeNull();
  expect(toNumber("3,5")).toBe(3.5);
  expect(toNumber("abc")).toBeNaN();
  expect(toDay("2026/2/3")).toBe("2026-02-03");
  expect(toDay("2026-02-30")).toBeNull();
  expect(toDay("2999-01-01")).toBeNull();
});
