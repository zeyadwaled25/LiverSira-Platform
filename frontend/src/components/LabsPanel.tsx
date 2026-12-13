import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api, ApiError, type LabComparison, type LabResultSet, type LabTest } from "../api";
import { useI18n } from "../i18n";
import { InfoIcon } from "./Icons";
import { SkeletonRows } from "./Skeleton";
import { deltaText, formatDay, num, rangeText, today } from "./recordText";

const GROUPS = ["liver", "blood", "kidney", "tumour"] as const;

/** The patient's lab results: add a day's results, see them all, and compare any two. */
export default function LabsPanel({
  patientId,
  labs,
  onChange,
}: {
  patientId: number;
  labs: LabResultSet[];
  onChange: () => void;
}) {
  const { t } = useI18n();
  const [tests, setTests] = useState<LabTest[] | null>(null);
  useEffect(() => {
    api
      .labTests()
      .then(setTests)
      .catch(() => setTests([]));
  }, []);

  return (
    <div className="labs-panel">
      <section className="card">
        <h2>{t("rec.compareLabsTitle")}</h2>
        {labs.length < 2 ? (
          <p className="muted">{t("rec.compareLabsNeedTwo")}</p>
        ) : (
          <LabCompare patientId={patientId} labs={labs} />
        )}
      </section>
      <section className="card">
        <h2>{t("rec.labHistory")}</h2>
        {labs.length === 0 ? (
          <p className="muted">{t("rec.noLabs")}</p>
        ) : tests ? (
          <LabTable labs={labs} tests={tests} patientId={patientId} onChange={onChange} />
        ) : (
          <SkeletonRows />
        )}
      </section>
      <section className="card">
        <h2>{t("rec.addLabs")}</h2>
        {tests ? <LabForm patientId={patientId} tests={tests} onSaved={onChange} /> : <SkeletonRows />}
      </section>
    </div>
  );
}

function LabCompare({ patientId, labs }: { patientId: number; labs: LabResultSet[] }) {
  const { t, lang } = useI18n();
  const [pick, setPick] = useState<{ previous: number; current: number }>({
    previous: labs[1].id,
    current: labs[0].id,
  });
  const [data, setData] = useState<LabComparison | null>(null);
  // A new result moves the comparison to the two newest.
  useEffect(() => setPick({ previous: labs[1].id, current: labs[0].id }), [labs]);
  useEffect(() => {
    let live = true;
    api
      .compareLabs(patientId, pick.previous, pick.current)
      .then((d) => live && setData(d))
      .catch(() => live && setData(null));
    return () => {
      live = false;
    };
  }, [patientId, pick.previous, pick.current]);

  const option = (l: LabResultSet) => (
    <option key={l.id} value={l.id}>
      {formatDay(lang, l.taken_on)}
    </option>
  );
  return (
    <>
      <div className="compare-pickers">
        <label className="stack small">
          {t("rec.previous")}
          <select value={pick.previous} onChange={(e) => setPick({ ...pick, previous: Number(e.target.value) })}>
            {labs.map(option)}
          </select>
        </label>
        <label className="stack small">
          {t("rec.current")}
          <select value={pick.current} onChange={(e) => setPick({ ...pick, current: Number(e.target.value) })}>
            {labs.map(option)}
          </select>
        </label>
      </div>
      {!data ? (
        <SkeletonRows />
      ) : (
        <div className="table-wrap">
          <table className="data-table lab-table">
            <thead>
              <tr>
                <th scope="col">{t("rec.test")}</th>
                <th scope="col">{data.previous ? formatDay(lang, data.previous.taken_on) : t("rec.previous")}</th>
                <th scope="col">{data.current ? formatDay(lang, data.current.taken_on) : t("rec.current")}</th>
                <th scope="col">{t("rec.change")}</th>
                <th scope="col">{t("rec.range")}</th>
              </tr>
            </thead>
            <tbody>
              {data.rows.map((r) => (
                <tr key={r.code}>
                  <th scope="row">
                    <bdi>{r.name}</bdi>
                  </th>
                  <td className={`num ${r.previous_status ?? ""}`}>
                    <bdi>{num(r.previous)}</bdi>
                  </td>
                  <td className={`num ${r.current_status ?? ""}`}>
                    <bdi>{num(r.current)}</bdi>
                    {r.current_status && r.current_status !== "normal" && (
                      <span className="lab-mark"> {t(`rec.status.${r.current_status}`)}</span>
                    )}
                  </td>
                  <td className="num">
                    <bdi>{deltaText(r)}</bdi>{" "}
                    {r.trend && <span className={`trend ${r.trend}`}>{t(`rec.trend.${r.trend}`)}</span>}
                  </td>
                  <td className="num muted">
                    <bdi>{rangeText(r)}</bdi>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">
            <InfoIcon size={14} /> {t("rec.rangeNote")}
          </p>
        </div>
      )}
    </>
  );
}

function LabTable({
  labs,
  tests,
  patientId,
  onChange,
}: {
  labs: LabResultSet[];
  tests: LabTest[];
  patientId: number;
  onChange: () => void;
}) {
  const { t, lang } = useI18n();
  const shown = tests.filter((x) => labs.some((l) => x.code in l.results));
  const [removing, setRemoving] = useState<number | null>(null);
  return (
    <div className="table-wrap">
      <table className="data-table lab-table">
        <thead>
          <tr>
            <th scope="col">{t("rec.test")}</th>
            {labs.map((l) => (
              <th scope="col" key={l.id}>
                {formatDay(lang, l.taken_on)}
                {l.recorded_by_me && (
                  <button type="button" className="link-btn small" onClick={() => setRemoving(l.id)}>
                    {t("rec.remove")}
                  </button>
                )}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.map((x) => (
            <tr key={x.code}>
              <th scope="row">
                <bdi>{x.name}</bdi> <span className="muted small">{x.unit}</span>
              </th>
              {labs.map((l) => {
                const v = l.results[x.code];
                const status = v === undefined ? "" : x.low !== null && v < x.low ? "low" : x.high !== null && v > x.high ? "high" : "";
                return (
                  <td key={l.id} className={`num ${status}`}>
                    <bdi>{v === undefined ? "—" : num(v)}</bdi>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {removing !== null && (
        <RemoveForm
          onCancel={() => setRemoving(null)}
          onRemove={async (reason) => {
            await api.removeLabs(patientId, removing, reason);
            setRemoving(null);
            onChange();
          }}
        />
      )}
    </div>
  );
}

function LabForm({ patientId, tests, onSaved }: { patientId: number; tests: LabTest[]; onSaved: () => void }) {
  const { t } = useI18n();
  const [day, setDay] = useState(today());
  const [values, setValues] = useState<Record<string, string>>({});
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const grouped = useMemo(() => GROUPS.map((g) => [g, tests.filter((x) => x.group === g)] as const), [tests]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const results: Record<string, number> = {};
    for (const [code, raw] of Object.entries(values)) {
      const v = toNumber(raw);
      if (v === null) continue;
      if (Number.isNaN(v)) {
        setError(t("rec.badNumber", { test: tests.find((x) => x.code === code)?.name ?? code }));
        return;
      }
      results[code] = v;
    }
    if (Object.keys(results).length === 0) {
      setError(t("rec.labsNeedOne"));
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await api.addLabs(patientId, { taken_on: day, results, note: note.trim() || null });
      setValues({});
      setNote("");
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="stack lab-form" onSubmit={submit}>
      <p className="muted small">{t("rec.labHint")}</p>
      <label className="stack small lab-date">
        {t("rec.labDate")}
        <input type="date" required value={day} max={today()} onChange={(e) => setDay(e.target.value)} />
      </label>
      {grouped.map(([group, list]) => (
        <fieldset key={group} className="lab-group">
          <legend>{t(`rec.labGroup.${group}`)}</legend>
          <div className="lab-inputs">
            {list.map((x) => (
              <label key={x.code} className="stack small">
                <span>
                  <bdi>{x.name}</bdi> <span className="muted">{x.unit}</span>
                </span>
                <input
                  type="text"
                  inputMode="decimal"
                  autoComplete="off"
                  dir="ltr"
                  value={values[x.code] ?? ""}
                  placeholder={rangeText({ ...x, unit: "" })}
                  onChange={(e) => {
                    setSaved(false);
                    setValues({ ...values, [x.code]: e.target.value });
                  }}
                />
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <label className="stack small">
        {t("rec.labNote")}
        <input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
      </label>
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      <div className="row">
        <button type="submit" className="btn primary" disabled={saving}>
          {t("rec.saveLabs")}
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

/** A typed value as a number: Arabic-Indic digits and a decimal comma are accepted. Empty: null. */
export function toNumber(raw: string): number | null {
  const v = raw
    .trim()
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660))
    .replace(/[٫,]/g, ".");
  if (v === "") return null;
  return /^\d*\.?\d+$|^\d+\.$/.test(v) ? Number(v) : NaN;
}

/** Asks why an entry is wrong before removing it (the reason is kept). */
export function RemoveForm({ onCancel, onRemove }: { onCancel: () => void; onRemove: (reason: string) => Promise<void> }) {
  const { t } = useI18n();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className="remove-form row"
      onSubmit={async (e) => {
        e.preventDefault();
        try {
          await onRemove(reason.trim());
        } catch (err) {
          setError(err instanceof ApiError ? err.message : t("common.error"));
        }
      }}
    >
      <label className="stack small grow">
        {t("rec.removeReason")}
        <input value={reason} minLength={3} maxLength={500} required autoFocus onChange={(e) => setReason(e.target.value)} />
      </label>
      <button type="submit" className="btn small danger">
        {t("rec.removeConfirm")}
      </button>
      <button type="button" className="btn small ghost" onClick={onCancel}>
        {t("rec.cancel")}
      </button>
      {error && (
        <span className="small flag-text" role="alert">
          {error}
        </span>
      )}
    </form>
  );
}
