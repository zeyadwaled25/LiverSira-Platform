import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";
import { hasKey, useI18n } from "../i18n";

/** The signed-in user's own data: download it, or delete the account (audit Slice 2, R-DP-03). */
export default function AccountPage() {
  const { user, signOut, signOutEverywhere } = useAuth();
  const { t, dateTime } = useI18n();
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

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
      await api.deleteMe(password);
      signOut();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? t("account.wrongPassword") : t("common.error"));
      setBusy(false);
    }
  }

  if (!user) return null;
  return (
    <div className="page narrow">
      <h1>{t("account.title")}</h1>
      <p className="lead">{t("account.lead")}</p>
      <section className="card about-card">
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
          <button type="submit" className="btn danger" disabled={!password || busy}>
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
