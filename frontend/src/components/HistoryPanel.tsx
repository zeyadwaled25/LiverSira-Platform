import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type HistoryEntry, type HistoryKind, type PatientRecord } from "../api";
import { useI18n } from "../i18n";
import { RemoveForm } from "./LabsPanel";
import { formatDay, today } from "./recordText";

const KINDS: HistoryKind[] = ["procedure", "medication", "condition", "allergy"];

// Suggestions only: the doctor can type anything.
const SUGGESTIONS: Record<HistoryKind, string[]> = {
  procedure: [
    "Microwave ablation (MWA)",
    "Radiofrequency ablation (RFA)",
    "TACE",
    "TARE (Y-90)",
    "Percutaneous ethanol injection (PEI)",
    "Liver resection",
    "Liver transplant",
    "Cholecystectomy",
    "Band ligation of varices",
    "Liver biopsy",
  ],
  medication: [
    "Sofosbuvir",
    "Daclatasvir",
    "Ledipasvir/Sofosbuvir",
    "Entecavir",
    "Tenofovir",
    "Sorafenib",
    "Lenvatinib",
    "Atezolizumab + Bevacizumab",
    "Propranolol",
    "Spironolactone",
    "Furosemide",
    "Lactulose",
    "Rifaximin",
    "Ursodeoxycholic acid",
  ],
  condition: [
    "Hepatitis C",
    "Hepatitis B",
    "Liver cirrhosis",
    "Fatty liver (MASLD)",
    "Diabetes",
    "Hypertension",
    "Portal hypertension",
    "Ascites",
    "Oesophageal varices",
  ],
  allergy: ["Penicillin", "Sulfa drugs", "Iodinated contrast", "NSAIDs"],
};

/** The medical history: procedures, medicines (current and stopped), conditions, allergies, and a timeline. */
export default function HistoryPanel({
  patientId,
  record,
  onChange,
}: {
  patientId: number;
  record: PatientRecord;
  onChange: () => void;
}) {
  const { t } = useI18n();
  const by = (kind: HistoryKind) => record.history.filter((e) => e.kind === kind);
  const meds = by("medication");
  return (
    <div className="history-panel">
      <div className="record-grid">
        <section className="card">
          <h2>{t("rec.procedures")}</h2>
          <Entries patientId={patientId} items={by("procedure")} empty={t("rec.noProcedures")} onChange={onChange} />
        </section>
        <section className="card">
          <h2>{t("rec.medications")}</h2>
          <Entries
            patientId={patientId}
            items={meds.filter((m) => m.active)}
            empty={t("rec.noMedications")}
            onChange={onChange}
          />
          {meds.some((m) => !m.active) && (
            <>
              <h3 className="small">{t("rec.pastMedications")}</h3>
              <Entries patientId={patientId} items={meds.filter((m) => !m.active)} empty="" onChange={onChange} />
            </>
          )}
        </section>
        <section className="card">
          <h2>{t("rec.conditions")}</h2>
          <Entries patientId={patientId} items={by("condition")} empty={t("rec.none")} onChange={onChange} />
        </section>
        <section className="card">
          <h2>{t("rec.allergies")}</h2>
          <Entries patientId={patientId} items={by("allergy")} empty={t("rec.none")} onChange={onChange} />
        </section>
      </div>
      <section className="card">
        <h2>{t("rec.addHistory")}</h2>
        <HistoryForm patientId={patientId} onSaved={onChange} />
      </section>
      <section className="card">
        <h2>{t("rec.timeline")}</h2>
        <Timeline record={record} />
      </section>
    </div>
  );
}

function Entries({
  patientId,
  items,
  empty,
  onChange,
}: {
  patientId: number;
  items: HistoryEntry[];
  empty: string;
  onChange: () => void;
}) {
  const { t, lang } = useI18n();
  const [action, setAction] = useState<{ id: number; kind: "stop" | "remove" } | null>(null);
  const [stopOn, setStopOn] = useState(today());
  const [error, setError] = useState<string | null>(null);
  if (items.length === 0) return empty ? <p className="muted small">{empty}</p> : null;
  return (
    <ul className="entry-list editable">
      {items.map((e) => (
        <li key={e.id}>
          <div className="entry-head">
            <strong>
              <bdi>{e.name}</bdi>
            </strong>
            {(e.kind === "medication" || e.kind === "condition") && (
              <span className={`tag${e.active ? " ok" : ""}`}>{e.active ? t("rec.active") : t("rec.stopped")}</span>
            )}
          </div>
          {e.detail && (
            <p className="small">
              <bdi>{e.detail}</bdi>
            </p>
          )}
          <p className="muted small">
            {e.kind === "procedure" && e.started_on && t("rec.on", { date: formatDay(lang, e.started_on) })}
            {e.kind !== "procedure" && e.started_on && !e.ended_on && t("rec.since", { date: formatDay(lang, e.started_on) })}
            {e.ended_on &&
              t("rec.fromTo", { from: e.started_on ? formatDay(lang, e.started_on) : "…", to: formatDay(lang, e.ended_on) })}
            {e.recorded_by_name && !e.recorded_by_me && <> · {t("rec.recordedBy", { name: e.recorded_by_name })}</>}
          </p>
          <div className="row entry-actions">
            {e.active && (
              <button type="button" className="link-btn small" onClick={() => setAction({ id: e.id, kind: "stop" })}>
                {t("rec.stop")}
              </button>
            )}
            {e.recorded_by_me && (
              <button type="button" className="link-btn small" onClick={() => setAction({ id: e.id, kind: "remove" })}>
                {t("rec.remove")}
              </button>
            )}
          </div>
          {action?.id === e.id && action.kind === "stop" && (
            <form
              className="row remove-form"
              onSubmit={async (ev) => {
                ev.preventDefault();
                try {
                  await api.stopHistory(patientId, e.id, stopOn);
                  setAction(null);
                  onChange();
                } catch (err) {
                  setError(err instanceof ApiError ? err.message : t("common.error"));
                }
              }}
            >
              <label className="stack small">
                {t("rec.stopOn")}
                <input
                  type="date"
                  required
                  value={stopOn}
                  min={e.started_on ?? undefined}
                  max={today()}
                  onChange={(ev) => setStopOn(ev.target.value)}
                />
              </label>
              <button type="submit" className="btn small">
                {t("rec.save")}
              </button>
              <button type="button" className="btn small ghost" onClick={() => setAction(null)}>
                {t("rec.cancel")}
              </button>
              {error && (
                <span className="small flag-text" role="alert">
                  {error}
                </span>
              )}
            </form>
          )}
          {action?.id === e.id && action.kind === "remove" && (
            <RemoveForm
              onCancel={() => setAction(null)}
              onRemove={async (reason) => {
                await api.removeHistory(patientId, e.id, reason);
                setAction(null);
                onChange();
              }}
            />
          )}
        </li>
      ))}
    </ul>
  );
}

function HistoryForm({ patientId, onSaved }: { patientId: number; onSaved: () => void }) {
  const { t } = useI18n();
  const [kind, setKind] = useState<HistoryKind>("procedure");
  const [name, setName] = useState("");
  const [detail, setDetail] = useState("");
  const [startedOn, setStartedOn] = useState("");
  const [endedOn, setEndedOn] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const hasEnd = kind === "medication" || kind === "condition";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.addHistory(patientId, {
        kind,
        name: name.trim(),
        detail: detail.trim() || null,
        started_on: startedOn || null,
        ended_on: hasEnd && endedOn ? endedOn : null,
      });
      setName("");
      setDetail("");
      setStartedOn("");
      setEndedOn("");
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="stack history-form" onSubmit={submit}>
      <div className="kind-picker" role="radiogroup" aria-label={t("rec.kind")}>
        {KINDS.map((k) => (
          <button
            key={k}
            type="button"
            role="radio"
            aria-checked={kind === k}
            className={kind === k ? "active" : ""}
            onClick={() => {
              setKind(k);
              setSaved(false);
            }}
          >
            {t(`rec.kind.${k}`)}
          </button>
        ))}
      </div>
      <label className="stack small">
        {t("rec.name")}
        <input
          required
          maxLength={200}
          value={name}
          list={`suggest-${kind}`}
          placeholder={t(`rec.namePlaceholder.${kind}`)}
          onChange={(e) => {
            setName(e.target.value);
            setSaved(false);
          }}
        />
        <datalist id={`suggest-${kind}`}>
          {SUGGESTIONS[kind].map((s) => (
            <option key={s} value={s} />
          ))}
        </datalist>
      </label>
      <label className="stack small">
        {t("rec.detail")}
        <textarea
          rows={2}
          maxLength={2000}
          value={detail}
          placeholder={t(`rec.detailPlaceholder.${kind}`)}
          onChange={(e) => setDetail(e.target.value)}
        />
      </label>
      <div className="row">
        <label className="stack small">
          {t(`rec.startedOn.${kind}`)}
          <input type="date" value={startedOn} max={today()} onChange={(e) => setStartedOn(e.target.value)} />
        </label>
        {hasEnd && (
          <label className="stack small">
            {t("rec.endedOn")}
            <input
              type="date"
              value={endedOn}
              min={startedOn || undefined}
              max={today()}
              onChange={(e) => setEndedOn(e.target.value)}
            />
          </label>
        )}
      </div>
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      <div className="row">
        <button type="submit" className="btn primary" disabled={saving || !name.trim()}>
          {t("rec.save")}
        </button>
        {saved && (
          <span className="muted small" role="status">
            {t("rec.saved")}
          </span>
        )}
      </div>
    </form>
  );
}

function Timeline({ record }: { record: PatientRecord }) {
  const { t, lang } = useI18n();
  if (record.timeline.length === 0) return <p className="muted small">{t("rec.noTimeline")}</p>;
  return (
    <ol className="timeline">
      {record.timeline.map((item, i) => (
        <li key={`${item.kind}-${item.ref_id}-${i}`} className={`tl-${item.kind}`}>
          <span className="tl-date">{formatDay(lang, item.on)}</span>
          <span className="tl-kind tag">{t(`rec.tl.${item.kind}`)}</span>
          {item.kind === "examination" ? (
            <Link to={`/cases/${item.ref_id}`}>
              <bdi>{item.title}</bdi>
            </Link>
          ) : (
            <bdi>{item.title}</bdi>
          )}
        </li>
      ))}
    </ol>
  );
}
