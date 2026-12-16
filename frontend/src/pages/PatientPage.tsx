import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, ApiError, type CasePage, type Patient, type PatientRecord, type PatientSummary as Summary } from "../api";
import { hasKey, useI18n } from "../i18n";
import CaseList from "../components/CaseList";
import HistoryPanel from "../components/HistoryPanel";
import ImagingCompare from "../components/ImagingCompare";
import LabsPanel from "../components/LabsPanel";
import PatientSummary from "../components/PatientSummary";
import { UploadIcon } from "../components/Icons";
import { SkeletonCard, SkeletonPage } from "../components/Skeleton";

const TABS = ["summary", "exams", "compare", "history", "labs"] as const;
type Tab = (typeof TABS)[number];

/** One linked patient's whole record: the status summary, examinations, a side-by-side comparison,
 * the medical history (procedures, medicines, conditions, allergies) and lab results. */
export default function PatientPage() {
  const { id } = useParams();
  const patientId = Number(id);
  const { t, dateTime } = useI18n();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const asked = params.get("tab") ?? "";
  const tab: Tab = (TABS as readonly string[]).includes(asked) ? (asked as Tab) : "summary";
  const [patient, setPatient] = useState<Patient | null>(null);
  const [cases, setCases] = useState<CasePage | null>(null);
  const [record, setRecord] = useState<PatientRecord | null>(null);
  const [version, setVersion] = useState(0); // bumped after a change, to reload the record and summary
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.patient(patientId), api.cases({ patient_id: patientId, limit: 50 })])
      .then(([p, c]) => {
        setPatient(p);
        setCases(c);
      })
      .catch((e) => setError(e instanceof ApiError && e.status === 404 ? t("patient.noAccess") : t("common.error")));
  }, [patientId, t]);

  useEffect(() => {
    let live = true;
    api
      .patientRecord(patientId)
      .then((r) => live && setRecord(r))
      .catch(() => live && setRecord(null));
    return () => {
      live = false;
    };
  }, [patientId, version]);

  // The summary tab (the default) asks for the summary beside the patient and the record, rather than
  // once the patient has arrived. Back on the tab, the panel's own request and this one are the same
  // request on its way, so it is sent once.
  const onSummary = tab === "summary";
  const [summary, setSummary] = useState<Promise<Summary> | undefined>(undefined);
  // The details card appears once the summary is on screen: on a phone it sits under the summary, which
  // would otherwise push it down as it replaces its placeholder (a layout shift).
  const [summaryShown, setSummaryShown] = useState(false);
  const showDetails = useCallback(() => setSummaryShown(true), []);
  useEffect(() => {
    if (!onSummary) return setSummary(undefined);
    const load = api.patientSummary(patientId);
    load.catch(() => {}); // the summary panel shows this error
    setSummaryShown(false);
    setSummary(load);
  }, [patientId, version, onSummary]);

  const changed = useCallback(() => setVersion((v) => v + 1), []);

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
  const tabLabel = (k: Tab) => t(`rec.tab.${k}`);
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

      <div className="record-tabs" role="tablist" aria-label={t("rec.tabs")}>
        {TABS.map((k) => (
          <button
            key={k}
            type="button"
            role="tab"
            id={`tab-${k}`}
            aria-selected={tab === k}
            aria-controls={`panel-${k}`}
            className={tab === k ? "active" : ""}
            onClick={() => setParams(k === "summary" ? {} : { tab: k }, { replace: true })}
          >
            {tabLabel(k)}
          </button>
        ))}
      </div>

      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "summary" && (
          <div className="dash-grid">
            <section className="card">
              <h2>{t("rec.summaryTitle")}</h2>
              <p className="muted small">{t("rec.summaryLead")}</p>
              <PatientSummary key={version} patientId={patient.id} load={summary} onShown={showDetails} />
            </section>
            {summaryShown && (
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
            )}
          </div>
        )}

        {tab === "exams" && (
          <section className="card">
            <h2>{t("patient.examinations")}</h2>
            {cases && cases.items.length === 0 && <p className="muted">{t("patient.noCases")}</p>}
            {cases && cases.items.length > 0 && <CaseList items={cases.items} />}
          </section>
        )}

        {tab === "compare" && (
          <section className="card">
            <h2>{t("rec.compareTitle")}</h2>
            <ImagingCompare patientId={patient.id} />
          </section>
        )}

        {tab === "history" &&
          (record ? <HistoryPanel patientId={patient.id} record={record} onChange={changed} /> : <SkeletonCard />)}

        {tab === "labs" &&
          (record ? <LabsPanel patientId={patient.id} labs={record.labs} onChange={changed} /> : <SkeletonCard />)}
      </div>
    </div>
  );
}
