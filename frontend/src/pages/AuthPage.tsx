import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { Disclaimer, LanguageSwitch } from "../components/Layout";
import Logo from "../components/Logo";

export default function AuthPage({ mode }: { mode: "login" | "signup" }) {
  const { user, signIn } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const signup = mode === "signup";
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (user) return <Navigate to={from} replace />;

  // The API answers in English; show the common answers in the page's language.
  function authError(e: ApiError): string {
    if (!signup && e.status === 401) return t("auth.wrong");
    if (signup && e.status === 409) return t("auth.exists");
    if (e.status === 422 && /email/i.test(e.message)) return t("auth.badEmail");
    return e.message;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    if (signup && (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password))) {
      setError(t("auth.weak"));
      return;
    }
    setBusy(true);
    try {
      const response = signup ? await api.register(email, name, password) : await api.login(email, password);
      signIn(response);
      navigate(from, { replace: true });
    } catch (e) {
      setError(e instanceof ApiError ? authError(e) : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <Disclaimer />
      <div className="auth">
        <div className="auth-side">
          <div className="brand">
            <Logo size={36} />
            <span dir="ltr">LiverSira AI</span>
            <span className="badge">{t("app.badge")}</span>
            <LanguageSwitch />
          </div>
          <p>{t("auth.intro")}</p>
          <ul>
            <li>{t("auth.point1")}</li>
            <li>{t("auth.point2")}</li>
            <li>{t("auth.point3")}</li>
          </ul>
        </div>
        <form className="card auth-form" onSubmit={submit} noValidate>
          <h1>{signup ? t("auth.createAccount") : t("auth.signIn")}</h1>
          {signup && (
            <label>
              {t("auth.name")}
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                autoComplete="name"
                maxLength={120}
              />
            </label>
          )}
          <label>
            {t("auth.email")}
            <input
              type="email"
              dir="ltr"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
          </label>
          <label>
            {t("auth.password")}
            <input
              type="password"
              dir="ltr"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete={signup ? "new-password" : "current-password"}
            />
            {signup && <span className="hint">{t("auth.passwordHint")}</span>}
          </label>
          {error && (
            <div className="banner flag" role="alert">
              {error}
            </div>
          )}
          <button className="btn primary" disabled={busy}>
            {busy ? t("auth.wait") : signup ? t("auth.create") : t("auth.signIn")}
          </button>
          <p className="muted small center">
            {signup ? (
              <>
                {t("auth.haveAccount")} <Link to="/login">{t("auth.signIn")}</Link>
              </>
            ) : (
              <>
                {t("auth.newHere")} <Link to="/signup">{t("auth.createAccount")}</Link>
              </>
            )}
          </p>
        </form>
      </div>
    </div>
  );
}
