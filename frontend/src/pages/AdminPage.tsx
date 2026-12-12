import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type Account, type AuditEvent, type QueueItem } from "../api";
import { useI18n } from "../i18n";
import { SkeletonRows } from "../components/Skeleton";

type Tab = "verifications" | "accounts" | "audit";

/** SYSTEM_ADMIN screens: verification queue, account status, audit trail. Metadata only. */
export default function AdminPage() {
  const { t } = useI18n();
  const [tab, setTab] = useState<Tab>("verifications");
  return (
    <div className="page">
      <h1>{t("admin.title")}</h1>
      <p className="lead">{t("admin.lead")}</p>
      <div className="row" role="tablist">
        {(["verifications", "accounts", "audit"] as Tab[]).map((name) => (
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
