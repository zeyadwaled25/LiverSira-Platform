import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useNavigate } from "react-router-dom";
import { api, type ImageValidation } from "../api";
import { AuthProvider } from "../auth";
import { CaseDraftProvider } from "../caseDraft";
import { I18nProvider } from "../i18n";
import NewCasePage from "./NewCasePage";

const pass = (id: string, heuristic = false) => ({ id, status: "pass", heuristic, value: null, message: "" });
const GOOD: ImageValidation = {
  ok: true,
  width: 640,
  height: 480,
  format: "PNG",
  checks: [
    pass("file"),
    pass("resolution"),
    pass("colour"),
    pass("sharpness", true),
    pass("exposure", true),
    { id: "layout", status: "warn", heuristic: true, value: 0.01, message: "" },
    { id: "liver", status: "warn", heuristic: true, value: null, message: "" },
  ] as ImageValidation["checks"],
};
const DOPPLER: ImageValidation = {
  ...GOOD,
  ok: false,
  checks: GOOD.checks.map((c) => (c.id === "colour" ? { ...c, status: "fail" } : c)),
};

beforeAll(() => {
  URL.createObjectURL = vi.fn(() => "blob:preview");
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => vi.restoreAllMocks());

function setup() {
  render(
    <I18nProvider lang="en">
      <MemoryRouter>
        <AuthProvider>
          <CaseDraftProvider>
            <NewCasePage />
          </CaseDraftProvider>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
}

const png = () => new File([new Uint8Array([1, 2, 3])], "scan.png", { type: "image/png" });
const analyse = () => screen.getByRole("button", { name: "Analyse" });

test("analysis waits only for the image checks: nothing has to be ticked", async () => {
  let finish: (v: ImageValidation) => void = () => {};
  vi.spyOn(api, "validateImage").mockReturnValue(new Promise((resolve) => (finish = resolve)));
  setup();
  expect(analyse()).toBeDisabled();
  expect(screen.getByText("Add an image first.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Choose file/ })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Take a photo/ })).toBeInTheDocument();

  fireEvent.change(screen.getByTestId("image-input"), { target: { files: [png()] } });
  expect(screen.getByText("Checking the image before analysis…")).toBeInTheDocument();
  expect(screen.getByText("Wait for the image checks to finish.")).toBeInTheDocument();
  expect(analyse()).toBeDisabled();

  await act(async () => finish(GOOD));
  expect(screen.getByText("Checks finished.")).toBeInTheDocument();
  expect(screen.getByText(/looks zoomed or cropped/)).toBeInTheDocument();
  expect(screen.getAllByText("Heuristic").length).toBeGreaterThan(0);
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
  expect(screen.getByText(/removed by rules, in English and Arabic/)).toBeInTheDocument();
  // Never presented as a safe image: text printed on the scan is not checked.
  expect(screen.getByText(/text printed on the image itself .* is not removed or checked/)).toBeInTheDocument();
  expect(analyse()).toBeEnabled();
});

test("a Doppler image is refused before analysis", async () => {
  vi.spyOn(api, "validateImage").mockResolvedValue(DOPPLER);
  setup();
  await act(async () => {
    fireEvent.change(screen.getByTestId("image-input"), { target: { files: [png()] } });
  });
  expect(screen.getByText(/looks like a Doppler or CEUS image/)).toBeInTheDocument();
  expect(screen.getByText("Not accepted")).toBeInTheDocument();
  expect(screen.getByText("This image cannot be analysed. Choose another one.")).toBeInTheDocument();
  expect(analyse()).toBeDisabled();
});

test("an image can be pasted, and a file that is not a JPG or PNG is refused", async () => {
  vi.spyOn(api, "validateImage").mockResolvedValue(GOOD);
  setup();
  const gif = new File([new Uint8Array([1])], "scan.gif", { type: "image/gif" });
  fireEvent.change(screen.getByTestId("image-input"), { target: { files: [gif] } });
  expect(screen.getByRole("alert")).toHaveTextContent("This file could not be used. Upload a JPG or PNG image.");

  const paste = new Event("paste") as Event & { clipboardData: unknown };
  paste.clipboardData = { files: [png()] };
  await act(async () => {
    window.dispatchEvent(paste);
  });
  expect(screen.getByAltText("Selected image")).toBeInTheDocument();
  expect(api.validateImage).toHaveBeenCalled();
});

test("a report is compared as the same examination unless the doctor says it is not", async () => {
  vi.spyOn(api, "validateImage").mockResolvedValue(GOOD);
  const create = vi.spyOn(api, "createCase").mockReturnValue(new Promise(() => {}));
  setup();
  await act(async () => {
    fireEvent.change(screen.getByTestId("image-input"), { target: { files: [png()] } });
  });
  expect(screen.getByText("No report: only the image is analysed.")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/report/i, { selector: "textarea" }), {
    target: { value: "FINDINGS: one lesion." },
  });
  expect(
    screen.getByText(/does not check that the image and the report are from the same patient/),
  ).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Not the same examination?" }));
  expect(screen.getByText(/shown separately/)).toBeInTheDocument();
  await act(async () => {
    fireEvent.click(analyse());
  });
  expect(create).toHaveBeenCalledWith(expect.any(File), "FINDINGS: one lesion.", false, null, expect.any(AbortSignal));
});

test("once the case is saved, the next New case starts empty", async () => {
  vi.spyOn(api, "validateImage").mockResolvedValue(GOOD);
  vi.spyOn(api, "createCase").mockResolvedValue({ id: 7 } as Awaited<ReturnType<typeof api.createCase>>);
  function Saved() {
    const navigate = useNavigate();
    return (
      <button type="button" onClick={() => navigate("/")}>
        New case
      </button>
    );
  }
  render(
    <I18nProvider lang="en">
      <MemoryRouter>
        <AuthProvider>
          <CaseDraftProvider>
            <Routes>
              <Route path="/" element={<NewCasePage />} />
              <Route path="/cases/:id" element={<Saved />} />
            </Routes>
          </CaseDraftProvider>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
  await act(async () => fireEvent.change(screen.getByTestId("image-input"), { target: { files: [png()] } }));
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "IMPRESSION: lesion." } });
  await act(async () => fireEvent.click(analyse()));
  await act(async () => fireEvent.click(screen.getByRole("button", { name: "New case" })));
  expect(screen.getByText("Add an image first.")).toBeInTheDocument();
  expect(screen.queryByText("scan.png")).not.toBeInTheDocument();
  expect(screen.getByRole("textbox")).toHaveValue("");
});
