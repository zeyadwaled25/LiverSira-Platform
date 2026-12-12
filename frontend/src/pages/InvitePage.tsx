import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, type InvitationPreview } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { Disclaimer, LanguageSwitch } from "../components/Layout";
import Logo from "../components/Logo";

/** A patient answers a doctor's invitation: create a patient account with consent, or decline
 * (audit Slice 5; Phase 2, synthetic data only). The token in the link is the only credential. */
export default function InvitePage() {
  const { t, dateTime } = useI18n();
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [preview, setPreview] = useState<InvitationPreview | null>(null);
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [declined, setDeclined] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!token) return;
    api
      .previewInvitation(token)
      .then(setPreview)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [token, t]);

  if (user?.role === "PATIENT") return <Navigate to="/care" replace />;

  async function claim(e: FormEvent) {
    e.preventDefault();
    if (!preview) return;
    setBusy(true);
    setError(null);
    try {
      signIn(
        await api.claimInvitation({
          ...form,
          token,
          consent,
          consent_version: preview.consent_version,
        }),
      );
      navigate("/care", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  async function decline() {
    setError(null);
    try {
      await api.declineInvitation(token);
      setDeclined(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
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
          <p>{t("invite.intro")}</p>
          <p className="small">{t("invite.synthetic")}</p>
        </div>
        <form className="card auth-form" onSubmit={claim}>
          <h1>{t("invite.title")}</h1>
          {!token && <p>{t("invite.noToken")}</p>}
          {declined && <p role="status">{t("invite.declined")}</p>}
          {preview && !declined && (
            <>
              <p>
                {t("invite.from")} <strong>{preview.doctor_name}</strong> ·{" "}
                <span className="muted small">
                  {t("patients.expires")}: {dateTime(preview.invite_expires_at)}
                </span>
              </p>
              <label>
                {t("auth.name")}
                <input
                  required
                  maxLength={120}
                  autoComplete="name"
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                />
              </label>
              <label>
                {t("auth.email")}
                <input
                  type="email"
                  dir="ltr"
                  required
                  autoComplete="email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
              </label>
              <label>
                {t("auth.password")}
                <input
                  type="password"
                  dir="ltr"
                  required
                  autoComplete="new-password"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                />
                <span className="hint">{t("auth.passwordHint")}</span>
              </label>
              <label className="check">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />{" "}
                {t("care.consentText")} <bdi dir="ltr">({preview.consent_version})</bdi>
              </label>
              <button className="btn primary" disabled={busy || !consent}>
                {t("invite.accept")}
              </button>
              <button type="button" className="btn ghost" onClick={decline}>
                {t("invite.decline")}
              </button>
            </>
          )}
          {error && (
            <div className="banner flag" role="alert">
              {error}
            </div>
          )}
          <p className="muted small center">
            {t("auth.haveAccount")} <Link to="/login">{t("auth.signIn")}</Link>
          </p>
        </form>
      </main>
      <Disclaimer />
    </div>
  );
}
