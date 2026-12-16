import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type Dashboard } from "../api";
import { useAuth } from "../auth";
import { useI18n, type Key } from "../i18n";
import CaseList from "../components/CaseList";
import { Skeleton, SkeletonRows } from "../components/Skeleton";
import { FlagIcon, ShieldIcon, UploadIcon, UsersIcon, VerifiedIcon } from "../components/Icons";

/** The doctor's home: what needs attention, their numbers, and the newest cases. */
export default function DashboardPage() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const phase2 = !!user?.features?.phase2_registry;
  const verified = user?.verification_status === "APPROVED";

  useEffect(() => {
    api
      .dashboard()
      .then(setData)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [t]);

  const first = (user?.full_name ?? "").trim().split(/\s+/)[0];
  const tiles: { key: Key; value: number | undefined; to: string; tone?: string; sub?: string }[] = [
    { key: "dash.total", value: data?.cases_total, to: "/history" },
    { key: "dash.week", value: data?.cases_this_week, to: "/history?filter=week" },
    { key: "dash.flagged", value: data?.cases_flagged, to: "/history?filter=flagged", tone: "flag" },
    { key: "dash.pending", value: data?.cases_to_review, to: "/history?filter=review", tone: "action" },
  ];
  // One tile for patients: those who accepted (the doctor sees their cases), and under it the
  // requests the doctor sent that the patient has not answered yet.
  if (phase2) {
    tiles.push({
      key: "dash.patients",
      value: data?.patients_linked,
      to: "/patients",
      sub: data?.requests_waiting ? t("dash.waitingSub", { n: data.requests_waiting }) : undefined,
    });
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">{t("dash.eyebrow")}</div>
          <h1>
            {t("dash.hello", { name: first })}{" "}
            {verified && (
              <span className="verified-chip">
                <VerifiedIcon size={16} /> {t("verify.APPROVED")}
              </span>
            )}
          </h1>
          <p className="lead">{t("dash.lead")}</p>
        </div>
        <Link to="/new" className="btn primary">
          <UploadIcon /> {t("nav.new")}
        </Link>
      </div>

      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}

      <section className="stat-grid" aria-label={t("dash.numbers")} aria-busy={!data && !error}>
        {tiles.map((tile) => (
          <Link key={tile.key} to={tile.to} className={`card stat${tile.tone ? ` ${tile.tone}` : ""}`}>
            <span className="stat-value">{tile.value ?? (error ? "–" : <Skeleton />)}</span>
            <span className="stat-label">{t(tile.key)}</span>
            {tile.sub && <span className="stat-sub">{tile.sub}</span>}
          </Link>
        ))}
      </section>

      <div className="dash-grid">
        <div className="dash-main">
          {/* Until the numbers come, one placeholder card holds the place of the lists: "Check first" (only
              when something needs checking) would otherwise push "Recent cases" down as it appears, the
              page's largest layout shift (Lighthouse CLS 0.40 on a phone). */}
          {!data && !error && (
            <section className="card">
              <SkeletonRows rows={3} compact />
            </section>
          )}
          {!!data?.review_first?.length && (
            <section className="card" aria-label={t("dash.reviewFirst")}>
              <div className="section-head">
                <h2>{t("dash.reviewFirst")}</h2>
                <Link to="/history?filter=flagged" className="small">
                  {t("dash.all")}
                </Link>
              </div>
              <p className="muted small">{t("dash.reviewFirstHint")}</p>
              <CaseList items={data.review_first} />
            </section>
          )}
          {(data || error) && (
            <section className="card">
              <div className="section-head">
                <h2>{t("dash.recent")}</h2>
                <Link to="/history" className="small">
                  {t("dash.all")}
                </Link>
              </div>
              {data && data.recent.length === 0 ? (
                <div className="empty">
                  <p className="muted">{t("history.empty")}</p>
                  <Link to="/new" className="btn primary">
                    {t("history.start")}
                  </Link>
                </div>
              ) : (
                data && <CaseList items={data.recent} />
              )}
            </section>
          )}
        </div>

        <aside className="dash-side">
          <section className="card">
            <h2>{t("dash.todo")}</h2>
            <ul className="todo">
              {!verified && (
                <li>
                  <ShieldIcon />
                  <span>
                    {user?.verification_status === "PENDING" ? t("nudge.pending") : t("dash.todoVerify")}{" "}
                    {user?.verification_status !== "PENDING" && <Link to="/verification">{t("nudge.action")}</Link>}
                  </span>
                </li>
              )}
              {!!data?.cases_critical && (
                <li>
                  <FlagIcon />
                  <span>
                    {t("dash.todoCritical", { n: data.cases_critical })}{" "}
                    <Link to="/history?filter=flagged">{t("dash.open")}</Link>
                  </span>
                </li>
              )}
              {!!data?.cases_to_review && (
                <li>
                  <FlagIcon />
                  <span>
                    {t("dash.todoReview", { n: data.cases_to_review })}{" "}
                    <Link to="/history?filter=review">{t("dash.open")}</Link>
                  </span>
                </li>
              )}
              {phase2 && verified && (
                <li>
                  <UsersIcon />
                  <span>
                    {data?.requests_waiting
                      ? t("dash.todoWaiting", { n: data.requests_waiting })
                      : t("dash.todoPatients")}{" "}
                    <Link to="/patients">{t("nav.patients")}</Link>
                  </span>
                </li>
              )}
              {data && !data.cases_to_review && verified && !data.requests_waiting && (
                <li className="muted">{t("dash.allDone")}</li>
              )}
            </ul>
          </section>
          <section className="card">
            <h2>{t("dash.about")}</h2>
            <p className="muted small">{t("dash.aboutText")}</p>
            <Link to="/about" className="small">
              {t("nav.about")}
            </Link>
          </section>
        </aside>
      </div>
    </div>
  );
}
