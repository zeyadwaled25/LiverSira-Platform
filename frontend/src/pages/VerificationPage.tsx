import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type DoctorProfile } from "../api";
import { useAuth } from "../auth";
import { hasKey, useI18n } from "../i18n";

/** The doctor's professional profile and verification status (audit Slice 4). */
export default function VerificationPage() {
  const { t, dateTime } = useI18n();
  const { refresh } = useAuth();
  const [profile, setProfile] = useState<DoctorProfile | null>(null);
  const [form, setForm] = useState({ license_number: "", license_authority: "", specialty: "", institution: "" });
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function show(p: DoctorProfile) {
    setProfile(p);
    setForm({
      license_number: p.license_number ?? "",
      license_authority: p.license_authority ?? "",
      specialty: p.specialty ?? "",
      institution: p.institution ?? "",
    });
  }

  useEffect(() => {
    api
      .doctorProfile()
      .then(show)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [t]);

  async function run(action: () => Promise<DoctorProfile>, done?: string) {
    setError(null);
    setMessage(null);
    try {
      show(await action());
      if (done) setMessage(done);
      refresh().catch(() => {});
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    }
  }

  function save(e: FormEvent) {
    e.preventDefault();
    run(() => api.saveDoctorProfile({ ...form, institution: form.institution || null }), t("verify.saved"));
  }

  const status = profile?.verification_status ?? "NOT_SUBMITTED";
  const statusKey = `verify.${status}`;
  const canSubmit = !!profile?.license_number && ["NOT_SUBMITTED", "REJECTED", "REVOKED"].includes(status);
  const field = (key: keyof typeof form, label: string, required = true) => (
    <>
      <label htmlFor={key} className="muted small">
        {label}
      </label>
      <input
        id={key}
        value={form[key]}
        required={required}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
      />
    </>
  );

  return (
    <div className="page narrow">
      <h1>{t("verify.title")}</h1>
      <p className="lead">{t("verify.lead")}</p>
      <section className="card about-card">
        <p>
          {t("verify.status")}:{" "}
          <span className={`status-pill${status === "APPROVED" ? " ok" : status === "PENDING" ? " warn" : ""}`}>
            {hasKey(statusKey) ? t(statusKey) : status}
          </span>
        </p>
        <form className="stack" onSubmit={save}>
          {field("license_number", t("verify.license"))}
          {field("license_authority", t("verify.authority"))}
          {field("specialty", t("verify.specialty"))}
          {field("institution", t("verify.institution"), false)}
          <p className="muted small">{t("verify.reverifyNote")}</p>
          <div className="row">
            <button type="submit" className="btn">
              {t("verify.save")}
            </button>
            <button
              type="button"
              className="btn primary"
              disabled={!canSubmit}
              onClick={() => run(api.submitDoctorProfile)}
            >
              {t("verify.submit")}
            </button>
          </div>
        </form>
        {message && <p role="status">{message}</p>}
        {error && (
          <div className="banner flag" role="alert">
            {error}
          </div>
        )}
      </section>
      {profile && profile.history.length > 0 && (
        <section className="card about-card">
          <h2>{t("verify.history")}</h2>
          <ul>
            {profile.history.map((h, i) => (
              <li key={i}>
                {dateTime(h.created_at)} · <bdi>{h.event}</bdi> → <bdi>{h.to_status}</bdi>
                {h.reason && (
                  <span className="muted">
                    {" "}
                    · <bdi>{h.reason}</bdi>
                  </span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
