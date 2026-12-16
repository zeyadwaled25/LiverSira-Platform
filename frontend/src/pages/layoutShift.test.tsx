import { act, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api, tokenStore, type Dashboard, type User } from "../api";
import App from "../App";
import { AuthProvider } from "../auth";
import { CaseDraftProvider } from "../caseDraft";
import { I18nProvider } from "../i18n";

// Phase 5 (Lighthouse): nothing already on screen moves when the data comes.
afterEach(() => {
  vi.restoreAllMocks();
  tokenStore.clear();
});

const doctor = { id: 1, email: "d@example.com", full_name: "D", created_at: "", role: "DOCTOR" } as User;

async function open(path: string) {
  tokenStore.set("token");
  vi.spyOn(api, "me").mockResolvedValue(doctor);
  await act(async () => {
    render(
      <I18nProvider lang="en">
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

test("the dashboard holds the lists' place with one placeholder, then shows Review first above Recent", async () => {
  let answer: (d: Dashboard) => void = () => {};
  vi.spyOn(api, "dashboard").mockReturnValue(new Promise<Dashboard>((resolve) => (answer = resolve)));
  await open("/dashboard");
  // While loading: no "Recent cases" card that "Check first" would push down.
  expect(screen.queryByRole("heading", { name: "Recent cases" })).not.toBeInTheDocument();
  expect(screen.getAllByRole("status").length).toBeGreaterThan(0);
  const brief = { id: 1, created_at: "2026-12-16T10:00:00Z", image_name: "a.png", image_status: "ok" } as never;
  await act(async () =>
    answer({
      cases_total: 1,
      cases_this_week: 1,
      cases_flagged: 1,
      cases_to_review: 1,
      cases_critical: 0,
      patient_cases: 0,
      patients_linked: 0,
      requests_waiting: 0,
      verification_status: "APPROVED",
      recent: [brief],
      review_first: [brief],
    } as Dashboard),
  );
  const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
  expect(headings).toContain("Review first");
  expect(headings.indexOf("Review first")).toBeLessThan(headings.indexOf("Recent cases"));
});
