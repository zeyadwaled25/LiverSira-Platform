import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type Invitation, type Patient } from "../api";
import { useAuth } from "../auth";
import { hasKey, useI18n } from "../i18n";

/** A verified doctor's patients and invitations (audit Slice 5; Phase 2, synthetic patients only). */
export default function PatientsPage() {
  const { t, dateTime } = useI18n();
  const { can } = useAuth();
  const [patients, setPatients] = useState<Patient[] | null>(null);
  const [form, setForm] = useState({
    display_name: "",
    birth_year: "",
    sex: "",
  });
  const [synthetic, setSynthetic] = useState(false);
  const [invitation, setInvitation] = useState<Invitation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const allowed = can("patients:invite");

  const load = useCallback(() => {
    api
      .patients()
      .then(setPatients)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [t]);

  useEffect(() => {
    if (allowed) load();
  }, [allowed, load]);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    }
  }

  function add(e: FormEvent) {
    e.preventDefault();
    run(async () => {
      const result = await api.addPatient({
        display_name: form.display_name,
        birth_year: form.birth_year ? Number(form.birth_year) : null,
        sex: (form.sex || null) as "female" | "male" | "other" | null,
        synthetic: true,
      });
      setInvitation(result);
      setForm({ display_name: "", birth_year: "", sex: "" });
      setSynthetic(false);
    });
  }

  if (!allowed) {
    return (
      <div className="page narrow">
        <h1>{t("patients.title")}</h1>
        <p className="lead">{t("patients.needVerification")}</p>
        <Link className="btn" to="/verification">
          {t("nav.verification")}
        </Link>
      </div>
    );
  }

  const inviteLink = invitation ? `${window.location.origin}/invite?token=${invitation.invite_token}` : "";
  return (
    <div className="page">
      <h1>{t("patients.title")}</h1>
      <p className="lead">{t("patients.lead")}</p>
      <section className="card about-card">
        <h2>{t("patients.add")}</h2>
        <form className="stack" onSubmit={add}>
          <label htmlFor="display_name" className="muted small">
            {t("patients.name")}
          </label>
          <input
            id="display_name"
            required
            maxLength={120}
            value={form.display_name}
            onChange={(e) => setForm({ ...form, display_name: e.target.value })}
          />
          <label htmlFor="birth_year" className="muted small">
            {t("patients.birthYear")}
          </label>
          <input
            id="birth_year"
            type="number"
            min={1900}
            max={2100}
            dir="ltr"
            value={form.birth_year}
            onChange={(e) => setForm({ ...form, birth_year: e.target.value })}
          />
          <label htmlFor="sex" className="muted small">
            {t("patients.sex")}
          </label>
          <select id="sex" value={form.sex} onChange={(e) => setForm({ ...form, sex: e.target.value })}>
            <option value="">—</option>
            <option value="female">{t("patients.female")}</option>
            <option value="male">{t("patients.male")}</option>
            <option value="other">{t("patients.other")}</option>
          </select>
          <label className="check">
            <input type="checkbox" checked={synthetic} onChange={(e) => setSynthetic(e.target.checked)} />{" "}
            {t("patients.synthetic")}
          </label>
          <button type="submit" className="btn primary" disabled={!synthetic || !form.display_name.trim()}>
            {t("patients.invite")}
          </button>
        </form>
        {invitation && (
          <div className="banner" role="status">
            <p>{t("patients.inviteOnce")}</p>
            <p>
              <code dir="ltr" className="break">
                {inviteLink}
              </code>
            </p>
            <p className="muted small">
              {t("patients.expires")}: {dateTime(invitation.invite_expires_at)}
            </p>
          </div>
        )}
        {error && (
          <div className="banner flag" role="alert">
            {error}
          </div>
        )}
      </section>
      <section className="card about-card">
        <h2>{t("patients.list")}</h2>
        {patients && patients.length === 0 && <p className="muted">{t("patients.none")}</p>}
        {patients && patients.length > 0 && (
          <table className="admin-table">
            <thead>
              <tr>
                <th>{t("patients.ref")}</th>
                <th>{t("patients.name")}</th>
                <th>{t("patients.link")}</th>
                <th>{t("patients.consent")}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {patients.map((p) => {
                const statusKey = `care.${p.link.status}`;
                return (
                  <tr key={p.id}>
                    <td>
                      <bdi>{p.public_ref}</bdi>
                    </td>
                    <td>
                      <bdi>{p.display_name}</bdi>
                    </td>
                    <td>
                      <span className={`status-pill${p.access ? " ok" : p.link.status === "INVITED" ? " warn" : ""}`}>
                        {hasKey(statusKey) ? t(statusKey) : p.link.status}
                      </span>
                    </td>
                    <td>{p.consent ? t(`consent.${p.consent}`) : "—"}</td>
                    <td className="row">
                      {p.link.status === "INVITED" && (
                        <button
                          type="button"
                          className="btn small"
                          onClick={() => run(() => api.cancelInvitation(p.link.id))}
                        >
                          {t("patients.cancel")}
                        </button>
                      )}
                      {p.link.status === "ACTIVE" && (
                        <button
                          type="button"
                          className="btn small danger"
                          onClick={() => run(() => api.endCare(p.link.id, ""))}
                        >
                          {t("patients.end")}
                        </button>
                      )}
                      {!["INVITED", "ACTIVE"].includes(p.link.status) && (
                        <button
                          type="button"
                          className="btn small"
                          onClick={() => run(async () => setInvitation(await api.reinvite(p.id)))}
                        >
                          {t("patients.reinvite")}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
