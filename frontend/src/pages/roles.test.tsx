import { act, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api, tokenStore, type User } from "../api";
import App from "../App";
import { AuthProvider } from "../auth";
import { CaseDraftProvider } from "../caseDraft";
import { I18nProvider } from "../i18n";

const base: User = { id: 1, email: "a@example.com", full_name: "A", created_at: "2026-12-12T00:00:00Z" };

afterEach(() => {
  vi.restoreAllMocks();
  tokenStore.clear();
});

async function renderAs(user: User, path = "/") {
  tokenStore.set("token");
  vi.spyOn(api, "me").mockResolvedValue(user);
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
  });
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

test("a system administrator gets the admin screens and no case screens", async () => {
  await renderAs({ ...base, role: "SYSTEM_ADMIN" });
  expect(screen.getByRole("heading", { name: "Administration" })).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "New case" })).not.toBeInTheDocument();
  expect(screen.getByText("No doctor is waiting for review.")).toBeInTheDocument();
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
  expect(screen.getByRole("heading", { name: "New case" })).toBeInTheDocument();
});

test("the account page signs out everywhere", async () => {
  const logout = vi.spyOn(api, "logout").mockResolvedValue(undefined);
  await renderAs({ ...base, role: "DOCTOR" }, "/account");
  await act(async () => {
    fireEvent.click(screen.getAllByRole("button", { name: "Sign out on every device" })[0]);
  });
  expect(logout).toHaveBeenCalled();
});
