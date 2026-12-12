import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError, homeFor, type Role } from "../api";
import { useAuth } from "../auth";
import { hasKey, useI18n } from "../i18n";
import { Disclaimer, LanguageSwitch } from "../components/Layout";
import Logo from "../components/Logo";
import { ShieldIcon, UserIcon, UsersIcon } from "../components/Icons";

type Door = "DOCTOR" | "PATIENT" | "SYSTEM_ADMIN";
const DOORS: { role: Door; icon: typeof UserIcon }[] = [
  { role: "DOCTOR", icon: UsersIcon },
  { role: "PATIENT", icon: UserIcon },
  { role: "SYSTEM_ADMIN", icon: ShieldIcon },
];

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
  // Each account type has its own door; administrators are never created here.
  const doors = signup ? DOORS.filter((d) => d.role !== "SYSTEM_ADMIN") : DOORS;
  const [role, setRole] = useState<Door>(() => {
    const asked = new URLSearchParams(location.search).get("as")?.toUpperCase();
    return (doors.find((d) => d.role === asked)?.role ?? "DOCTOR") as Door;
  });
  const from = (location.state as { from?: string } | null)?.from;
  // Go back where the user was going only if it is their own kind of screen.
  const target = (r: Role | undefined) => (from && from !== "/" && r === role ? from : homeFor(r));

  const hintKey = `auth.hint.${signup ? "signup" : "login"}.${role}`;
  if (user) return <Navigate to={homeFor(user.role)} replace />;

  // The API answers in English; show the common answers in the page's language.
  function authError(e: ApiError): string {
    if (!signup && e.status === 401) return t("auth.wrong");
    if (e.code === "wrong_role" && e.role && hasKey(`auth.wrongRole.${e.role}`)) return t(`auth.wrongRole.${e.role}`);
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
      const response = signup
        ? await api.register(email, name, password, role === "PATIENT" ? "PATIENT" : "DOCTOR")
        : await api.login(email, password, role);
      signIn(response);
      navigate(target(response.user.role), { replace: true });
    } catch (e) {
      setError(e instanceof ApiError ? authError(e) : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <main className="auth">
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
          <div className="role-tabs" role="radiogroup" aria-label={t("auth.accountType")}>
            {doors.map(({ role: r, icon: Icon }) => (
              <button
                key={r}
                type="button"
                role="radio"
                aria-checked={role === r}
                className={role === r ? "active" : ""}
                onClick={() => {
                  setRole(r);
                  setError(null);
                }}
              >
                <Icon size={18} />
                <span>{t(`auth.as.${r}`)}</span>
              </button>
            ))}
          </div>
          <p className="muted small role-hint">{hasKey(hintKey) ? t(hintKey) : null}</p>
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
          {!(role === "SYSTEM_ADMIN") && (
            <p className="muted small center">
              {signup ? (
                <>
                  {t("auth.haveAccount")} <Link to={`/login?as=${role.toLowerCase()}`}>{t("auth.signIn")}</Link>
                </>
              ) : (
                <>
                  {t("auth.newHere")} <Link to={`/signup?as=${role.toLowerCase()}`}>{t("auth.createAccount")}</Link>
                </>
              )}
            </p>
          )}
        </form>
      </main>
      <Disclaimer />
    </div>
  );
}
