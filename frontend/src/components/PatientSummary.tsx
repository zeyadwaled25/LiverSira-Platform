import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type CaseBrief, type HistoryEntry, type PatientSummary as Summary } from "../api";
import { hasKey, useI18n } from "../i18n";
import { FlagIcon, InfoIcon } from "./Icons";
import { SkeletonCard } from "./Skeleton";
import {
  attentionText,
  attentionTone,
  deltaText,
  formatDay,
  imagingValue,
  mentionText,
  num,
  rangeText,
} from "./recordText";
import { imageLabel } from "./text";

/** Loads and shows the patient's whole status. ``compact``: the short version under the report on New case.
 * ``load``: the summary, already asked for by the page beside the patient (else the component asks). */
export default function PatientSummary({
  patientId,
  compact = false,
  load,
  onShown,
}: {
  patientId: number;
  compact?: boolean;
  load?: Promise<Summary>;
  /** Called once the summary (or its error) is on screen. */
  onShown?: () => void;
}) {
  const { t } = useI18n();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    setSummary(null);
    setFailed(false);
    (load ?? api.patientSummary(patientId)).then((s) => live && setSummary(s)).catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [patientId, load]);

  useEffect(() => {
    if (summary || failed) onShown?.();
  }, [summary, failed, onShown]);

  if (failed) return <p className="muted small">{t("common.error")}</p>;
  if (!summary) return <SkeletonCard />;
  return <SummaryView summary={summary} compact={compact} />;
}

export function SummaryView({ summary: s, compact = false }: { summary: Summary; compact?: boolean }) {
  const { t, lang } = useI18n();
  const sexKey = `patients.${s.sex}`;
  const sex = s.sex && hasKey(sexKey) ? t(sexKey) : null;
  const who =
    s.age !== null && sex ? t("rec.ageSex", { age: s.age, sex }) : s.age !== null ? t("rec.age", { age: s.age }) : sex;
  const latest = s.latest_examination;
  const changes = s.imaging_changes.filter((r) => r.changed);
  const labChanges = s.lab_changes.filter((r) => r.trend && r.trend !== "stable");

  return (
    <div className={`summary${compact ? " compact" : ""}`}>
      {who && <p className="muted small summary-who">{who}</p>}
      {!s.shared_history && (
        <div className="banner neutral small" role="note">
          <InfoIcon /> <span>{t("rec.notShared")}</span>
        </div>
      )}

      <section className="summary-block" aria-labelledby={`att-${s.patient_id}`}>
        <h3 id={`att-${s.patient_id}`}>{t("rec.attention")}</h3>
        {s.attention.length === 0 ? (
          <p className="muted small">{t("rec.nothingToCheck")}</p>
        ) : (
          <ul className="attention-list">
            {s.attention.map((p, i) => (
              <li key={i} className={attentionTone(p)}>
                {attentionTone(p) === "flag" ? <FlagIcon size={15} /> : <InfoIcon size={15} />}
                <span>{attentionText(t, p)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="summary-grid">
        <section className="summary-block">
          <h3>
            {t("rec.imaging")} <span className="muted small">· {t("rec.examCount", { n: s.examinations })}</span>
          </h3>
          {latest ? (
            <>
              <ExamLine label={t("rec.latestExam")} brief={latest} />
              {s.previous_examination && (
                <div className="summary-sub">
                  <strong className="small">{t("rec.sinceLast")}</strong>
                  {changes.length === 0 ? (
                    <p className="muted small">{t("rec.noChange")}</p>
                  ) : (
                    <ul className="plain small">
                      {changes.map((r) => (
                        <li key={r.field}>
                          {t(`rec.field.${r.field}`)}:{" "}
                          {t("rec.fromTo", {
                            from: imagingValue(t, r.field, r.previous),
                            to: imagingValue(t, r.field, r.current),
                          })}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </>
          ) : (
            <p className="muted small">{t("rec.noExams")}</p>
          )}
        </section>

        <section className="summary-block">
          <h3>{t("rec.labs")}</h3>
          {s.latest_labs ? (
            <>
              <p className="small">
                <strong>{t("rec.latestLabs", { date: formatDay(lang, s.latest_labs.taken_on) })}</strong>
              </p>
              {s.abnormal.length === 0 ? (
                <p className="muted small">{t("rec.allInRange")}</p>
              ) : (
                <>
                  <p className="muted small">{t("rec.outOfRange")}</p>
                  <ul className="chip-list">
                    {s.abnormal.map((a) => (
                      <li key={a.code} className={`lab-chip ${a.status}`} title={rangeText(a)}>
                        <bdi>
                          {a.name} {num(a.value)} {a.unit}
                        </bdi>{" "}
                        · {t(`rec.status.${a.status}`)}
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {!compact && labChanges.length > 0 && (
                <div className="summary-sub">
                  <strong className="small">{t("rec.labChanges")}</strong>
                  <ul className="plain small">
                    {labChanges.map((r) => (
                      <li key={r.code}>
                        <bdi>{r.name}</bdi>: <bdi>{t("rec.fromTo", { from: num(r.previous), to: num(r.current) })}</bdi>{" "}
                        <span className={`trend ${r.trend}`}>{t(`rec.trend.${r.trend!}`)}</span>
                        {r.delta !== null && (
                          <span className="muted">
                            {" "}
                            <bdi>{deltaText(r)}</bdi>
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          ) : (
            <p className="muted small">{t("rec.noLabs")}</p>
          )}
        </section>

        <section className="summary-block">
          <h3>{t("rec.medications")}</h3>
          <EntryList items={s.medications} empty={t("rec.noMedications")} />
          {!compact && s.past_medications.length > 0 && (
            <div className="summary-sub">
              <strong className="small">{t("rec.pastMedications")}</strong>
              <EntryList items={s.past_medications} empty="" />
            </div>
          )}
        </section>

        <section className="summary-block">
          <h3>{t("rec.procedures")}</h3>
          <EntryList items={s.procedures} empty={t("rec.noProcedures")} />
        </section>

        {(!compact || s.conditions.length > 0 || s.allergies.length > 0) && (
          <section className="summary-block">
            <h3>
              {t("rec.conditions")} · {t("rec.allergies")}
            </h3>
            <EntryList items={[...s.conditions, ...s.allergies]} empty={t("rec.none")} showKind />
          </section>
        )}
      </div>
    </div>
  );
}

function ExamLine({ label, brief }: { label: string; brief: CaseBrief }) {
  const { t, dateTime } = useI18n();
  return (
    <div className="exam-line">
      <p className="small">
        <strong>{label}</strong> · {dateTime(brief.created_at)} ·{" "}
        <Link to={`/cases/${brief.id}`}>
          <bdi>{brief.image_name}</bdi>
        </Link>
      </p>
      <ul className="plain small">
        <li>
          {t("rec.field.image_label")}:{" "}
          {brief.image_status === "ok" ? imageLabel(t, brief.image_label) : t("rec.imageStatus.rejected")}
        </li>
        {brief.report_status === "ok" && (
          <li>
            {t("rec.field.lesion_mentioned")}: {mentionText(t, brief.lesion_mentioned)}
            {brief.lesion_count !== null && (
              <>
                {" "}
                · {t("rec.field.lesion_count")}: {brief.lesion_count}
              </>
            )}
          </li>
        )}
        {brief.flag_count > 0 && (
          <li className="flag-text">
            <FlagIcon size={13} /> {t("rec.field.flag_count")}: {brief.flag_count}
          </li>
        )}
        <li>
          {t("rec.doctorReading")}:{" "}
          {brief.interpretation ? (
            <>
              <q>{brief.interpretation}</q> · {imagingValue(t, "next_action", brief.next_action)}
            </>
          ) : (
            <span className="muted">{t("rec.notReviewed")}</span>
          )}
        </li>
      </ul>
    </div>
  );
}

export function EntryList({
  items,
  empty,
  showKind = false,
}: {
  items: HistoryEntry[];
  empty: string;
  showKind?: boolean;
}) {
  const { t, lang } = useI18n();
  if (items.length === 0) return empty ? <p className="muted small">{empty}</p> : null;
  return (
    <ul className="entry-list">
      {items.map((e) => (
        <li key={e.id}>
          <strong>
            <bdi>{e.name}</bdi>
          </strong>
          {showKind && <span className="tag">{t(`rec.kind.${e.kind}`)}</span>}
          {e.detail && (
            <span className="muted small">
              {" "}
              · <bdi>{e.detail}</bdi>
            </span>
          )}
          <span className="muted small entry-dates">
            {" "}
            {e.kind === "procedure" && e.started_on && t("rec.on", { date: formatDay(lang, e.started_on) })}
            {e.kind !== "procedure" &&
              e.started_on &&
              !e.ended_on &&
              t("rec.since", { date: formatDay(lang, e.started_on) })}
            {e.ended_on &&
              t("rec.fromTo", {
                from: e.started_on ? formatDay(lang, e.started_on) : "…",
                to: formatDay(lang, e.ended_on),
              })}
          </span>
        </li>
      ))}
    </ul>
  );
}
