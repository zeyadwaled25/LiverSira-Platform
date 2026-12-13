import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { api, ApiError, tokenStore } from "../api";
import { AuthProvider } from "../auth";
import { I18nProvider } from "../i18n";
import GoogleCallbackPage from "./GoogleCallbackPage";
import { challengeOf, pkcePair, readGoogleAnswer, takePendingGoogle } from "../googleSignIn";

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  sessionStorage.clear();
});

function Where() {
  const location = useLocation();
  return <p data-testid="where">{`${location.pathname}${location.search} ${JSON.stringify(location.state)}`}</p>;
}

function open(hash: string) {
  window.history.replaceState(null, "", `/auth/google${hash}`);
  render(
    <I18nProvider lang="en">
      <MemoryRouter initialEntries={["/auth/google"]}>
        <AuthProvider>
          <Routes>
            <Route path="/auth/google" element={<GoogleCallbackPage />} />
            <Route path="*" element={<Where />} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </I18nProvider>,
  );
}

function pending(extra: object = {}) {
  localStorage.setItem(
    "liversira.google",
    JSON.stringify({ verifier: "v".repeat(43), remember: true, role: "PATIENT", mode: "login", at: Date.now(), ...extra }),
  );
}

const USER = { id: 1, email: "a@b.c", full_name: "A", created_at: "", role: "PATIENT" as const };

it("trades the ticket and the verifier for a token, then goes home", async () => {
  pending();
  const exchange = vi
    .spyOn(api, "googleExchange")
    .mockResolvedValue({ access_token: "tok", token_type: "bearer", expires_in: 60, user: USER });
  vi.spyOn(api, "me").mockResolvedValue(USER);
  open("#ticket=T1");
  await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent("/care"));
  expect(exchange).toHaveBeenCalledWith("T1", "v".repeat(43));
  expect(localStorage.getItem("liversira.token")).toBe("tok");
  expect(localStorage.getItem("liversira.google")).toBeNull(); // used once
  expect(window.location.hash).toBe(""); // the ticket leaves the address
  tokenStore.clear();
});

it("goes back to the sign-in door with the reason when Google said no", async () => {
  pending({ mode: "signup" });
  open("#error=wrong_role&role=DOCTOR");
  await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent("/signup?as=patient"));
  expect(screen.getByTestId("where")).toHaveTextContent('"googleError":"wrong_role","googleRole":"DOCTOR"');
});

it("refuses a ticket this browser did not ask for", async () => {
  const exchange = vi.spyOn(api, "googleExchange");
  open("#ticket=T1");
  await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent('"googleError":"expired"'));
  expect(exchange).not.toHaveBeenCalled();
});

it("says so when the server refuses the ticket", async () => {
  pending();
  vi.spyOn(api, "googleExchange").mockRejectedValue(new ApiError(400, "used", "ticket_invalid"));
  open("#ticket=T1");
  await waitFor(() => expect(screen.getByTestId("where")).toHaveTextContent('"googleError":"expired"'));
});

it("makes a PKCE pair whose challenge is the SHA-256 of the verifier", async () => {
  const { verifier, challenge } = await pkcePair();
  expect(verifier).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(challenge).toBe(await challengeOf(verifier));
  // RFC 7636, appendix B.
  expect(await challengeOf("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")).toBe("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM");
  expect(readGoogleAnswer("#ticket=a&error=b&role=C")).toEqual({ ticket: "a", error: "b", role: "C" });
  localStorage.setItem("liversira.google", JSON.stringify({ verifier, at: Date.now() - 60 * 60 * 1000 }));
  expect(takePendingGoogle()).toBeNull(); // too old
});
