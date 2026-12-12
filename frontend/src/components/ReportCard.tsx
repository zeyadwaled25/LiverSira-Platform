import type { ReactNode } from "react";
import type { Case, CaseFlag, LesionCount, LesionMentioned } from "../api";
import { useI18n } from "../i18n";
import { FlagBox, InfoNote } from "./FlagBox";
import { fieldId } from "./FlagBanner";
import ReportText, { type Highlight } from "./ReportText";

function Quote({ text, highlighted }: { text: string; highlighted: boolean }) {
  const { t } = useI18n();
  return (
    <div className="quote">
      {t("report.fromReport")} <bdi dir="ltr">“{text}”</bdi>
      {highlighted && <span className="quote-hint"> · {t("report.highlighted")}</span>}
    </div>
  );
}

function Field({ id, name, children }: { id: string; name: string; children: ReactNode }) {
  return (
    <div className="field" id={id} tabIndex={-1}>
      <div className="field-name">{name}</div>
      <div className="field-value">{children}</div>
    </div>
  );
}

function MentionValue({ mention, flags, note }: { mention: LesionMentioned; flags: CaseFlag[]; note?: string }) {
  const { t } = useI18n();
  const value =
    mention.state === "inferred"
      ? mention.value === "Yes"
        ? t("mention.yes")
        : t("mention.no")
      : t(`mention.${mention.state}`);
  const detail =
    mention.state === "inferred"
      ? t("mention.inferred")
      : mention.state === "unclear"
        ? t("mention.unclear.detail")
        : mention.state === "not_mentioned"
          ? t("mention.not_mentioned.detail")
          : null;
  return (
    <>
      <strong>{value}</strong>
      {detail && <p className="field-detail">{detail}</p>}
      {mention.quote?.text && <Quote text={mention.quote.text} highlighted={mention.quote.start !== null} />}
      {note && <p className="field-detail">{t("note.lesion_mentioned")}</p>}
      {flags.map((f) => (
        <FlagBox key={f.code} flag={f} />
      ))}
    </>
  );
}

function CountValue({ count, flags }: { count: LesionCount; flags: CaseFlag[] }) {
  const { t } = useI18n();
  const value =
    count.state === "not_stated"
      ? t("count.not_stated")
      : count.state === "not_shown"
        ? t("count.not_shown")
        : count.label;
  return (
    <>
      <strong>{value}</strong>
      {count.state === "estimated" && <p className="field-detail">{t("count.estimated.detail")}</p>}
      {count.quote?.text && <Quote text={count.quote.text} highlighted={count.quote.start !== null} />}
      {flags.map((f) => (
        <FlagBox key={f.code} flag={f} />
      ))}
    </>
  );
}

export default function ReportCard({ data, onAddReport }: { data: Case; onAddReport?: () => void }) {
  const { t } = useI18n();
  const report = data.report;
  const flagsFor = (field: string) => data.flags.filter((f) => f.field === field);

  let body: ReactNode;
  if (report === null) {
    body = (
      <div className="card-section">
        <p>{t("report.none")}</p>
        {onAddReport && (
          <button type="button" className="btn" onClick={onAddReport}>
            {t("report.add")}
          </button>
        )}
      </div>
    );
  } else if (report.status === "unavailable") {
    body = (
      <>
        <div className="card-section">
          <div className="section-label">{t("report.original")}</div>
          <ReportText text={report.text} highlights={[]} />
        </div>
        <div className="card-section">
          <InfoNote>{t("report.unavailable")}</InfoNote>
        </div>
      </>
    );
  } else {
    const highlights: Highlight[] = [];
    for (const quote of [report.lesion_mentioned?.quote, report.lesion_count?.quote]) {
      if (quote && quote.start !== null && quote.end !== null) highlights.push({ start: quote.start, end: quote.end });
    }
    const mention = report.lesion_mentioned;
    const count = report.lesion_count;
    body = (
      <>
        <div className="card-section">
          <div className="section-label">{t("report.original")}</div>
          <ReportText text={report.text} highlights={highlights} />
        </div>
        <div className="card-section" id={fieldId("report")} tabIndex={-1}>
          <div className="section-label">{t("report.fields")}</div>
          {flagsFor("report").map((f) => (
            <FlagBox key={f.code} flag={f} label />
          ))}
          {report.fields_shown && (
            <div className="fields">
              {mention && (
                <Field id={fieldId("lesion_mentioned")} name={t("field.lesion_mentioned")}>
                  <MentionValue
                    mention={mention}
                    flags={flagsFor("lesion_mentioned")}
                    note={data.notes.lesion_mentioned}
                  />
                </Field>
              )}
              {count && (
                <Field id={fieldId("lesion_count")} name={t("field.lesion_count")}>
                  <CountValue count={count} flags={flagsFor("lesion_count")} />
                </Field>
              )}
            </div>
          )}
        </div>
      </>
    );
  }

  return (
    <section className="card case-card" aria-labelledby="report-title">
      <h2 className="card-title" id="report-title">
        {t("report.title")}
      </h2>
      {body}
    </section>
  );
}
