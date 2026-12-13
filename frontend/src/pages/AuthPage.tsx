import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError, homeFor, type AuthConfig, type Role } from "../api";
import { useAuth } from "../auth";
import { startGoogleSignIn } from "../googleSignIn";
import { hasKey, useI18n, type Key } from "../i18n";
import { Disclaimer, LanguageSwitch } from "../components/Layout";
import Logo from "../components/Logo";
import { CheckIcon, EyeIcon, EyeOffIcon, GoogleIcon, ShieldIcon, UserIcon, UsersIcon } from "../components/Icons";

type Door = "DOCTOR" | "PATIENT" | "SYSTEM_ADMIN";
const DOORS: { role: Door; icon: typeof UserIcon }[] = [
  { role: "DOCTOR", icon: UsersIcon },
  { role: "PATIENT", icon: UserIcon },
  { role: "SYSTEM_ADMIN", icon: ShieldIcon },
];

/** The password rules, shown as a live checklist while signing up (the server checks the same). */
export const PASSWORD_RULES: { key: Key; ok: (p: string) => boolean }[] = [
  { key: "auth.rule.length", ok: (p) => p.length >= 8 },
  { key: "auth.rule.letter", ok: (p) => /\p{L}/u.test(p) },
  { key: "auth.rule.digit", ok: (p) => /\d/.test(p) },
];
export const strongEnough = (p: string) => PASSWORD_RULES.every((r) => r.ok(p));

/** A password box with a show/hide button and a Caps Lock note. */
export function PasswordInput({
  value,
  onChange,
  autoComplete,
  id,
  describedBy,
}: {
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
  id?: string;
  describedBy?: string;
}) {
  const { t } = useI18n();
  const [shown, setShown] = useState(false);
  const [caps, setCaps] = useState(false);
  const checkCaps = (e: KeyboardEvent<HTMLInputElement>) => setCaps(e.getModifierState?.("CapsLock") ?? false);
  return (
    <>
      <span className="password-box">
        <input
          id={id}
          type={shown ? "text" : "password"}
          dir="ltr"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyUp={checkCaps}
          onKeyDown={checkCaps}
          onBlur={() => setCaps(false)}
          required
          autoComplete={autoComplete}
          autoCapitalize="off"
          spellCheck={false}
          aria-describedby={describedBy}
        />
        <button
          type="button"
          className="reveal"
          onClick={() => setShown(!shown)}
          aria-label={shown ? t("auth.hidePassword") : t("auth.showPassword")}
          aria-pressed={shown}
          title={shown ? t("auth.hidePassword") : t("auth.showPassword")}
        >
          {shown ? <EyeOffIcon size={18} /> : <EyeIcon size={18} />}
        </button>
      </span>
      {caps && (
        <span className="hint caps" role="status">
          {t("auth.capsLock")}
        </span>
      )}
    </>
  );
}

/** "Continue with Google", in Google's own look (white button, coloured G). */
export function GoogleButton({ onClick, busy, label }: { onClick: () => void; busy: boolean; label: string }) {
  return (
    <button type="button" className="btn google-btn" onClick={onClick} disabled={busy}>
      {busy ? <span className="spinner small" aria-hidden="true" /> : <GoogleIcon size={18} />}
      <span>{label}</span>
    </button>
  );
}

export default function AuthPage({ mode }: { mode: "login" | "signup" }) {
  const { user, signIn } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const routeState = location.state as { from?: string; googleError?: string; googleRole?: string } | null;
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  // An account of another type: offer to switch to its door in one click.
  const [otherDoor, setOtherDoor] = useState<Door | null>(null);
  const [busy, setBusy] = useState(false);
  const [googleBusy, setGoogleBusy] = useState(false);
  const signup = mode === "signup";
  // Each account type has its own door; administrators are never created here, and patients only
  // when this server lets them sign up.
  const doors = signup
    ? DOORS.filter((d) => d.role !== "SYSTEM_ADMIN" && (d.role !== "PATIENT" || config?.patient_signup !== false))
    : DOORS;
  const [role, setRole] = useState<Door>(() => {
    const asked = new URLSearchParams(location.search).get("as")?.toUpperCase();
    return (DOORS.find((d) => d.role === asked && !(signup && d.role === "SYSTEM_ADMIN"))?.role ?? "DOCTOR") as Door;
  });
  const from = routeState?.from;
  // Go back where the user was going only if it is their own kind of screen.
  const target = (r: Role | undefined) => (from && from !== "/" && r === role ? from : homeFor(r));

  useEffect(() => {
    let live = true;
    api
      .authConfig()
      .then((c) => live && setConfig(c))
      .catch(() => live && setConfig(null));
    return () => {
      live = false;
    };
  }, []);

  // Back from Google with a reason it did not work (GoogleCallbackPage, or the server's own redirect).
  useEffect(() => {
    const fromHash = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    const code = routeState?.googleError ?? fromHash.get("error");
    if (!code) return;
    if (fromHash.get("error")) window.history.replaceState(window.history.state, "", location.pathname + location.search);
    const accountRole = (routeState?.googleRole ?? fromHash.get("role")) as Door | null;
    const roleKey = `auth.wrongRole.${accountRole}`;
    const codeKey = `auth.google.${code}`;
    if (code === "wrong_role" && accountRole && hasKey(roleKey)) {
      setError(t(roleKey));
      setOtherDoor(accountRole);
    } else {
      setError(hasKey(codeKey) ? t(codeKey) : t("auth.google.expired"));
    }
    // Shown once, when the page opens with it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // A door this server does not offer for sign-up (patients, when they are off) falls back to Doctor.
  const patientsOff = signup && config?.patient_signup === false;
  useEffect(() => {
    if (patientsOff) setRole((r) => (r === "PATIENT" ? "DOCTOR" : r));
  }, [patientsOff]);

  const hintKey = `auth.hint.${signup ? "signup" : "login"}.${role}`;
  if (user) return <Navigate to={homeFor(user.role)} replace />;

  // The API answers in English; show the common answers in the page's language.
  function authError(e: ApiError): string {
    if (e.code === "use_google") return t("auth.useGoogle");
    if (!signup && e.status === 401) return t("auth.wrong");
    const roleKey = `auth.wrongRole.${e.role}`;
    if (e.code === "wrong_role" && e.role && hasKey(roleKey)) {
      setOtherDoor(e.role as Door);
      return t(roleKey);
    }
    if (signup && e.status === 409) return t("auth.exists");
    if (e.status === 422 && /email/i.test(e.message)) return t("auth.badEmail");
    if (e.status === 429) return t("auth.tooMany");
    if (e.status === 0) return t("auth.offline");
    return e.message;
  }

  function pick(r: Door) {
    setRole(r);
    setError(null);
    setOtherDoor(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setOtherDoor(null);
    if ((signup && !name.trim()) || !email.trim() || !password) {
      setError(t("auth.fillAll"));
      return;
    }
    if (signup && !strongEnough(password)) {
      setError(t("auth.weak"));
      return;
    }
    setBusy(true);
    try {
      const response = signup
        ? await api.register(email.trim(), name.trim(), password, role === "PATIENT" ? "PATIENT" : "DOCTOR", remember)
        : await api.login(email.trim(), password, role, remember);
      signIn(response, remember);
      navigate(target(response.user.role), { replace: true });
    } catch (e) {
      setError(e instanceof ApiError ? authError(e) : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  async function google() {
    if (role === "SYSTEM_ADMIN") return;
    setError(null);
    setGoogleBusy(true);
    try {
      await startGoogleSignIn({ role, remember, mode, from });
      // In a frame the sign-in goes on in a new tab: this page stays usable.
      setTimeout(() => setGoogleBusy(false), 4000);
    } catch {
      setGoogleBusy(false);
      setError(t("common.error"));
    }
  }

  const showGoogle = !!config?.google && role !== "SYSTEM_ADMIN";
  const rules = signup && password.length > 0;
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
                onClick={() => pick(r)}
              >
                <Icon size={18} />
                <span>{t(`auth.as.${r}`)}</span>
              </button>
            ))}
          </div>
          <p className="muted small role-hint">{hasKey(hintKey) ? t(hintKey) : null}</p>
          {showGoogle && (
            <>
              <GoogleButton
                onClick={google}
                busy={googleBusy}
                label={signup ? t("auth.google.signup") : t("auth.google.continue")}
              />
              <div className="or-line" role="separator">
                <span>{t("auth.orEmail")}</span>
              </div>
            </>
          )}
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
              inputMode="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete={signup ? "email" : "username"}
              autoCapitalize="off"
              spellCheck={false}
            />
          </label>
          <label>
            {t("auth.password")}
            <PasswordInput
              value={password}
              onChange={setPassword}
              autoComplete={signup ? "new-password" : "current-password"}
              describedBy={signup ? "password-rules" : undefined}
            />
            {signup && !rules && (
              <span className="hint" id="password-rules">
                {t("auth.passwordHint")}
              </span>
            )}
            {rules && (
              <ul className="password-rules" id="password-rules" aria-live="polite">
                {PASSWORD_RULES.map((rule) => {
                  const ok = rule.ok(password);
                  return (
                    <li key={rule.key} className={ok ? "ok" : ""}>
                      <span className="tick" aria-hidden="true">
                        {ok ? <CheckIcon size={12} /> : null}
                      </span>
                      {t(rule.key)}
                      <span className="sr-only">{ok ? ` (${t("auth.rule.met")})` : ""}</span>
                    </li>
                  );
                })}
              </ul>
            )}
          </label>
          <label className="remember-row">
            <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
            <span>
              {t("auth.remember")}
              <span className="hint block">{t("auth.rememberHint")}</span>
            </span>
          </label>
          {error && (
            <div className="banner flag auth-error" role="alert">
              <span>{error}</span>
              {otherDoor && otherDoor !== role && doors.some((d) => d.role === otherDoor) && (
                <button type="button" className="btn small" onClick={() => pick(otherDoor)}>
                  {t("auth.switchTo", { role: t(`auth.as.${otherDoor}`) })}
                </button>
              )}
            </div>
          )}
          <button className="btn primary" disabled={busy}>
            {busy ? t("auth.wait") : signup ? t("auth.create") : t("auth.signIn")}
          </button>
          {role !== "SYSTEM_ADMIN" && (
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
