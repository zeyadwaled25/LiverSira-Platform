import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { api, ApiError } from "../api";
import { AuthProvider } from "../auth";
import { I18nProvider } from "../i18n";
import AuthPage from "./AuthPage";

afterEach(() => vi.restoreAllMocks());

function setup(mode: "login" | "signup", lang: "en" | "ar" = "ar") {
  render(
    <I18nProvider lang={lang}>
      <MemoryRouter>
        <AuthProvider>
          <AuthPage mode={mode} />
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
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
