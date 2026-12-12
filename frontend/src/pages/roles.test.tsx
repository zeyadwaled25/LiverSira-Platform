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

test("a verified doctor adds a synthetic patient only after ticking the synthetic box", async () => {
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
  expect(button).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox"));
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
