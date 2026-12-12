import { act, fireEvent, render, screen } from "@testing-library/react";
import { api, type Case, type ReviewState } from "../api";
import { I18nProvider } from "../i18n";
import ReviewPanel from "./ReviewPanel";

const CASE = {
  id: 7,
  created_at: "2026-12-12T00:00:00Z",
  same_exam: true,
  compared: true,
  image: {} as Case["image"],
  report: null,
  flags: [{ code: "report_no_lesion_image_lesion", field: "image", field_name: "Image", message: "They disagree" }],
  notes: {},
  patient_id: 3,
} as Case;

const STATE: ReviewState = {
  case_id: 7,
  review_state: "NOT_STARTED",
  flag_codes: ["report_no_lesion_image_lesion"],
  reviews: [],
  decisions: [],
  patient_report: null,
  publish_blockers: ["review_missing"],
};

afterEach(() => vi.restoreAllMocks());

async function show(state: ReviewState, data: Case = CASE) {
  vi.spyOn(api, "review").mockResolvedValue(state);
  await act(async () => {
    render(
      <I18nProvider lang="en">
        <ReviewPanel data={data} />
      </I18nProvider>,
    );
  });
}

test("the review sends the acknowledged flags, and publishing waits for the blockers", async () => {
  const add = vi.spyOn(api, "addReview").mockResolvedValue({ ...STATE, review_state: "REVIEWED" });
  await show(STATE);
  expect(screen.getByText("Save a review first.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Publish to the patient" })).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox", { name: "They disagree" }));
  fireEvent.change(screen.getByLabelText("Your interpretation"), { target: { value: "Reviewed" } });
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Save review" }));
  });
  expect(add).toHaveBeenCalledWith(7, {
    acknowledged_flags: ["report_no_lesion_image_lesion"],
    interpretation: "Reviewed",
    next_action: "none",
  });
});

test("a research case has no patient report", async () => {
  await show(STATE, { ...CASE, patient_id: null });
  expect(screen.queryByText("Report for the patient")).not.toBeInTheDocument();
});

test("a published report needs a reason for a correction", async () => {
  await show({
    ...STATE,
    review_state: "RELEASED",
    publish_blockers: [],
    patient_report: {
      status: "PUBLISHED",
      published_at: "2026-12-12T00:00:00Z",
      published_revision_no: 1,
      revisions: [{ id: 1, revision_no: 1, body: "Text", reason: null, created_at: "2026-12-12T00:00:00Z" }],
    },
  });
  fireEvent.change(screen.getByLabelText("Correction (a new revision)"), { target: { value: "New" } });
  expect(screen.getByRole("button", { name: "Save revision" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Reason for the correction"), { target: { value: "Typo" } });
  expect(screen.getByRole("button", { name: "Save revision" })).toBeEnabled();
});
