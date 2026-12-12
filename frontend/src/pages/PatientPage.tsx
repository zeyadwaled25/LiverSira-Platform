import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, type CasePage, type Patient } from "../api";
import { hasKey, useI18n } from "../i18n";
import CaseList from "../components/CaseList";
import { UploadIcon } from "../components/Icons";
import { SkeletonPage } from "../components/Skeleton";

/** One linked patient: their details, the link, and the examinations filed for them. */
export default function PatientPage() {
  const { id } = useParams();
  const patientId = Number(id);
  const { t, dateTime } = useI18n();
  const navigate = useNavigate();
  const [patient, setPatient] = useState<Patient | null>(null);
  const [cases, setCases] = useState<CasePage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.patient(patientId), api.cases({ patient_id: patientId, limit: 50 })])
      .then(([p, c]) => {
        setPatient(p);
        setCases(c);
      })
      .catch((e) => setError(e instanceof ApiError && e.status === 404 ? t("patient.noAccess") : t("common.error")));
  }, [patientId, t]);

  if (error) {
    return (
      <div className="page narrow">
        <h1>{t("patients.title")}</h1>
        <div className="banner flag" role="alert">
          {error}
        </div>
        <Link to="/patients" className="btn">
          {t("patient.back")}
        </Link>
      </div>
    );
  }
  if (!patient) return <SkeletonPage />;

  const sexKey = `patients.${patient.sex}`;
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">
            <Link to="/patients">{t("nav.patients")}</Link> · <bdi>{patient.public_ref}</bdi>
          </div>
          <h1>
            <bdi>{patient.display_name}</bdi>
          </h1>
        </div>
        <button type="button" className="btn primary" onClick={() => navigate(`/new?patient=${patient.id}`)}>
          <UploadIcon /> {t("patient.newCase")}
        </button>
      </div>
      <div className="dash-grid">
        <section className="card">
          <h2>{t("patient.examinations")}</h2>
          {cases && cases.items.length === 0 && <p className="muted">{t("patient.noCases")}</p>}
          {cases && cases.items.length > 0 && <CaseList items={cases.items} />}
        </section>
        <aside className="dash-side">
          <section className="card">
            <h2>{t("patient.details")}</h2>
            <dl className="versions">
              <div className="version-row">
                <dt>{t("patients.ref")}</dt>
                <dd>
                  <bdi>{patient.public_ref}</bdi>
                </dd>
              </div>
              <div className="version-row">
                <dt>{t("patients.birthYear")}</dt>
                <dd>{patient.birth_year ?? "—"}</dd>
              </div>
              <div className="version-row">
                <dt>{t("patients.sex")}</dt>
                <dd>{patient.sex && hasKey(sexKey) ? t(sexKey) : "—"}</dd>
              </div>
              <div className="version-row">
                <dt>{t("patients.link")}</dt>
                <dd>
                  <span className="status-pill ok">{t("care.ACTIVE")}</span>
                </dd>
              </div>
              <div className="version-row">
                <dt>{t("patient.since")}</dt>
                <dd>{patient.link.accepted_at ? dateTime(patient.link.accepted_at) : "—"}</dd>
              </div>
              <div className="version-row">
                <dt>{t("patients.consent")}</dt>
                <dd>{patient.consent ? t(`consent.${patient.consent}`) : "—"}</dd>
              </div>
            </dl>
          </section>
        </aside>
      </div>
    </div>
  );
}
