import { useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, homeFor } from "../api";
import { useAuth } from "../auth";
import { readGoogleAnswer, takePendingGoogle } from "../googleSignIn";
import { useI18n } from "../i18n";
import Logo from "../components/Logo";

/** Where a Google sign-in comes back (/auth/google#ticket=… or #error=…): trade the ticket for a token
 * and go to the user's home, or go back to the sign-in page with the reason. */
export default function GoogleCallbackPage() {
  const { signIn } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return; // React's development double effect: the ticket works only once.
    started.current = true;
    const answer = readGoogleAnswer(window.location.hash);
    const pending = takePendingGoogle();
    // The ticket must not stay in the address or the history.
    window.history.replaceState(null, "", window.location.pathname);
    const back = (error: string, role?: string) =>
      navigate(`/${pending?.mode === "signup" ? "signup" : "login"}?as=${(pending?.role ?? "DOCTOR").toLowerCase()}`, {
        replace: true,
        state: { googleError: error, googleRole: role, from: pending?.from },
      });
    if (!answer.ticket) {
      back(answer.error ?? "expired", answer.role);
      return;
    }
    if (!pending) {
      back("expired");
      return;
    }
    api
      .googleExchange(answer.ticket, pending.verifier)
      .then((response) => {
        signIn(response, pending.remember);
        const from = pending.from && pending.from !== "/" ? pending.from : null;
        navigate(from ?? homeFor(response.user.role), { replace: true });
      })
      .catch((e) => back(e instanceof ApiError && e.status === 403 ? "suspended" : "expired"));
  }, [navigate, signIn]);

  return (
    <div className="auth-page">
      <main className="google-wait" aria-live="polite">
        <Logo size={40} />
        <span className="spinner" aria-hidden="true" />
        <p>{t("auth.google.finishing")}</p>
      </main>
    </div>
  );
}
