import { useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type Case, type DecisionKind, type NextAction, type ReviewState } from "../api";
import { hasKey, useI18n } from "../i18n";

const NEXT_ACTIONS: NextAction[] = ["none", "follow_up", "further_imaging", "refer", "discuss"];
const DECISIONS: DecisionKind[] = ["MANUAL_REVIEW", "NO_FURTHER_ACTION", "FOLLOW_UP", "REFER"];

/** The doctor's review of a case (audit Slice 6): acknowledge the flags, write an interpretation and
 * the next action, record decisions, and for a patient's case write and publish the patient report.
 * The server enforces every rule; this panel only shows what it answers. ``readOnly``: another doctor's
 * case of a linked patient, shown without the forms (only the filing doctor adds to it). */
/** ``load``: the review state, already asked for by the page beside the case itself (so it does not wait
 * for the case to arrive first). Without it, the panel asks for it. */
export default function ReviewPanel({
  data,
  readOnly = false,
  load,
}: {
  data: Case;
  readOnly?: boolean;
  load?: Promise<ReviewState>;
}) {
  const { t, dateTime } = useI18n();
  const [state, setState] = useState<ReviewState | null>(null);
  const [acknowledged, setAcknowledged] = useState<string[]>([]);
  const [interpretation, setInterpretation] = useState("");
  const [nextAction, setNextAction] = useState<NextAction>("none");
  const [decision, setDecision] = useState<DecisionKind>("FOLLOW_UP");
  const [rationale, setRationale] = useState("");
  const [body, setBody] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (load ?? api.review(data.id))
      .then(setState)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [data.id, load, t]);

  async function run(action: () => Promise<ReviewState>, after?: () => void) {
    setError(null);
    try {
      setState(await action());
      after?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
      api
        .review(data.id)
        .then(setState)
        .catch(() => {});
    }
  }

  if (!state) return error ? <div className="banner flag">{error}</div> : null;
  const messageOf = (code: string) => data.flags.find((f) => f.code === code)?.message ?? code;
  const label = (prefix: string, key: string) => {
    const full = `${prefix}.${key}`;
    return hasKey(full) ? t(full) : key;
  };
  const report = state.patient_report;
  const published = report?.status === "PUBLISHED";

  function submitReview(e: FormEvent) {
    e.preventDefault();
    run(
      () => api.addReview(data.id, { acknowledged_flags: acknowledged, interpretation, next_action: nextAction }),
      () => setInterpretation(""),
    );
  }

  return (
    <section className="card about-card review-panel" aria-labelledby="review-title">
      <h2 id="review-title">{t("review.title")}</h2>
      <p className="muted small">
        {t("review.state")}: <span className="status-pill">{label("review.state", state.review_state)}</span>
      </p>
      {!readOnly && (
        <form className="stack" onSubmit={submitReview}>
          {state.flag_codes.length > 0 && (
            <fieldset className="stack">
              <legend className="small">{t("review.acknowledge")}</legend>
              {state.flag_codes.map((code) => (
                <label key={code} className="check">
                  <input
                    type="checkbox"
                    checked={acknowledged.includes(code)}
                    onChange={(e) =>
                      setAcknowledged(
                        e.target.checked ? [...acknowledged, code] : acknowledged.filter((c) => c !== code),
                      )
                    }
                  />{" "}
                  <span>{messageOf(code)}</span>
                </label>
              ))}
            </fieldset>
          )}
          <label htmlFor="interpretation" className="muted small">
            {t("review.interpretation")}
          </label>
          <textarea
            id="interpretation"
            required
            maxLength={5000}
            rows={3}
            value={interpretation}
            onChange={(e) => setInterpretation(e.target.value)}
          />
          <label htmlFor="next_action" className="muted small">
            {t("review.nextAction")}
          </label>
          <select id="next_action" value={nextAction} onChange={(e) => setNextAction(e.target.value as NextAction)}>
            {NEXT_ACTIONS.map((a) => (
              <option key={a} value={a}>
                {label("review.action", a)}
              </option>
            ))}
          </select>
          <button type="submit" className="btn primary" disabled={!interpretation.trim()}>
            {t("review.save")}
          </button>
        </form>
      )}
      {state.reviews.length > 0 && (
        <ul className="muted small">
          {state.reviews.map((r) => (
            <li key={r.id}>
              {dateTime(r.created_at)} · {label("review.action", r.next_action)} · <bdi>{r.interpretation}</bdi>
              {state.flag_codes.every((c) => r.acknowledged_flags.includes(c)) ? "" : ` · ${t("review.flagsOpen")}`}
            </li>
          ))}
        </ul>
      )}

      <h3>{t("review.decisions")}</h3>
      {!readOnly && (
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            run(
              () => api.addDecision(data.id, decision, rationale),
              () => setRationale(""),
            );
          }}
        >
          <select
            aria-label={t("review.decision")}
            value={decision}
            onChange={(e) => setDecision(e.target.value as DecisionKind)}
          >
            {DECISIONS.map((d) => (
              <option key={d} value={d}>
                {label("review.decision", d)}
              </option>
            ))}
          </select>
          <input
            aria-label={t("review.rationale")}
            placeholder={t("review.rationale")}
            value={rationale}
            maxLength={2000}
            onChange={(e) => setRationale(e.target.value)}
          />
          <button type="submit" className="btn" disabled={rationale.trim().length < 3}>
            {t("review.record")}
          </button>
        </form>
      )}
      {state.decisions.length > 0 && (
        <ul className="muted small">
          {state.decisions.map((d) => (
            <li key={d.id}>
              {dateTime(d.created_at)} · {label("review.decision", d.kind)} · <bdi>{d.rationale}</bdi>
            </li>
          ))}
        </ul>
      )}

      {data.patient_id != null && (
        <>
          <h3>{t("review.patientReport")}</h3>
          <p className="muted small">{t("review.patientReportHint")}</p>
          {report && (
            <p className="small">
              <span className={`status-pill${published ? " ok" : " warn"}`}>
                {label("review.report", report.status)}
              </span>
              {report.published_at && (
                <span className="muted">
                  {" "}
                  · {t("review.publishedRevision", { n: String(report.published_revision_no) })} ·{" "}
                  {dateTime(report.published_at)}
                </span>
              )}
            </p>
          )}
          {report && report.revisions.length > 0 && (
            <blockquote className="small">
              <bdi>{report.revisions[report.revisions.length - 1].body}</bdi>
            </blockquote>
          )}
          {!readOnly && (
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                run(
                  () => api.addReportRevision(data.id, body, published ? reason : null),
                  () => {
                    setBody("");
                    setReason("");
                  },
                );
              }}
            >
              <label htmlFor="report_body" className="muted small">
                {published ? t("review.correction") : t("review.reportText")}
              </label>
              <textarea
                id="report_body"
                rows={4}
                maxLength={10000}
                value={body}
                onChange={(e) => setBody(e.target.value)}
              />
              {published && (
                <input
                  aria-label={t("review.reason")}
                  placeholder={t("review.reason")}
                  value={reason}
                  maxLength={500}
                  onChange={(e) => setReason(e.target.value)}
                />
              )}
              <button type="submit" className="btn" disabled={!body.trim() || (published && !reason.trim())}>
                {t("review.saveRevision")}
              </button>
            </form>
          )}
          {!readOnly && state.publish_blockers.length > 0 && (
            <ul className="small" aria-label={t("review.blockers")}>
              {state.publish_blockers.map((b) => (
                <li key={b}>{label("review.blocker", b)}</li>
              ))}
            </ul>
          )}
          {!readOnly && (
            <button
              type="button"
              className="btn primary"
              disabled={!report || state.publish_blockers.length > 0}
              onClick={() => run(() => api.publishReport(data.id))}
            >
              {t("review.publish")}
            </button>
          )}
        </>
      )}
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
    </section>
  );
}
