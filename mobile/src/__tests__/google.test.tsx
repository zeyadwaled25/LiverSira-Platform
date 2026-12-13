import { fireEvent, render, screen, waitFor } from "@testing-library/react-native";
import * as WebBrowser from "expo-web-browser";
import SignIn from "../app/sign-in";
import { AuthProvider } from "../lib/auth";
import { completeGoogle, readAnswer } from "../lib/googleSignIn";
import { I18nProvider } from "../lib/i18n";
import { storage, TOKEN_KEY } from "../lib/storage";

jest.mock("expo-web-browser", () => ({ openAuthSessionAsync: jest.fn() }));
jest.mock("expo-crypto", () => {
  const { createHash, randomBytes } = jest.requireActual("crypto");
  return {
    CryptoDigestAlgorithm: { SHA256: "SHA-256" },
    CryptoEncoding: { BASE64: "base64" },
    getRandomBytes: (n: number) => new Uint8Array(randomBytes(n)),
    digestStringAsync: async (_a: string, data: string) => createHash("sha256").update(data).digest("base64"),
  };
});
jest.mock("expo-router", () => ({ useLocalSearchParams: () => ({}), router: { replace: jest.fn() } }));

const USER = { id: 3, email: "g@x.org", full_name: "G", created_at: "2026-01-01", role: "DOCTOR" };
const CONFIG = { google: true, registration_open: true, patient_signup: true, remember_days: 30 };

function answer(status: number, body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

const fetchMock = jest.fn();
beforeEach(async () => {
  fetchMock.mockReset();
  globalThis.fetch = fetchMock as unknown as typeof fetch;
  await storage.remove(TOKEN_KEY);
});

function wrap() {
  return render(
    <I18nProvider lang="en">
      <AuthProvider>
        <SignIn />
      </AuthProvider>
    </I18nProvider>,
  );
}

test("signs in with Google: browser, ticket, then the verifier that started it", async () => {
  fetchMock.mockImplementation((url: string) => {
    if (url.endsWith("/api/auth/config")) return answer(200, CONFIG);
    if (url.endsWith("/api/auth/google/exchange")) return answer(200, { access_token: "gtok", token_type: "bearer", expires_in: 60, user: USER });
    return answer(200, USER);
  });
  (WebBrowser.openAuthSessionAsync as jest.Mock).mockResolvedValue({ type: "success", url: "liversira://auth?ticket=T9" });
  await wrap();
  await fireEvent.press(await screen.findByText("Continue with Google"));
  await waitFor(async () => expect(await storage.get(TOKEN_KEY)).toBe("gtok"));
  const [startUrl, back] = (WebBrowser.openAuthSessionAsync as jest.Mock).mock.calls[0];
  const query = new URLSearchParams(startUrl.split("?")[1]);
  expect(startUrl).toContain("/api/auth/google/start?");
  expect(query.get("role")).toBe("DOCTOR");
  expect(query.get("remember")).toBe("true");
  expect(query.get("return_to")).toBe(back);
  const exchange = fetchMock.mock.calls.find(([u]: [string]) => String(u).endsWith("/google/exchange"))!;
  const body = JSON.parse(exchange[1].body);
  expect(body.ticket).toBe("T9");
  const { createHash } = jest.requireActual("crypto");
  const challenge = createHash("sha256").update(body.verifier).digest("base64url");
  expect(query.get("challenge")).toBe(challenge);
});

test("a Google account of another type is named, with a button to its door", async () => {
  fetchMock.mockImplementation(() => answer(200, CONFIG));
  (WebBrowser.openAuthSessionAsync as jest.Mock).mockResolvedValue({
    type: "success",
    url: "liversira://auth?error=wrong_role&role=PATIENT",
  });
  await wrap();
  await fireEvent.press(await screen.findByText("Continue with Google"));
  expect(await screen.findByText(/This is a patient account/)).toBeTruthy();
  await fireEvent.press(screen.getByText("Switch to Patient"));
  expect(screen.queryByText(/This is a patient account/)).toBeNull();
});

test("closing the browser says nothing and leaves the screen usable", async () => {
  fetchMock.mockImplementation(() => answer(200, CONFIG));
  (WebBrowser.openAuthSessionAsync as jest.Mock).mockResolvedValue({ type: "cancel" });
  await wrap();
  await fireEvent.press(await screen.findByText("Continue with Google"));
  await waitFor(() => expect(screen.getByTestId("google").props.accessibilityState.busy).toBe(false));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("no Google button when the server has no Google sign-in, nor on the admin door", async () => {
  fetchMock.mockImplementation(() => answer(200, { ...CONFIG, google: false }));
  await wrap();
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  expect(screen.queryByText("Continue with Google")).toBeNull();
});

test("the password can be shown and hidden", async () => {
  fetchMock.mockImplementation(() => answer(200, CONFIG));
  await wrap();
  const input = await screen.findByTestId("password");
  expect(input.props.secureTextEntry).toBe(true);
  await fireEvent.press(screen.getByLabelText("Show password"));
  expect(screen.getByTestId("password").props.secureTextEntry).toBe(false);
});

test("reads the answer from a link's query or # part", () => {
  expect(readAnswer("liversira://auth?ticket=a%2Bb")).toEqual({ ticket: "a+b", error: undefined, role: undefined });
  expect(readAnswer("https://x.hf.space/app/auth#error=wrong_role&role=PATIENT")).toEqual({
    ticket: undefined,
    error: "wrong_role",
    role: "PATIENT",
  });
});

test("the same ticket is used once, even when the link arrives twice", async () => {
  await storage.set("liversira.google", JSON.stringify({ verifier: "v".repeat(43), remember: true, role: "DOCTOR", at: Date.now() }));
  fetchMock.mockImplementation(() => answer(200, { access_token: "t", token_type: "bearer", expires_in: 60, user: USER }));
  const [first, second] = await Promise.all([completeGoogle({ ticket: "SAME" }), completeGoogle({ ticket: "SAME" })]);
  expect(first.kind).toBe("signed-in");
  expect(second.kind).toBe("none");
  expect(fetchMock).toHaveBeenCalledTimes(1);
});
