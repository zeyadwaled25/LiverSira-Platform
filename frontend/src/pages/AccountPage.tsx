import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, tokenStore, type DoctorProfile } from "../api";
import { VerifiedIcon } from "../components/Icons";
import { initials } from "../components/UserMenu";
import { useAuth } from "../auth";
import { hasKey, useI18n } from "../i18n";
import { PasswordInput, PASSWORD_RULES, strongEnough } from "./AuthPage";

/** The signed-in user's own data: download it, or delete the account (audit Slice 2, R-DP-03). */
export default function AccountPage() {
  const { user, signOut, signOutEverywhere } = useAuth();
  const { t, dateTime } = useI18n();
  const [password, setPassword] = useState("");
  const [confirmEmail, setConfirmEmail] = useState("");
  const noPassword = user?.has_password === false;
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [profile, setProfile] = useState<DoctorProfile | null>(null);
  const doctor = user?.role === "DOCTOR";
  useEffect(() => {
    if (!doctor) return;
    api
      .doctorProfile()
      .then(setProfile)
      .catch(() => setProfile(null));
  }, [doctor]);

  async function download() {
    setError(null);
    try {
      const blob = await api.exportMe();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "liversira-export.zip";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    }
  }

  async function remove(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.deleteMe(noPassword ? { confirm_email: confirmEmail } : { password });
      signOut();
    } catch (err) {
      const wrong = noPassword ? t("account.wrongEmail") : t("account.wrongPassword");
      setError(err instanceof ApiError && err.status === 401 ? wrong : t("common.error"));
      setBusy(false);
    }
  }

  if (!user) return null;
  const status = user.verification_status ?? "NOT_SUBMITTED";
  const verified = doctor && status === "APPROVED";
  const statusKey = `verify.${status}`;
  return (
    <div className="page narrow">
      <h1>{t("account.title")}</h1>
      <p className="lead">{t("account.lead")}</p>
      <section className="card about-card account-head">
        <span className={`avatar xl${verified ? " verified" : ""}`} aria-hidden="true">
          {initials(user.full_name)}
        </span>
        <div>
          <h2>
            <bdi>{user.full_name}</bdi>
          </h2>
          <p className="muted small" dir="ltr">
            {user.email}
          </p>
          <span className="row">
            <span className="tag">
              {user.role && hasKey(`role.${user.role}`) ? t(`role.${user.role}` as never) : user.role}
            </span>
            {doctor && (
              <span className={`status-pill${verified ? " ok" : status === "PENDING" ? " warn" : ""}`}>
                {verified && <VerifiedIcon size={12} />} {hasKey(statusKey) ? t(statusKey) : status}
              </span>
            )}
          </span>
        </div>
      </section>
      {doctor && (
        <section className="card about-card">
          <h2>{t("account.professional")}</h2>
          {verified ? (
            <p className="muted small">{t("account.verifiedText")}</p>
          ) : (
            <p className="muted small">
              {status === "PENDING" ? t("nudge.pending") : t("nudge.unverified")}{" "}
              {status !== "PENDING" && <Link to="/verification">{t("nudge.action")}</Link>}
            </p>
          )}
          {profile?.license_number && (
            <dl className="versions">
              <div className="version-row">
                <dt>{t("verify.license")}</dt>
                <dd>
                  <bdi>{profile.license_number}</bdi>
                </dd>
              </div>
              <div className="version-row">
                <dt>{t("verify.authority")}</dt>
                <dd>
                  <bdi>{profile.license_authority}</bdi>
                </dd>
              </div>
              <div className="version-row">
                <dt>{t("verify.specialty")}</dt>
                <dd>
                  <bdi>{profile.specialty}</bdi>
                </dd>
              </div>
              {profile.institution && (
                <div className="version-row">
                  <dt>{t("verify.institution")}</dt>
                  <dd>
                    <bdi>{profile.institution}</bdi>
                  </dd>
                </div>
              )}
              {verified && profile.decided_at && (
                <div className="version-row">
                  <dt>{t("account.verifiedOn")}</dt>
                  <dd>{dateTime(profile.decided_at)}</dd>
                </div>
              )}
            </dl>
          )}
          {verified && profile?.license_number && <CredentialsEditor profile={profile} onSaved={setProfile} />}
        </section>
      )}
      <section className="card about-card">
        <h2>{t("account.details")}</h2>
        <dl className="versions">
          <div className="version-row">
            <dt>{t("account.name")}</dt>
            <dd>
              <bdi>{user.full_name}</bdi>
            </dd>
          </div>
          <div className="version-row">
            <dt>{t("account.email")}</dt>
            <dd dir="ltr">{user.email}</dd>
          </div>
          <div className="version-row">
            <dt>{t("account.role")}</dt>
            <dd>{user.role && hasKey(`role.${user.role}`) ? t(`role.${user.role}` as never) : user.role}</dd>
          </div>
          <div className="version-row">
            <dt>{t("account.since")}</dt>
            <dd>{dateTime(user.created_at)}</dd>
          </div>
        </dl>
      </section>
      <SignInMethods />
      <section className="card about-card">
        <h2>{t("account.signOutAll")}</h2>
        <p className="muted">{t("account.signOutAllText")}</p>
        <button type="button" className="btn" onClick={() => signOutEverywhere()}>
          {t("account.signOutAll")}
        </button>
      </section>
      <section className="card about-card">
        <h2>{t("account.exportTitle")}</h2>
        <p className="muted">{t("account.exportText")}</p>
        <button type="button" className="btn" onClick={download}>
          {t("account.export")}
        </button>
      </section>
      <section className="card about-card">
        <h2>{t("account.deleteTitle")}</h2>
        <p className="muted">{t("account.deleteText")}</p>
        <form onSubmit={remove} className="stack">
          {noPassword ? (
            <>
              <label htmlFor="delete-email" className="muted small">
                {t("account.confirmEmail")}
              </label>
              <input
                id="delete-email"
                type="email"
                dir="ltr"
                autoComplete="off"
                value={confirmEmail}
                onChange={(e) => setConfirmEmail(e.target.value)}
              />
            </>
          ) : (
            <>
              <label htmlFor="delete-password" className="muted small">
                {t("account.password")}
              </label>
              <input
                id="delete-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </>
          )}
          <button type="submit" className="btn danger" disabled={(noPassword ? !confirmEmail : !password) || busy}>
            {t("account.delete")}
          </button>
        </form>
      </section>
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
    </div>
  );
}

/** How this account signs in: Google (linked or not) and the password (set, change, or add one to a
 * Google account). Changing it ends the other sessions; this one gets a new token. */
function SignInMethods() {
  const { t } = useI18n();
  const { user, signIn } = useAuth();
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  if (!user) return null;
  const hasPassword = user.has_password !== false;

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSaved(false);
    if (!strongEnough(next)) {
      setError(t("auth.weak"));
      return;
    }
    setBusy(true);
    try {
      const remember = tokenStore.remembered();
      const response = await api.changePassword(hasPassword ? current : null, next, remember);
      signIn(response, remember);
      setOpen(false);
      setCurrent("");
      setNext("");
      setSaved(true);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setError(t("account.wrongCurrent"));
      else if (err instanceof ApiError && err.status === 429) setError(t("auth.tooMany"));
      else setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card about-card">
      <h2>{t("account.signInTitle")}</h2>
      <dl className="versions">
        <div className="version-row">
          <dt>{t("account.google")}</dt>
          <dd>{user.google_linked ? t("account.googleLinked") : t("account.googleNotLinked")}</dd>
        </div>
        <div className="version-row">
          <dt>{t("account.passwordLabel")}</dt>
          <dd>{hasPassword ? t("account.hasPassword") : t("account.noPassword")}</dd>
        </div>
      </dl>
      {saved && (
        <div className="banner note" role="status">
          {t("account.passwordSaved")}
        </div>
      )}
      {open ? (
        <form className="stack cred-form" onSubmit={save}>
          {hasPassword && (
            <>
              <label htmlFor="pw-current" className="muted small">
                {t("account.currentPassword")}
              </label>
              <PasswordInput id="pw-current" value={current} onChange={setCurrent} autoComplete="current-password" />
            </>
          )}
          <label htmlFor="pw-new" className="muted small">
            {t("account.newPassword")}
          </label>
          <PasswordInput id="pw-new" value={next} onChange={setNext} autoComplete="new-password" />
          <ul className="password-rules" aria-live="polite">
            {PASSWORD_RULES.map((rule) => (
              <li key={rule.key} className={rule.ok(next) ? "ok" : ""}>
                <span className="tick" aria-hidden="true" />
                {t(rule.key)}
              </li>
            ))}
          </ul>
          {error && (
            <div className="banner flag" role="alert">
              {error}
            </div>
          )}
          <div className="row">
            <button type="submit" className="btn primary" disabled={busy || !next || (hasPassword && !current)}>
              {hasPassword ? t("account.changePassword") : t("account.setPassword")}
            </button>
            <button type="button" className="btn ghost" onClick={() => setOpen(false)}>
              {t("account.cancel")}
            </button>
          </div>
        </form>
      ) : (
        <button
          type="button"
          className="btn small"
          onClick={() => {
            setOpen(true);
            setSaved(false);
          }}
        >
          {hasPassword ? t("account.changePassword") : t("account.setPassword")}
        </button>
      )}
    </section>
  );
}

/** A verified doctor updates their licence details. A new licence, issuer or specialty goes back to an
 * administrator (re-verification); the doctor can never set their own status. */
function CredentialsEditor({ profile, onSaved }: { profile: DoctorProfile; onSaved: (p: DoctorProfile) => void }) {
  const { t } = useI18n();
  const { refresh } = useAuth();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    license_number: profile.license_number ?? "",
    license_authority: profile.license_authority ?? "",
    specialty: profile.specialty ?? "",
    institution: profile.institution ?? "",
  });
  const credentialsChanged =
    form.license_number.trim() !== (profile.license_number ?? "") ||
    form.license_authority.trim() !== (profile.license_authority ?? "") ||
    form.specialty.trim() !== (profile.specialty ?? "");

  async function save(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const saved = await api.saveDoctorProfile({ ...form, institution: form.institution || null });
      onSaved(saved);
      setOpen(false);
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    }
  }

  if (!open) {
    return (
      <button type="button" className="btn small" onClick={() => setOpen(true)}>
        {t("account.updateCreds")}
      </button>
    );
  }
  const field = (key: keyof typeof form, label: string, required = true) => (
    <>
      <label htmlFor={`cred-${key}`} className="muted small">
        {label}
      </label>
      <input
        id={`cred-${key}`}
        value={form[key]}
        required={required}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </>
  );
  return (
    <form className="stack cred-form" onSubmit={save}>
      {field("license_number", t("verify.license"))}
      {field("license_authority", t("verify.authority"))}
      {field("specialty", t("verify.specialty"))}
      {field("institution", t("verify.institution"), false)}
      {credentialsChanged && (
        <div className="banner flag" role="note">
          {t("account.reverifyWarning")}
        </div>
      )}
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      <div className="row">
        <button type="submit" className="btn primary">
          {credentialsChanged ? t("account.saveAndReverify") : t("verify.save")}
        </button>
        <button type="button" className="btn ghost" onClick={() => setOpen(false)}>
          {t("account.cancel")}
        </button>
      </div>
    </form>
  );
}
