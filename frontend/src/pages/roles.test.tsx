import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api, tokenStore, type DoctorProfile, type User } from "../api";
import App from "../App";
import { AuthProvider } from "../auth";
import { CaseDraftProvider } from "../caseDraft";
import { I18nProvider } from "../i18n";

// The secondary pages are loaded on first use (React.lazy): fetch their code once before the tests,
// as a browser would have it cached, so each test sees the page rather than its loading skeleton.
beforeAll(async () => {
  await Promise.all([
    import("./AboutPage"),
    import("./AccountPage"),
    import("./AdminPage"),
    import("./VerificationPage"),
    import("./PatientsPage"),
    import("./PatientPage"),
    import("./CarePage"),
    import("./InvitePage"),
  ]);
});

const base: User = { id: 1, email: "a@example.com", full_name: "A", created_at: "2026-12-12T00:00:00Z" };

afterEach(() => {
  vi.restoreAllMocks();
  tokenStore.clear();
});

async function renderAs(
  user: User,
  path = "/",
  profile?: Partial<DoctorProfile>,
  dashboard?: Partial<Awaited<ReturnType<typeof api.dashboard>>>,
  lang: "en" | "ar" = "en",
) {
  tokenStore.set("token");
  vi.spyOn(api, "me").mockResolvedValue(user);
  vi.spyOn(api, "dashboard").mockResolvedValue({
    cases_total: 3,
    cases_this_week: 2,
    cases_flagged: 1,
    cases_to_review: 2,
    patient_cases: 0,
    patients_linked: 0,
    requests_waiting: 0,
    verification_status: user.verification_status ?? "NOT_SUBMITTED",
    recent: [],
    ...dashboard,
  });
  vi.spyOn(api, "models").mockResolvedValue([]);
  vi.spyOn(api, "verificationQueue").mockResolvedValue({ items: [], total: 0 });
  vi.spyOn(api, "doctorProfile").mockResolvedValue({
    user_id: 1,
    license_number: null,
    license_authority: null,
    specialty: null,
    institution: null,
    country: null,
    verification_status: "NOT_SUBMITTED",
    submitted_at: null,
    decided_at: null,
    history: [],
    ...profile,
  });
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

test("a system administrator gets the admin screens and no case screens", async () => {
  await renderAs({ ...base, role: "SYSTEM_ADMIN" });
  expect(screen.getByRole("heading", { name: "Administration" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "New case" })).not.toBeInTheDocument();
  expect(screen.getByText("No doctor is waiting for review.")).toBeInTheDocument();
});

test("the administrator's model monitoring shows counts beside the Validation baseline, and no report", async () => {
  const measure = (measure: string, count: number, base: number, watch = false) => ({
    measure,
    count,
    rate: count / 4,
    baseline_count: base,
    baseline_rate: base / 1389,
    watch,
    must_be_zero: measure === "not_ready_field_with_value",
  });
  const monitoring = vi.spyOn(api, "monitoring").mockResolvedValue({
    generated_at: "2026-12-15T10:00:00Z",
    days: null,
    nlp: {
      reports: 4,
      failed: 0,
      measures: [
        measure("needs_review", 2, 20),
        measure("count_from_c3_above_0", 1, 0, true),
        measure("flag presence_count_conflict", 1, 0, true),
        measure("count source C3", 2, 740),
      ],
      versions: { "pipeline 1.2.0, schema 1.1, P1 333d4e2aed0c, clinicalbert seed 42, weights 8145de7fcecf": 4 },
      model_versions: { "release 1.0.0 · pipeline 1.2.0 · parser 1.2.0": 4 },
      baseline: { reports: 1389, source: "results/nlp/phase10/monitor_validation.json", note: "", versions: {} },
    },
    liver_filter: {
      reports: 4,
      measured: 4,
      not_measured: 0,
      empty_output: 0,
      dropped_any: 2,
      dropped_lesion_sentence: 1,
      kept_share_median: 0.8,
      kept_share_under_half: 1,
    },
    cv: { images: 5, statuses: { succeeded: 5 }, decisions: { HCC: 5 }, versions: {} },
    review_order: { critical: 1, review: 1, c3_count: 1, none: 2 },
  });
  await renderAs({ ...base, role: "SYSTEM_ADMIN" });
  await act(async () => fireEvent.click(screen.getByRole("tab", { name: "Model monitoring" })));
  expect(monitoring).toHaveBeenCalledWith(null);
  const reader = await screen.findByRole("region", { name: "Report reader" });
  const row = screen.getAllByText("Count above 0 estimated by C3")[0].closest("tr")!;
  expect(row).toHaveTextContent("25.0% (1)");
  expect(row).toHaveTextContent("0.0% (0)");
  expect(reader).toHaveTextContent("4 reports read · 0 could not be read");
  const filter = screen.getByRole("region", { name: "Liver-text filter" });
  expect(filter).toHaveTextContent("A dropped sentence names a lesion and no other organ (possible loss)1");
  expect(screen.getByRole("region", { name: "Review order" })).toHaveTextContent("Count estimated by C3, no flag1");
  await act(async () => fireEvent.change(screen.getByRole("combobox", { name: "Period" }), { target: { value: "7" } }));
  expect(monitoring).toHaveBeenLastCalledWith(7);
});

const EMPTY_MONITORING = {
  generated_at: "2026-12-15T10:00:00Z",
  days: null,
  nlp: { reports: 0, failed: 0, measures: [], versions: {}, model_versions: {}, baseline: null },
  liver_filter: {
    reports: 0,
    measured: 0,
    not_measured: 0,
    empty_output: 0,
    dropped_any: 0,
    dropped_lesion_sentence: 0,
    kept_share_median: null,
    kept_share_under_half: 0,
  },
  cv: { images: 0, statuses: {}, decisions: {}, versions: {} },
  review_order: { critical: 0, review: 0, c3_count: 0, none: 0 },
};
const LATENCY = {
  since: "2026-12-16T08:00:00Z",
  window: 1000,
  routes: [
    {
      route: "POST /api/cases",
      count: 12,
      window: 12,
      errors: 1,
      p50_ms: 812.4,
      p95_ms: 1530.2,
      p99_ms: 1611.9,
      max_ms: 1650,
    },
    {
      route: "GET /api/cases/{case_id}",
      count: 40,
      window: 40,
      errors: 0,
      p50_ms: 8.42,
      p95_ms: 14.9,
      p99_ms: 21.3,
      max_ms: 25,
    },
  ],
};

test.each(["en", "ar"] as const)("the monitoring page shows response times per route (%s)", async (lang) => {
  vi.spyOn(api, "monitoring").mockResolvedValue({ ...EMPTY_MONITORING, latency: LATENCY });
  await renderAs({ ...base, role: "SYSTEM_ADMIN" }, "/", undefined, undefined, lang);
  const tab = lang === "en" ? "Model monitoring" : "مراقبة النماذج";
  await act(async () => fireEvent.click(screen.getByRole("tab", { name: tab })));
  const card = await screen.findByRole("region", { name: lang === "en" ? "Response times" : "أزمنة الاستجابة" });
  const rows = card.querySelectorAll("tbody tr");
  expect(rows).toHaveLength(2);
  // Route templates stay left to right inside the Arabic page; numbers in ms, small ones with a decimal.
  expect(rows[0].querySelector("bdi")).toHaveAttribute("dir", "ltr");
  expect(rows[0]).toHaveTextContent("POST /api/cases12812153016121650" + "1");
  expect(rows[0]).toHaveClass("warn"); // a server error
  expect(rows[1]).toHaveTextContent("GET /api/cases/{case_id}408.4152125" + "0");
  expect(document.documentElement.dir).toBe(lang === "ar" ? "rtl" : "ltr");
});

test("no response-times card when the server does not time requests", async () => {
  vi.spyOn(api, "monitoring").mockResolvedValue({ ...EMPTY_MONITORING, latency: null });
  await renderAs({ ...base, role: "SYSTEM_ADMIN" });
  await act(async () => fireEvent.click(screen.getByRole("tab", { name: "Model monitoring" })));
  await screen.findByRole("region", { name: "Review order" });
  expect(screen.queryByRole("region", { name: "Response times" })).not.toBeInTheDocument();
});

test("a doctor sees the verification screen, and asking for review needs the details first", async () => {
  await renderAs({ ...base, role: "DOCTOR" }, "/verification");
  expect(screen.getByRole("heading", { name: "Doctor verification" })).toBeInTheDocument();
  expect(screen.getByText("Not submitted")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Ask for verification" })).toBeDisabled();
  expect(screen.getByRole("link", { name: "New case" })).toBeInTheDocument();
});

test("a doctor is sent away from the admin screens", async () => {
  await renderAs({ ...base, role: "DOCTOR" }, "/admin");
  expect(screen.queryByRole("heading", { name: "Administration" })).not.toBeInTheDocument();
  expect(await screen.findByRole("heading", { name: /Welcome, A/ })).toBeInTheDocument();
});

test("the account page signs out everywhere", async () => {
  const logout = vi.spyOn(api, "logout").mockResolvedValue(undefined);
  await renderAs({ ...base, role: "DOCTOR" }, "/account");
  await act(async () => {
    fireEvent.click(screen.getAllByRole("button", { name: "Sign out on every device" })[0]);
  });
  expect(logout).toHaveBeenCalled();
});

test("a patient lands on their care page and has no case screens", async () => {
  vi.spyOn(api, "myCareLinks").mockResolvedValue([
    {
      id: 3,
      status: "ACTIVE",
      created_at: "2026-12-12T00:00:00Z",
      invite_expires_at: null,
      accepted_at: "2026-12-12T00:00:00Z",
      ended_at: null,
      end_reason: null,
      doctor_name: "Dr Synthetic",
    },
  ]);
  vi.spyOn(api, "myConsents").mockResolvedValue({
    current: { care_link_access: "GRANTED" },
    history: [],
    version: "v1-draft",
  });
  vi.spyOn(api, "myExaminations").mockResolvedValue([]);
  const revoke = vi.spyOn(api, "revokeCareLink").mockResolvedValue({} as never);
  await renderAs({ ...base, role: "PATIENT", features: { phase2_registry: true } });
  expect(screen.getByRole("heading", { name: "My care" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "New case" })).not.toBeInTheDocument();
  expect(screen.getByText("Dr Synthetic")).toBeInTheDocument();
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Remove access" }));
  });
  expect(revoke).toHaveBeenCalledWith(3, "");
});

test("an unverified doctor is told to get verified before adding patients", async () => {
  await renderAs({ ...base, role: "DOCTOR", features: { phase2_registry: true }, capabilities: [] }, "/patients");
  expect(screen.getByRole("link", { name: "Patients" })).toBeInTheDocument();
  expect(screen.getByText(/needs an approved doctor verification/)).toBeInTheDocument();
});

test("a verified doctor adds a test patient and gets an invitation link", async () => {
  vi.spyOn(api, "patients").mockResolvedValue([]);
  const add = vi.spyOn(api, "addPatient").mockResolvedValue({
    patient: {} as never,
    invite_token: "tok-123456789",
    invite_expires_at: "2026-12-19T00:00:00Z",
  });
  await renderAs(
    { ...base, role: "DOCTOR", features: { phase2_registry: true }, capabilities: ["patients:invite"] },
    "/patients",
  );
  fireEvent.change(screen.getByLabelText("Name or pseudonym"), { target: { value: "Patient A" } });
  const button = screen.getByRole("button", { name: "Add and create an invitation" });
  await act(async () => {
    fireEvent.click(button);
  });
  expect(add).toHaveBeenCalledWith({ display_name: "Patient A", birth_year: null, sex: null, synthetic: true });
  expect(screen.getByText(/invite\?token=tok-123456789/)).toBeInTheDocument();
});

test("the invitation page needs the consent before creating the patient account", async () => {
  vi.spyOn(api, "previewInvitation").mockResolvedValue({
    doctor_name: "Dr Synthetic",
    patient_display_name: "Patient A",
    invite_expires_at: "2026-12-19T00:00:00Z",
    consent_version: "v1-draft",
  });
  vi.spyOn(api, "me").mockRejectedValue(new Error("not signed in"));
  await act(async () => {
    render(
      <I18nProvider lang="en">
        <MemoryRouter initialEntries={["/invite?token=tok-123456789"]}>
          <AuthProvider>
            <CaseDraftProvider>
              <App />
            </CaseDraftProvider>
          </AuthProvider>
        </MemoryRouter>
      </I18nProvider>,
    );
  });
  expect(screen.getByText("Dr Synthetic")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Create my account and accept" })).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox"));
  expect(screen.getByRole("button", { name: "Create my account and accept" })).toBeEnabled();
});

test("a doctor starts on the dashboard and the account menu opens from their name", async () => {
  await renderAs({ ...base, full_name: "Dana Salem", role: "DOCTOR", verification_status: "APPROVED" });
  expect(await screen.findByRole("heading", { name: /Welcome, Dana/ })).toBeInTheDocument();
  expect(screen.getByText("Waiting for your review").previousSibling).toHaveTextContent("2");
  // Verified: no verification link anywhere, a verified mark instead.
  expect(screen.queryByRole("link", { name: "Verification" })).not.toBeInTheDocument();
  expect(screen.queryByText(/not verified yet/)).not.toBeInTheDocument();
  const trigger = screen.getByRole("button", { name: "Account menu for Dana Salem" });
  expect(trigger).toHaveTextContent("DS");
  fireEvent.click(trigger);
  expect(screen.getByRole("menu")).toBeInTheDocument();
  expect(screen.getByRole("menuitem", { name: "Account details" })).toHaveAttribute("href", "/account");
  expect(screen.queryByRole("menuitem", { name: "Get verified" })).not.toBeInTheDocument();
  fireEvent.keyDown(document, { key: "Escape" });
  expect(screen.queryByRole("menu")).not.toBeInTheDocument();
});

test("an unverified doctor is nudged to verify, and the menu links to it", async () => {
  await renderAs({ ...base, role: "DOCTOR", verification_status: "NOT_SUBMITTED" });
  expect(screen.getByText(/not verified yet/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: /Account menu/ }));
  expect(screen.getByRole("menuitem", { name: "Get verified" })).toHaveAttribute("href", "/verification");
});

test("a verified doctor is sent from the verification page to their account details", async () => {
  await renderAs({ ...base, role: "DOCTOR", verification_status: "APPROVED" }, "/verification");
  expect(screen.queryByRole("heading", { name: "Doctor verification" })).not.toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Account details" })).toBeInTheDocument();
  expect(screen.getByText(/Your account is verified/)).toBeInTheDocument();
});

test("a patient answers a doctor's link request with consent", async () => {
  const link = {
    id: 9,
    status: "INVITED" as const,
    created_at: "2026-12-12T00:00:00Z",
    invite_expires_at: "2026-12-19T00:00:00Z",
    accepted_at: null,
    ended_at: null,
    end_reason: null,
    doctor_name: "Dr Synthetic",
    doctor_specialty: "Hepatology",
    doctor_verified: true,
  };
  vi.spyOn(api, "myCareLinks").mockResolvedValue([link]);
  vi.spyOn(api, "myConsents").mockResolvedValue({
    current: { care_link_access: null },
    history: [],
    version: "v1-draft",
  });
  vi.spyOn(api, "myExaminations").mockResolvedValue([]);
  vi.spyOn(api, "myPatient").mockResolvedValue({
    public_ref: "P-AB12CD34",
    display_name: "P",
    birth_year: null,
    sex: null,
  });
  const accept = vi.spyOn(api, "acceptCareLink").mockResolvedValue({} as never);
  await renderAs({ ...base, role: "PATIENT", features: { phase2_registry: true } });
  expect(screen.getByText("Requests from doctors")).toBeInTheDocument();
  expect(screen.getByText("P-AB12CD34")).toBeInTheDocument();
  expect(screen.getByText("No doctor is linked to your record.")).toBeInTheDocument();
  await act(async () => {
    fireEvent.click(screen.getAllByRole("button", { name: "Accept with consent" })[0]);
  });
  expect(accept).toHaveBeenCalledWith(9, "v1-draft");
});

test("a verified doctor links a patient account by e-mail", async () => {
  vi.spyOn(api, "patients").mockResolvedValue([]);
  const link = vi.spyOn(api, "linkPatient").mockResolvedValue({} as never);
  await renderAs(
    { ...base, role: "DOCTOR", features: { phase2_registry: true }, capabilities: ["patients:invite"] },
    "/patients",
  );
  fireEvent.change(screen.getByLabelText("Patient's e-mail"), { target: { value: "pat@example.com" } });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Send link request" }));
  });
  expect(link).toHaveBeenCalledWith("pat@example.com");
  expect(screen.getByText(/Request sent/)).toBeInTheDocument();
});

// Item 12: a long patient list shows 100 rows, and the rest on request.
test.each(["en", "ar"] as const)(
  "a long patient list shows its first 100 rows, then more on request (%s)",
  async (lang) => {
    const patients = Array.from({ length: 250 }, (_, i) => ({
      id: i + 1,
      public_ref: `P-${i + 1}`,
      display_name: `Synthetic ${i + 1}`,
      birth_year: null,
      sex: null,
      synthetic: true,
      has_account: false,
      consent: null,
      access: false,
      link: {
        id: i + 1,
        status: "ENDED" as const,
        created_at: "2026-12-12T00:00:00Z",
        invite_expires_at: null,
        accepted_at: null,
        ended_at: null,
        end_reason: null,
      },
    }));
    vi.spyOn(api, "patients").mockResolvedValue(patients);
    await renderAs(
      { ...base, role: "DOCTOR", features: { phase2_registry: true }, capabilities: ["patients:invite"] },
      "/patients",
      undefined,
      undefined,
      lang,
    );
    const rows = () => screen.getAllByText(/^P-\d+$/).length;
    const more = (n: number) =>
      screen.getByRole("button", {
        name: lang === "en" ? `Show more (${n} not shown)` : `عرض المزيد (${n} غير معروضة)`,
      });
    expect(rows()).toBe(100);
    fireEvent.click(more(150));
    expect(rows()).toBe(200);
    fireEvent.click(more(50));
    expect(rows()).toBe(250);
    expect(screen.queryByRole("button", { name: /Show more|عرض المزيد/ })).not.toBeInTheDocument();
  },
);

test("a verified doctor sees their approved licence and a change goes back to review", async () => {
  const approved = {
    license_number: "EG-12345",
    license_authority: "Egyptian Medical Syndicate",
    specialty: "Hepatology",
    verification_status: "APPROVED" as const,
    decided_at: "2026-12-12T00:00:00Z",
  };
  const save = vi.spyOn(api, "saveDoctorProfile").mockResolvedValue({} as never);
  await renderAs({ ...base, role: "DOCTOR", verification_status: "APPROVED" }, "/account", approved);
  expect(screen.getByText("EG-12345")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Update licence details" }));
  // Only the institution: saved as is, no review.
  fireEvent.change(screen.getByLabelText("Hospital or centre (optional)"), { target: { value: "Kasr Al Ainy" } });
  expect(screen.queryByText(/sends your account back to an administrator/)).not.toBeInTheDocument();
  // A new licence number: the doctor is told it goes back to review before saving.
  fireEvent.change(screen.getByLabelText("Licence or syndicate number"), { target: { value: "EG-99999" } });
  expect(screen.getByText(/sends your account back to an administrator/)).toBeInTheDocument();
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Save and ask for review" }));
  });
  expect(save).toHaveBeenCalledWith({
    license_number: "EG-99999",
    license_authority: "Egyptian Medical Syndicate",
    specialty: "Hepatology",
    institution: "Kasr Al Ainy",
  });
});

test("choosing an item closes the account menu, the language too", async () => {
  await renderAs({ ...base, full_name: "Dana Salem", role: "DOCTOR", verification_status: "APPROVED" });
  await screen.findByRole("heading", { name: /Welcome, Dana/ });
  fireEvent.click(screen.getByRole("button", { name: "Account menu for Dana Salem" }));
  // Focus moves into the menu, and the arrow keys move through it.
  expect(screen.getByRole("menuitem", { name: "Account details" })).toHaveFocus();
  fireEvent.keyDown(screen.getByRole("menu"), { key: "ArrowDown" });
  expect(screen.getByRole("menuitem", { name: "About the model" })).toHaveFocus();
  fireEvent.click(screen.getByRole("menuitem", { name: "العربية" }));
  expect(screen.queryByRole("menu")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "قائمة حساب Dana Salem" })).toHaveFocus();
});

test("the dashboard's review count opens History on the same cases, with the same Reviewed tag", async () => {
  const row = {
    created_at: "2026-12-10T10:00:00Z",
    image_status: "ok" as const,
    image_label: "malignant",
    report_status: null,
    same_exam: false,
    flag_count: 0,
    flag_fields: [],
  };
  await renderAs({ ...base, full_name: "Dana Salem", role: "DOCTOR", verification_status: "APPROVED" });
  const tile = (await screen.findByText("Waiting for your review")).closest("a");
  expect(tile).toHaveAttribute("href", "/history?filter=review");

  const cases = vi.spyOn(api, "cases").mockImplementation(async (params) => ({
    items:
      params.review === "pending"
        ? [{ ...row, id: 1, image_name: "waiting.png", review_state: "NOT_STARTED" }]
        : [
            { ...row, id: 1, image_name: "waiting.png", review_state: "NOT_STARTED" },
            { ...row, id: 2, image_name: "done.png", review_state: "REVIEWED" },
          ],
    total: params.review === "pending" ? 1 : 2,
    limit: 10,
    offset: 0,
  }));
  await act(async () => fireEvent.click(tile!));
  expect(cases).toHaveBeenLastCalledWith(expect.objectContaining({ review: "pending" }), expect.any(AbortSignal));
  expect(await screen.findByText("waiting.png")).toBeInTheDocument();
  expect(screen.queryByText("done.png")).not.toBeInTheDocument();
  expect(screen.getByRole("combobox", { name: "Show cases" })).toHaveValue("review");

  await act(async () =>
    fireEvent.change(screen.getByRole("combobox", { name: "Show cases" }), { target: { value: "" } }),
  );
  const done = (await screen.findByText("done.png")).closest("a")!;
  expect(done).toHaveTextContent("Reviewed");
});

test("the dashboard lists critical flags first, then review flags, then counts the model estimated", async () => {
  const row = {
    created_at: "2026-12-10T10:00:00Z",
    image_status: "ok" as const,
    image_label: "malignant",
    report_status: "ok" as const,
    same_exam: false,
    flag_fields: [],
    review_state: "NOT_STARTED",
  };
  await renderAs({ ...base, role: "DOCTOR", verification_status: "APPROVED" }, "/", undefined, {
    cases_flagged: 3,
    cases_critical: 1,
    review_first: [
      { ...row, id: 4, image_name: "critical.png", flag_count: 1, review_priority: 1 },
      { ...row, id: 3, image_name: "review.png", flag_count: 1, review_priority: 2 },
      { ...row, id: 2, image_name: "estimated.png", flag_count: 0, review_priority: 3 },
    ],
  });
  const section = await screen.findByRole("region", { name: "Review first" });
  const names = Array.from(section.querySelectorAll("strong")).map((el) => el.textContent);
  expect(names).toEqual(["critical.png", "review.png", "estimated.png"]);
  expect(screen.getByText("critical.png").closest("a")).toHaveTextContent("Critical flag");
  expect(screen.getByText("estimated.png").closest("a")).toHaveTextContent("Count estimated by the model");
  expect(screen.getByText("estimated.png").closest("a")).not.toHaveTextContent("No review flags");
  expect(screen.getByText(/1 case\(s\) have a critical flag/)).toBeInTheDocument();

  const cases = vi.spyOn(api, "cases").mockResolvedValue({ items: [], total: 0, limit: 10, offset: 0 });
  await act(async () => fireEvent.click(screen.getByText("To check first").closest("a")!));
  expect(cases).toHaveBeenLastCalledWith(
    expect.objectContaining({ flagged: true, sort: "priority" }),
    expect.any(AbortSignal),
  );
});

test("a linked patient's case filed by another doctor opens read only", async () => {
  vi.spyOn(api, "getCase").mockResolvedValue({
    id: 9,
    created_at: "2026-12-10T10:00:00Z",
    same_exam: false,
    compared: false,
    image: { status: "ok", label: "malignant", input_name: "other.png" },
    report: null,
    flags: [],
    notes: {},
    patient_id: 3,
    doctor_user_id: 99,
    doctor_name: "Dr Other",
  } as unknown as Awaited<ReturnType<typeof api.getCase>>);
  vi.spyOn(api, "caseImage").mockResolvedValue(new Blob([""], { type: "image/png" }));
  vi.spyOn(api, "review").mockResolvedValue({
    case_id: 9,
    review_state: "REVIEWED",
    flag_codes: [],
    reviews: [],
    decisions: [],
    patient_report: null,
    publish_blockers: [],
  } as unknown as Awaited<ReturnType<typeof api.review>>);
  URL.createObjectURL = vi.fn(() => "blob:x");
  URL.revokeObjectURL = vi.fn();
  await renderAs({ ...base, role: "DOCTOR", verification_status: "APPROVED" }, "/cases/9");
  expect(await screen.findByText(/Filed by Dr Other/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Delete case" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Add a report" })).not.toBeInTheDocument();
  expect(await screen.findByRole("heading", { name: "Doctor's review" })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Save review" })).not.toBeInTheDocument();
});

test("the top bar names the institution", async () => {
  await renderAs({ ...base, role: "DOCTOR", verification_status: "APPROVED" }, "/account");
  expect(screen.getByText("National Liver Institute")).toBeInTheDocument();
});
