import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import type { ReactNode } from "react";
import SignIn from "../app/sign-in";
import { FlagBanner, ReportCard } from "../components/CaseParts";
import { ImageChecks } from "../components/ImageChecks";
import type { Case } from "../lib/api";
import { AuthProvider } from "../lib/auth";
import { storage, TOKEN_KEY } from "../lib/storage";
import { I18nProvider, type Lang } from "../lib/i18n";

function wrap(node: ReactNode, lang: Lang = "en") {
  return render(
    <I18nProvider lang={lang}>
      <AuthProvider>{node}</AuthProvider>
    </I18nProvider>,
  );
}

function answer(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

const fetchMock = jest.fn();
beforeEach(() => {
  fetchMock.mockReset();
  globalThis.fetch = fetchMock as unknown as typeof fetch;
});

test("sign in sends the chosen account type", async () => {
  fetchMock.mockImplementation((url: string) =>
    url.endsWith("/api/auth/login")
      ? answer(200, { access_token: "tok", token_type: "bearer", expires_in: 60, user: { id: 1, email: "p@x.org", full_name: "P", created_at: "2026-01-01", role: "PATIENT" } })
      : answer(200, { id: 1, email: "p@x.org", full_name: "P", created_at: "2026-01-01", role: "PATIENT" }),
  );
  await wrap(<SignIn />);
  await fireEvent.press(await screen.findByText("Patient"));
  await fireEvent.changeText(screen.getByTestId("email"), "p@x.org");
  await fireEvent.changeText(screen.getByTestId("password"), "secret123");
  await fireEvent.press(screen.getByTestId("submit"));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/\/api\/auth\/login$/), expect.anything()));
  const login = fetchMock.mock.calls.find(([u]: [string]) => String(u).endsWith("/api/auth/login"))!;
  expect(JSON.parse(login[1].body)).toEqual({ email: "p@x.org", password: "secret123", role: "PATIENT", remember: true });
  await waitFor(async () => expect(await storage.get(TOKEN_KEY)).toBe("tok"));
});

test("without Remember me the sign-in is not kept on the phone", async () => {
  await storage.remove(TOKEN_KEY);
  fetchMock.mockImplementation((url: string) =>
    url.endsWith("/api/auth/login")
      ? answer(200, { access_token: "short", token_type: "bearer", expires_in: 60, user: { id: 2, email: "d@x.org", full_name: "D", created_at: "2026-01-01", role: "DOCTOR" } })
      : answer(200, { id: 2, email: "d@x.org", full_name: "D", created_at: "2026-01-01", role: "DOCTOR" }),
  );
  await wrap(<SignIn />);
  await fireEvent.press(await screen.findByTestId("remember"));
  await fireEvent.changeText(screen.getByTestId("email"), "d@x.org");
  await fireEvent.changeText(screen.getByTestId("password"), "secret123");
  await fireEvent.press(screen.getByTestId("submit"));
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/\/api\/auth\/me$/), expect.anything()));
  const login = fetchMock.mock.calls.find(([u]: [string]) => String(u).endsWith("/api/auth/login"))!;
  expect(JSON.parse(login[1].body).remember).toBe(false);
  expect(await storage.get(TOKEN_KEY)).toBeNull();
});

test("a wrong account type is explained in Arabic", async () => {
  fetchMock.mockImplementation(() =>
    answer(403, { detail: { code: "wrong_role", role: "DOCTOR", message: "This is a doctor account." } }),
  );
  await wrap(<SignIn />, "ar");
  await fireEvent.press(await screen.findByText("مريض"));
  await fireEvent.changeText(screen.getByTestId("email"), "d@x.org");
  await fireEvent.changeText(screen.getByTestId("password"), "secret123");
  await fireEvent.press(screen.getByTestId("submit"));
  expect(await screen.findByText(/حساب طبيب/)).toBeTruthy();
});

test("sign-up refuses a weak password before asking the server", async () => {
  await wrap(<SignIn />);
  await fireEvent.press(await screen.findByText("Create an account"));
  await fireEvent.changeText(screen.getByLabelText("Full name"), "Dana");
  await fireEvent.changeText(screen.getByTestId("email"), "d@x.org");
  await fireEvent.changeText(screen.getByTestId("password"), "short");
  await fireEvent.press(screen.getByTestId("submit"));
  expect(await screen.findByText("Use at least 8 characters, with a letter and a digit.")).toBeTruthy();
  expect(fetchMock).not.toHaveBeenCalledWith(expect.stringMatching(/register/), expect.anything());
});

test("image checks show a refused Doppler image", async () => {
  await wrap(
    <ImageChecks
      onRetry={() => {}}
      state={{
        kind: "done",
        result: {
          ok: false,
          width: 640,
          height: 480,
          format: "PNG",
          checks: [
            { id: "file", status: "pass", heuristic: false, value: null, message: "" },
            { id: "colour", status: "fail", heuristic: false, value: 0.2, message: "" },
          ],
        },
      }}
    />,
  );
  expect(screen.getByText(/looks like a Doppler or CEUS image/)).toBeTruthy();
  expect(screen.getByText("Not accepted")).toBeTruthy();
  expect(screen.getByText("PNG image, 640 × 480 pixels.")).toBeTruthy();
});

const c4: Case = {
  id: 4,
  created_at: "2026-01-01T10:00:00",
  same_exam: true,
  compared: true,
  image: { status: "ok", label: "HCC-like", message: "", note: null, model_details: "v1", input_name: "c4.png", result: {} as never },
  report: {
    status: "ok",
    text: "FINDINGS: No focal liver lesion.",
    fields_shown: true,
    lesion_mentioned: { state: "stated_absent", value: "No", quote: { text: "No focal liver lesion.", start: 10, end: 32 }, source: "parser" },
    lesion_count: { state: "not_shown", value: null, quote: null, label: "" },
    pipeline_flags: [],
    model_details: "",
    result: {} as never,
  },
  flags: [
    { code: "report_no_lesion_image_lesion", field: "lesion_mentioned", field_name: "Lesion mentioned", message: "m", pipeline_code: null },
  ],
  notes: {},
};

test("case review: the C4 flag is spelled out and the field shows the report's sentence", async () => {
  await wrap(
    <>
      <FlagBanner data={c4} />
      <ReportCard data={c4} />
    </>,
  );
  expect(screen.getByText(/1 review flag:|Review flag:/)).toBeTruthy();
  expect(screen.getByTestId("lesion-mentioned")).toHaveTextContent("The report states there is no lesion");
  expect(screen.getByText("“No focal liver lesion.”")).toBeTruthy();
  expect(screen.getByTestId("evidence")).toHaveTextContent("No focal liver lesion.");
});
