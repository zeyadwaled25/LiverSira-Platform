import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { CaseDraftProvider } from "../caseDraft";
import NewCasePage, { WRONG_FILE } from "./NewCasePage";

beforeAll(() => {
  URL.createObjectURL = vi.fn(() => "blob:preview");
  URL.revokeObjectURL = vi.fn();
});

function setup() {
  render(
    <MemoryRouter>
      <CaseDraftProvider>
        <NewCasePage />
      </CaseDraftProvider>
    </MemoryRouter>,
  );
}

test("Analyse waits for an image, and the same-examination box for a report", () => {
  setup();
  expect(screen.getByRole("button", { name: "Analyse" })).toBeDisabled();
  expect(screen.getByText("Add an image first.")).toBeInTheDocument();
  expect(screen.getByRole("checkbox")).toBeDisabled();

  const png = new File([new Uint8Array([1, 2, 3])], "scan.png", { type: "image/png" });
  fireEvent.change(screen.getByTestId("image-input"), { target: { files: [png] } });
  expect(screen.getByRole("button", { name: "Analyse" })).toBeEnabled();
  expect(screen.getByAltText("The selected ultrasound image")).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText("Paste the report text, or upload a .txt file"), {
    target: { value: "FINDINGS: normal liver." },
  });
  expect(screen.getByRole("checkbox")).toBeEnabled();
});

test("a file that is not a JPG or PNG is refused", () => {
  setup();
  const gif = new File([new Uint8Array([1])], "scan.gif", { type: "image/gif" });
  fireEvent.change(screen.getByTestId("image-input"), { target: { files: [gif] } });
  expect(screen.getByRole("alert")).toHaveTextContent(WRONG_FILE);
  expect(screen.getByRole("button", { name: "Analyse" })).toBeDisabled();
});
