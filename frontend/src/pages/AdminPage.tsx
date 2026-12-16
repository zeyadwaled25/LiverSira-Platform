import { useCallback, useEffect, useState } from "react";
import {
  api,
  ApiError,
  type Account,
  type AuditEvent,
  type Monitoring as MonitoringData,
  type MonitoringMeasure,
  type QueueItem,
} from "../api";
import { useI18n, type Key } from "../i18n";
import { SkeletonRows } from "../components/Skeleton";

type Tab = "verifications" | "accounts" | "audit" | "monitoring";

/** SYSTEM_ADMIN screens: verification queue, account status, audit trail, model monitoring. Metadata and
 * aggregates only. */
export default function AdminPage() {
  const { t } = useI18n();
  const [tab, setTab] = useState<Tab>("verifications");
  return (
    <div className="page">
      <h1>{t("admin.title")}</h1>
      <p className="lead">{t("admin.lead")}</p>
      <div className="row" role="tablist">
        {(["verifications", "accounts", "audit", "monitoring"] as Tab[]).map((name) => (
          <button
            key={name}
            role="tab"
            aria-selected={tab === name}
            className={`btn small${tab === name ? " primary" : ""}`}
            onClick={() => setTab(name)}
          >
            {t(`admin.${name}`)}
          </button>
        ))}
      </div>
      {tab === "verifications" && <Verifications />}
      {tab === "accounts" && <Accounts />}
      {tab === "audit" && <Audit />}
      {tab === "monitoring" && <Monitoring />}
    </div>
  );
}

function useReason() {
  const { t } = useI18n();
  const [reasons, setReasons] = useState<Record<number, string>>({});
  const [error, setError] = useState<string | null>(null);
  const reasonFor = (id: number) => (reasons[id] ?? "").trim();
  const input = (id: number) => (
    <input
      aria-label={t("admin.reason")}
      placeholder={t("admin.reason")}
      value={reasons[id] ?? ""}
      onChange={(e) => setReasons({ ...reasons, [id]: e.target.value })}
    />
  );
  async function act(id: number, action: (reason: string) => Promise<unknown>, after: () => void) {
    const reason = reasonFor(id);
    if (reason.length < 3) {
      setError(t("admin.needReason"));
      return;
    }
    setError(null);
    try {
      await action(reason);
      setReasons({ ...reasons, [id]: "" });
      after();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
    }
  }
  return { input, act, error };
}

function Verifications() {
  const { t, dateTime } = useI18n();
  const [items, setItems] = useState<QueueItem[] | null>(null);
  const { input, act, error } = useReason();
  const load = useCallback(() => {
    api
      .verificationQueue()
      .then((page) => setItems(page.items))
      .catch(() => setItems([]));
  }, []);
  useEffect(load, [load]);
  if (!items) return <SkeletonRows rows={3} compact />;
  return (
    <section className="card about-card">
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      {items.length === 0 && <p className="muted">{t("admin.noPending")}</p>}
      {items.map((p) => (
        <div key={p.user_id} className="stack" style={{ maxWidth: "none", marginBottom: "1rem" }}>
          <strong>
            <bdi>{p.full_name}</bdi> · <bdi dir="ltr">{p.email}</bdi>
          </strong>
          <span className="muted small">
            <bdi>{p.license_number}</bdi> · <bdi>{p.license_authority}</bdi> · <bdi>{p.specialty}</bdi>
            {p.institution && (
              <>
                {" "}
                · <bdi>{p.institution}</bdi>
              </>
            )}
            {p.submitted_at && <> · {dateTime(p.submitted_at)}</>}
          </span>
          {input(p.user_id)}
          <div className="row">
            <button
              className="btn small primary"
              onClick={() => act(p.user_id, (r) => api.decideVerification(p.user_id, "approve", r), load)}
            >
              {t("admin.approve")}
            </button>
            <button
              className="btn small"
              onClick={() => act(p.user_id, (r) => api.decideVerification(p.user_id, "reject", r), load)}
            >
              {t("admin.reject")}
            </button>
          </div>
        </div>
      ))}
    </section>
  );
}

function Accounts() {
  const { t } = useI18n();
  const [q, setQ] = useState("");
  const [items, setItems] = useState<Account[]>([]);
  const { input, act, error } = useReason();
  const load = useCallback(() => {
    api
      .accounts(q)
      .then((page) => setItems(page.items))
      .catch(() => setItems([]));
  }, [q]);
  useEffect(load, [load]);
  return (
    <section className="card about-card">
      <input
        placeholder={t("admin.search")}
        aria-label={t("admin.search")}
        value={q}
        onChange={(e) => setQ(e.target.value)}
      />
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      <div className="table-wrap">
        <table className="data-table admin-table">
          <tbody>
            {items.map((a) => (
              <tr key={a.id}>
                <td>
                  <bdi>{a.full_name}</bdi>
                  <br />
                  <span className="muted small" dir="ltr">
                    {a.email}
                  </span>
                </td>
                <td>
                  {a.role} · {a.verification_status}
                </td>
                <td>
                  <span className={`status-pill${a.account_status === "ACTIVE" ? " ok" : " warn"}`}>
                    {a.account_status}
                  </span>
                </td>
                <td>
                  {input(a.id)}
                  <button
                    className="btn small"
                    onClick={() =>
                      act(
                        a.id,
                        (r) => api.setAccountStatus(a.id, a.account_status === "ACTIVE" ? "SUSPENDED" : "ACTIVE", r),
                        load,
                      )
                    }
                  >
                    {a.account_status === "ACTIVE" ? t("admin.suspend") : t("admin.reactivate")}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Audit() {
  const { t, dateTime } = useI18n();
  const [items, setItems] = useState<AuditEvent[]>([]);
  useEffect(() => {
    api
      .auditTrail()
      .then((page) => setItems(page.items))
      .catch(() => setItems([]));
  }, []);
  return (
    <section className="card about-card">
      <div className="table-wrap">
        <table className="data-table admin-table">
          <thead>
            <tr>
              <th>{t("admin.when")}</th>
              <th>{t("admin.action")}</th>
              <th>{t("admin.actor")}</th>
              <th>{t("admin.target")}</th>
              <th>{t("admin.outcome")}</th>
            </tr>
          </thead>
          <tbody>
            {items.map((e) => (
              <tr key={e.id}>
                <td>{dateTime(e.occurred_at)}</td>
                <td dir="ltr">{e.action}</td>
                <td dir="ltr">{e.actor_user_id ? `#${e.actor_user_id} ${e.actor_role ?? ""}` : "—"}</td>
                <td dir="ltr">{e.target_type ? `${e.target_type} ${e.target_id ?? ""}` : "—"}</td>
                <td>{e.outcome}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// The measures the NLP model card says to watch, and the headline ones, in the admin's words. The
// rest keep the AI monitoring script's own names (shown under "All measures").
const MEASURE_LABEL: Record<string, Key> = {
  needs_review: "admin.mon.m.needs_review",
  p1_lesion: "admin.mon.m.p1_lesion",
  count_empty: "admin.mon.m.count_empty",
  count_from_c3_above_0: "admin.mon.m.count_from_c3_above_0",
  "flag presence_count_conflict": "admin.mon.m.conflict",
  empty_input: "admin.mon.m.empty_input",
  not_ready_field_with_value: "admin.mon.m.not_ready",
};
const WINDOWS = [null, 30, 7] as const;

function percent(rate: number | null | undefined) {
  return rate === null || rate === undefined ? "–" : `${(rate * 100).toFixed(1)}%`;
}

function MeasureTable({ rows }: { rows: MonitoringMeasure[] }) {
  const { t } = useI18n();
  return (
    <div className="table-wrap">
      <table className="data-table admin-table">
        <thead>
          <tr>
            <th>{t("admin.mon.measure")}</th>
            <th>{t("admin.mon.here")}</th>
            <th>{t("admin.mon.baseline")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.measure} className={m.must_be_zero && m.count > 0 ? "warn" : undefined}>
              <td>
                {MEASURE_LABEL[m.measure] ? t(MEASURE_LABEL[m.measure]) : <bdi dir="ltr">{m.measure}</bdi>}
                {m.must_be_zero && <span className="muted small"> · {t("admin.mon.mustBeZero")}</span>}
              </td>
              <td dir="ltr">
                {percent(m.rate)} ({m.count})
              </td>
              <td dir="ltr">{m.baseline_count === null ? "–" : `${percent(m.baseline_rate)} (${m.baseline_count})`}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Counts({ rows }: { rows: [string, number | string][] }) {
  return (
    <dl className="versions mon-counts">
      {rows.map(([k, v]) => (
        <div key={k} className="version-row">
          <dt>{k}</dt>
          <dd dir="ltr">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

function ms(value: number) {
  return value < 10 ? value.toFixed(1) : Math.round(value).toString();
}

/** Response times per route template (this server process): count, p50, p95, p99 and max, in ms. */
function Latency({ data }: { data: NonNullable<MonitoringData["latency"]> }) {
  const { t, dateTime } = useI18n();
  return (
    <section className="card about-card" aria-label={t("admin.mon.speed")}>
      <h2>{t("admin.mon.speed")}</h2>
      <p className="muted small">{t("admin.mon.speedLead", { since: dateTime(data.since), n: data.window })}</p>
      {data.routes.length === 0 ? (
        <p className="muted">{t("admin.mon.speedEmpty")}</p>
      ) : (
        <div className="table-wrap">
          <table className="data-table admin-table">
            <thead>
              <tr>
                <th>{t("admin.mon.route")}</th>
                <th>{t("admin.mon.requests")}</th>
                <th>p50 (ms)</th>
                <th>p95 (ms)</th>
                <th>p99 (ms)</th>
                <th>{t("admin.mon.max")} (ms)</th>
                <th>{t("admin.mon.errors")}</th>
              </tr>
            </thead>
            <tbody>
              {data.routes.map((r) => (
                <tr key={r.route} className={r.errors > 0 ? "warn" : undefined}>
                  <td>
                    <bdi dir="ltr">{r.route}</bdi>
                  </td>
                  <td dir="ltr">{r.count}</td>
                  <td dir="ltr">{ms(r.p50_ms)}</td>
                  <td dir="ltr">{ms(r.p95_ms)}</td>
                  <td dir="ltr">{ms(r.p99_ms)}</td>
                  <td dir="ltr">{ms(r.max_ms)}</td>
                  <td dir="ltr">{r.errors}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

/** How the models behave on this server, beside the AI's Validation baseline. Counts only. */
function Monitoring() {
  const { t, dateTime } = useI18n();
  const [days, setDays] = useState<number | null>(null);
  const [data, setData] = useState<MonitoringData | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    setData(null);
    api
      .monitoring(days)
      .then(setData)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [days, t]);
  if (error)
    return (
      <div className="banner flag" role="alert">
        {error}
      </div>
    );
  if (!data) return <SkeletonRows rows={3} compact />;
  const { nlp, liver_filter: flt, cv, review_order: order } = data;
  const watch = nlp.measures.filter((m) => m.watch || m.measure in MEASURE_LABEL);
  const status = (name: string) =>
    ["succeeded", "rejected_input", "failed"].includes(name) ? t(`admin.mon.s.${name}` as Key) : name;
  return (
    <div className="stack" style={{ maxWidth: "none" }}>
      <p className="muted small">{t("admin.mon.lead")}</p>
      <label className="row">
        <span>{t("admin.mon.window")}</span>
        <select
          aria-label={t("admin.mon.window")}
          value={days ?? ""}
          onChange={(e) => setDays(e.target.value ? Number(e.target.value) : null)}
        >
          {WINDOWS.map((w) => (
            <option key={w ?? "all"} value={w ?? ""}>
              {w ? t("admin.mon.days", { n: w }) : t("admin.mon.all")}
            </option>
          ))}
        </select>
        <span className="muted small">{dateTime(data.generated_at)}</span>
      </label>
      {nlp.reports + nlp.failed + cv.images === 0 && <p className="muted">{t("admin.mon.empty")}</p>}

      <section className="card about-card" aria-label={t("admin.mon.reader")}>
        <h2>{t("admin.mon.reader")}</h2>
        <p className="muted">{t("admin.mon.reports", { n: nlp.reports, f: nlp.failed })}</p>
        {nlp.baseline ? (
          <p className="muted small">{t("admin.mon.baselineNote")}</p>
        ) : (
          <div className="banner flag">{t("admin.mon.noBaseline")}</div>
        )}
        {Object.keys(nlp.versions).length > 1 && (
          <div className="banner flag" role="alert">
            {t("admin.mon.manyVersions")}
          </div>
        )}
        <h3>{t("admin.mon.watch")}</h3>
        <MeasureTable rows={watch} />
        <details>
          <summary>{t("admin.mon.allMeasures")}</summary>
          <MeasureTable rows={nlp.measures} />
        </details>
        <h3>{t("admin.mon.versions")}</h3>
        <Counts rows={Object.entries({ ...nlp.model_versions, ...nlp.versions })} />
      </section>

      <section className="card about-card" aria-label={t("admin.mon.filter")}>
        <h2>{t("admin.mon.filter")}</h2>
        <p className="muted small">{t("admin.mon.filterLead")}</p>
        <Counts
          rows={[
            [t("admin.mon.f.measured"), flt.measured],
            [t("admin.mon.f.empty"), flt.empty_output],
            [t("admin.mon.f.dropped"), flt.dropped_any],
            [t("admin.mon.f.lesion"), flt.dropped_lesion_sentence],
            [t("admin.mon.f.under"), flt.kept_share_under_half],
            [t("admin.mon.f.median"), percent(flt.kept_share_median)],
          ]}
        />
        {flt.not_measured > 0 && <p className="muted small">{t("admin.mon.f.notMeasured", { n: flt.not_measured })}</p>}
      </section>

      <div className="about-grid">
        <section className="card" aria-label={t("admin.mon.image")}>
          <h2>{t("admin.mon.image")}</h2>
          <Counts
            rows={[
              [t("admin.mon.images"), cv.images],
              ...Object.entries(cv.statuses).map(([k, v]): [string, number] => [status(k), v]),
              ...Object.entries(cv.decisions).map(([k, v]): [string, number] => [k, v]),
            ]}
          />
        </section>
        <section className="card" aria-label={t("admin.mon.review")}>
          <h2>{t("admin.mon.review")}</h2>
          <Counts
            rows={(["critical", "review", "c3_count", "none"] as const).map((k): [string, number] => [
              t(`admin.mon.r.${k}`),
              order[k],
            ])}
          />
        </section>
      </div>
      {data.latency && <Latency data={data.latency} />}
    </div>
  );
}
