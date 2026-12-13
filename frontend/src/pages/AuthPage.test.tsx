import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api, ApiError, tokenStore } from "../api";
import * as google from "../googleSignIn";
import { AuthProvider } from "../auth";
import { I18nProvider } from "../i18n";
import AuthPage from "./AuthPage";

afterEach(() => vi.restoreAllMocks());

function setup(mode: "login" | "signup", lang: "en" | "ar" = "ar", role?: string) {
  render(
    <I18nProvider lang={lang}>
      <MemoryRouter>
        <AuthProvider>
          <AuthPage mode={mode} />
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
  if (role) fireEvent.click(screen.getByRole("radio", { name: role }));
  const form = document.querySelector("form")!;
  const set = (selector: string, value: string) => {
    const input = form.querySelector(selector);
    if (input) fireEvent.change(input, { target: { value } });
  };
  set("input[autocomplete=name]", "Dana");
  set("input[type=email]", "dana@example.com");
  set("input[type=password]", "secret123");
  fireEvent.submit(form);
}

it("shows a wrong sign-in in the page's language, not the API's English", async () => {
  vi.spyOn(api, "login").mockRejectedValue(new ApiError(401, "Wrong e-mail or password"));
  setup("login");
  expect(await screen.findByRole("alert")).toHaveTextContent("البريد الإلكتروني أو كلمة المرور غير صحيحة");
});

it("says an e-mail is taken, in Arabic", async () => {
  vi.spyOn(api, "register").mockRejectedValue(new ApiError(409, "An account with this e-mail already exists"));
  setup("signup");
  expect(await screen.findByRole("alert")).toHaveTextContent("يوجد حساب بهذا البريد الإلكتروني بالفعل");
});

it("explains an e-mail the API refuses instead of showing the validator's message", async () => {
  vi.spyOn(api, "register").mockRejectedValue(
    new ApiError(422, "email: value is not a valid email address: The part after the @-sign is not valid."),
  );
  setup("signup", "en");
  expect(await screen.findByRole("alert")).toHaveTextContent("Enter a valid e-mail address");
});

it("sends the chosen account type, and names the right one when it does not match", async () => {
  const login = vi
    .spyOn(api, "login")
    .mockRejectedValue(new ApiError(403, "This is a patient account.", "wrong_role", "PATIENT"));
  setup("login", "en", "Admin");
  expect(login).toHaveBeenCalledWith("dana@example.com", "secret123", "SYSTEM_ADMIN", true);
  expect(await screen.findByRole("alert")).toHaveTextContent("This is a patient account. Choose “Patient” above");
});

it("offers no administrator sign-up, and creates a patient account from the patient door", async () => {
  const register = vi.spyOn(api, "register").mockReturnValue(new Promise(() => {}));
  setup("signup", "en", "Patient");
  expect(screen.queryByRole("radio", { name: "Admin" })).not.toBeInTheDocument();
  expect(register).toHaveBeenCalledWith("dana@example.com", "Dana", "secret123", "PATIENT", true);
});

const GOOGLE_ON = { google: true, registration_open: true, patient_signup: true, remember_days: 30 };

function renderPage(mode: "login" | "signup", path = `/${mode}`, state?: unknown) {
  return render(
    <I18nProvider lang="en">
      <MemoryRouter initialEntries={[{ pathname: path.split("?")[0], search: path.split("?")[1] ?? "", state }]}>
        <AuthProvider>
          <AuthPage mode={mode} />
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
}

it("offers Google sign-in when the server has it, but not on the administrator door", async () => {
  vi.spyOn(api, "authConfig").mockResolvedValue(GOOGLE_ON);
  renderPage("login");
  expect(await screen.findByRole("button", { name: "Continue with Google" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("radio", { name: "Admin" }));
  expect(screen.queryByRole("button", { name: "Continue with Google" })).not.toBeInTheDocument();
});

it("hides Google when the server does not have it", async () => {
  const config = vi.spyOn(api, "authConfig").mockResolvedValue({ ...GOOGLE_ON, google: false });
  renderPage("signup");
  await waitFor(() => expect(config).toHaveBeenCalled());
  expect(screen.queryByRole("button", { name: /Google/ })).not.toBeInTheDocument();
});

it("starts Google with the door's account type and Remember me", async () => {
  vi.spyOn(api, "authConfig").mockResolvedValue(GOOGLE_ON);
  const start = vi.spyOn(google, "startGoogleSignIn").mockResolvedValue();
  renderPage("signup", "/signup?as=patient");
  fireEvent.click(screen.getByRole("checkbox", { name: /Remember me/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Sign up with Google" }));
  expect(start).toHaveBeenCalledWith({ role: "PATIENT", remember: false, mode: "signup", from: undefined });
});

it("shows and hides the password, and checks the rules while signing up", () => {
  renderPage("signup");
  const input = document.querySelector("input[autocomplete=new-password]") as HTMLInputElement;
  expect(input.type).toBe("password");
  fireEvent.click(screen.getByRole("button", { name: "Show password" }));
  expect(input.type).toBe("text");
  fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
  expect(input.type).toBe("password");
  fireEvent.change(input, { target: { value: "abc" } });
  const rules = Array.from(document.querySelectorAll(".password-rules li"));
  expect(rules.map((r) => r.className)).toEqual(["", "ok", ""]);
});

it("offers to switch to the right door when the account is of another type", async () => {
  vi.spyOn(api, "login").mockRejectedValue(new ApiError(403, "patient", "wrong_role", "PATIENT"));
  setup("login", "en");
  fireEvent.click(await screen.findByRole("button", { name: "Switch to Patient" }));
  expect(screen.getByRole("radio", { name: "Patient" })).toHaveAttribute("aria-checked", "true");
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

it("tells a Google account's owner to use Google instead of a wrong-password message", async () => {
  vi.spyOn(api, "login").mockRejectedValue(new ApiError(401, "Google", "use_google"));
  setup("login", "en");
  expect(await screen.findByRole("alert")).toHaveTextContent("This account signs in with Google");
});

it("explains why Google did not finish when it comes back with an error", async () => {
  renderPage("login", "/login?as=doctor", { googleError: "wrong_role", googleRole: "PATIENT" });
  expect(await screen.findByRole("alert")).toHaveTextContent("This is a patient account");
  expect(screen.getByRole("button", { name: "Switch to Patient" })).toBeInTheDocument();
});

it("keeps a sign-in without Remember me to this browser session only", async () => {
  const login = vi.spyOn(api, "login").mockResolvedValue({
    access_token: "tok",
    token_type: "bearer",
    expires_in: 60,
    user: { id: 1, email: "a@b.c", full_name: "A", created_at: "", role: "DOCTOR" },
  });
  vi.spyOn(api, "me").mockReturnValue(new Promise(() => {}));
  renderPage("login");
  fireEvent.click(screen.getByRole("checkbox", { name: /Remember me/ }));
  const form = document.querySelector("form")!;
  fireEvent.change(form.querySelector("input[type=email]")!, { target: { value: "a@b.c" } });
  fireEvent.change(form.querySelector("input[type=password]")!, { target: { value: "secret123" } });
  fireEvent.submit(form);
  await waitFor(() => expect(login).toHaveBeenCalledWith("a@b.c", "secret123", "DOCTOR", false));
  await waitFor(() => expect(sessionStorage.getItem("liversira.token")).toBe("tok"));
  expect(localStorage.getItem("liversira.token")).toBeNull();
  tokenStore.clear();
});
