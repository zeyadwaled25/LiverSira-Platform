import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type Consents, type Examination, type MyCareLink, type MyPatient } from "../api";
import { VerifiedIcon } from "../components/Icons";
import { hasKey, useI18n } from "../i18n";
import { SkeletonRows } from "../components/Skeleton";

/** The patient's own care links and consent (audit Slice 5; Phase 2, synthetic data only). */
export default function CarePage() {
  const { t, dateTime } = useI18n();
  const [links, setLinks] = useState<MyCareLink[] | null>(null);
  const [consents, setConsents] = useState<Consents | null>(null);
  const [token, setToken] = useState("");
  const [exams, setExams] = useState<Examination[] | null>(null);
  const [me, setMe] = useState<MyPatient | null>(null);
  const [open, setOpen] = useState<Examination | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([api.myCareLinks(), api.myConsents(), api.myExaminations()])
      .then(([l, c, e]) => {
        setLinks(l);
        setConsents(c);
        setExams(e);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [t]);

  useEffect(load, [load]);
  useEffect(() => {
    api
      .myPatient()
      .then(setMe)
      .catch(() => setMe(null));
  }, []);

  async function run(action: () => Promise<unknown>, done?: string) {
    setError(null);
    setMessage(null);
    try {
      await action();
      if (done) setMessage(done);
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    }
  }

  function accept(e: FormEvent) {
    e.preventDefault();
    run(async () => {
      await api.acceptInvitation(token.trim(), consents?.version ?? "");
      setToken("");
    }, t("care.accepted"));
  }

  const consent = consents?.current.care_link_access ?? null;
  const requests = links?.filter((l) => l.status === "INVITED") ?? [];
  const doctors = links?.filter((l) => l.status !== "INVITED") ?? null;
  return (
    <div className="page narrow">
      <h1>{t("care.title")}</h1>
      <p className="lead">{t("care.lead")}</p>
      {message && <p role="status">{message}</p>}
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      {me && (
        <section className="card about-card patient-id">
          <div>
            <span className="muted small">{t("care.yourRef")}</span>
            <strong className="ref" dir="ltr">
              {me.public_ref}
            </strong>
          </div>
          <p className="muted small">{t("care.yourRefText")}</p>
        </section>
      )}
      {requests.length > 0 && (
        <section className="card about-card requests" aria-labelledby="requests-title">
          <h2 id="requests-title">{t("care.requests")}</h2>
          <p className="muted small">{t("care.consentText")}</p>
          <ul className="stack wide">
            {requests.map((link) => (
              <li key={link.id} className="request-row">
                <span className="doctor">
                  <strong>
                    <bdi>{link.doctor_name}</bdi>
                  </strong>
                  {link.doctor_verified && (
                    <span className="verified-chip small">
                      <VerifiedIcon size={12} /> {t("verify.APPROVED")}
                    </span>
                  )}
                  {(link.doctor_specialty || link.doctor_institution) && (
                    <span className="muted small block">
                      <bdi>{[link.doctor_specialty, link.doctor_institution].filter(Boolean).join(" · ")}</bdi>
                    </span>
                  )}
                </span>
                <span className="row">
                  <button
                    type="button"
                    className="btn small primary"
                    onClick={() => run(() => api.acceptCareLink(link.id, consents?.version ?? ""), t("care.accepted"))}
                  >
                    {t("care.acceptWithConsent")}
                  </button>
                  <button
                    type="button"
                    className="btn small"
                    onClick={() => run(() => api.declineCareLink(link.id), t("care.declined"))}
                  >
                    {t("care.decline")}
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
      <section className="card about-card">
        <h2>{t("care.examinations")}</h2>
        {!exams && !error && <SkeletonRows rows={2} compact />}
        {exams && exams.length === 0 && <p className="muted">{t("care.noExaminations")}</p>}
        <ul className="stack">
          {exams?.map((exam) => (
            <li key={exam.id} className="row">
              <span>{dateTime(exam.examined_at)}</span>
              <bdi className="muted small">{exam.doctor_name}</bdi>
              <span className={`status-pill${exam.status === "REPORT_AVAILABLE" ? " ok" : ""}`}>
                {t(exam.status === "REPORT_AVAILABLE" ? "care.reportAvailable" : "care.inProgress")}
              </span>
              {exam.status === "REPORT_AVAILABLE" && (
                <button
                  type="button"
                  className="btn small"
                  onClick={() => run(async () => setOpen(await api.myExamination(exam.id)))}
                >
                  {t("care.readReport")}
                </button>
              )}
            </li>
          ))}
        </ul>
        {open?.report && (
          <article className="card" aria-label={t("care.report")}>
            <p className="muted small">
              {dateTime(open.report.published_at)}
              {open.report.corrected && ` · ${t("care.corrected")}`}
            </p>
            <p className="pre-wrap">
              <bdi>{open.report.body}</bdi>
            </p>
          </article>
        )}
      </section>
      <section className="card about-card">
        <h2>{t("care.doctors")}</h2>
        {doctors && doctors.length === 0 && <p className="muted">{t("care.none")}</p>}
        <ul className="stack">
          {doctors?.map((link) => {
            const statusKey = `care.${link.status}`;
            return (
              <li key={link.id} className="row">
                <bdi>{link.doctor_name}</bdi>
                <span className={`status-pill${link.status === "ACTIVE" ? " ok" : ""}`}>
                  {hasKey(statusKey) ? t(statusKey) : link.status}
                </span>
                <span className="muted small">{dateTime(link.accepted_at ?? link.created_at)}</span>
                {link.status === "ACTIVE" && (
                  <button
                    type="button"
                    className="btn small danger"
                    onClick={() => run(() => api.revokeCareLink(link.id, ""), t("care.revoked"))}
                  >
                    {t("care.revoke")}
                  </button>
                )}
              </li>
            );
          })}
        </ul>
        <form className="stack" onSubmit={accept}>
          <label htmlFor="token" className="muted small">
            {t("care.newInvitation")}
          </label>
          <input id="token" dir="ltr" value={token} onChange={(e) => setToken(e.target.value)} />
          <p className="muted small">{t("care.consentText")}</p>
          <button type="submit" className="btn" disabled={token.trim().length < 8}>
            {t("care.acceptWithConsent")}
          </button>
        </form>
      </section>
      <section className="card about-card">
        <h2>{t("care.consent")}</h2>
        <p>
          {t("care.consentStatus")}:{" "}
          <span className={`status-pill${consent === "GRANTED" ? " ok" : ""}`}>
            {consent ? t(`consent.${consent}`) : "—"}
          </span>{" "}
          <span className="muted small" dir="ltr">
            {consents?.version}
          </span>
        </p>
        <p className="muted small">{t("care.consentEffect")}</p>
        {consent === "GRANTED" ? (
          <button
            type="button"
            className="btn danger"
            onClick={() => run(() => api.setConsent("WITHDRAWN", consents!.version), t("care.withdrawn"))}
          >
            {t("care.withdraw")}
          </button>
        ) : (
          <button
            type="button"
            className="btn primary"
            onClick={() => run(() => api.setConsent("GRANTED", consents!.version), t("care.granted"))}
          >
            {t("care.grant")}
          </button>
        )}
        {consents && consents.history.length > 0 && (
          <ul className="muted small">
            {consents.history.map((h, i) => (
              <li key={i}>
                {dateTime(h.created_at)} ·{" "}
                {hasKey(`consent.${h.status}`) ? t(`consent.${h.status}` as "consent.GRANTED") : h.status} ·{" "}
                <bdi dir="ltr">{h.version}</bdi>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
