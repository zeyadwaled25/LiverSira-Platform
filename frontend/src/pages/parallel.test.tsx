import { act, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api, tokenStore, type Case, type ReviewState, type User } from "../api";
import App, { preloadPage } from "../App";
import { AuthProvider } from "../auth";
import { CaseDraftProvider } from "../caseDraft";
import ReviewPanel from "../components/ReviewPanel";
import { I18nProvider } from "../i18n";

// Item 11: requests that do not depend on each other are sent together.
afterEach(() => {
  vi.restoreAllMocks();
  tokenStore.clear();
});

const doctor: User = { id: 1, email: "d@example.com", full_name: "D", created_at: "", role: "DOCTOR" } as User;

test("case review asks for the case, its image and its review state together", async () => {
  tokenStore.set("token");
  vi.spyOn(api, "me").mockResolvedValue(doctor);
  vi.spyOn(api, "getCase").mockReturnValue(new Promise<Case>(() => {}));
  vi.spyOn(api, "caseImage").mockReturnValue(new Promise<Blob>(() => {}));
  const review = vi.spyOn(api, "review").mockReturnValue(new Promise<ReviewState>(() => {}));
  await act(async () => {
    render(
      <I18nProvider lang="en">
        <MemoryRouter initialEntries={["/cases/7"]}>
          <AuthProvider>
            <CaseDraftProvider>
              <App />
            </CaseDraftProvider>
          </AuthProvider>
        </MemoryRouter>
      </I18nProvider>,
    );
  });
  expect(api.getCase).toHaveBeenCalledWith(7);
  expect(api.caseImage).toHaveBeenCalledWith(7);
  expect(review).toHaveBeenCalledWith(7); // before the case has arrived
});

test("the review panel uses the review state the page already asked for", async () => {
  const state: ReviewState = {
    case_id: 7,
    review_state: "NOT_STARTED",
    flag_codes: [],
    reviews: [],
    decisions: [],
    patient_report: null,
    publish_blockers: [],
  };
  const review = vi.spyOn(api, "review");
  const data = { id: 7, flags: [], patient_id: null } as unknown as Case;
  await act(async () => {
    render(
      <I18nProvider lang="en">
        <ReviewPanel data={data} load={Promise.resolve(state)} />
      </I18nProvider>,
    );
  });
  expect(screen.getByText("Doctor's review")).toBeInTheDocument();
  expect(review).not.toHaveBeenCalled();
});

test("a secondary page opened directly loads its code beside the sign-in check", () => {
  expect(preloadPage("/patients")).toBe(true);
  expect(preloadPage("/patients/12")).toBe(true);
  expect(preloadPage("/care")).toBe(true);
  expect(preloadPage("/admin")).toBe(true);
  expect(preloadPage("/dashboard")).toBe(false); // in the main bundle already
  expect(preloadPage("/cases/3")).toBe(false);
});
