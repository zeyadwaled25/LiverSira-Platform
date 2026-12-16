import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError, type CasePage, type CaseSummary } from "../api";
import { useI18n, type Key } from "../i18n";
import { CaseRow } from "../components/CaseList";
import { SkeletonRows } from "../components/Skeleton";
import { imageLabel } from "../components/text";

const PAGE = 10;
// The dashboard's tiles open History with the matching filter (?filter=review, ...).
const FILTERS = ["", "review", "reviewed", "flagged", "clear", "week"] as const;
type Filter = (typeof FILTERS)[number];
const FILTER_LABEL: Record<Filter, Key> = {
  "": "history.all",
  review: "history.toReview",
  reviewed: "history.reviewed",
  flagged: "history.flagged",
  clear: "history.clear",
  week: "history.week",
};

// "To check first" and "To review" list the cases in the review order: critical flags, then review
// flags, then counts the model estimated with no flag (newest first within each).
function query(filter: Filter) {
  if (filter === "flagged") return { flagged: true, sort: "priority" as const };
  if (filter === "clear") return { flagged: false };
  if (filter === "review") return { review: "pending" as const, sort: "priority" as const };
  if (filter === "reviewed") return { review: "done" as const };
  if (filter === "week") return { days: 7 };
  return {};
}
type T = (key: Key, vars?: Record<string, string | number>) => string;

export function imageText(t: T, c: CaseSummary) {
  return c.image_status === "ok"
    ? t("history.image", { label: imageLabel(t, c.image_label) })
    : t("history.imageRejected");
}

export function reportText(t: T, c: CaseSummary) {
  if (c.report_status === null) return t("history.noReport");
  if (c.report_status === "unavailable") return t("history.reportUnavailable");
  return c.same_exam ? t("history.reportSame") : t("history.reportSeparate");
}

export default function HistoryPage() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const asked = params.get("filter") ?? "";
  const filter: Filter = (FILTERS as readonly string[]).includes(asked) ? (asked as Filter) : "";
  const [text, setText] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<CasePage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(text);
      setOffset(0);
    }, 300);
    return () => clearTimeout(timer);
  }, [text]);

  // A newer search, filter or page cancels the request before it, so an older answer that arrives
  // late never replaces a newer one (and the server stops working on it).
  useEffect(() => {
    const request = new AbortController();
    const { signal } = request;
    setLoading(true);
    api
      .cases({ ...query(filter), q: search, limit: PAGE, offset }, signal)
      .then((p) => {
        if (signal.aborted) return;
        setPage(p);
        setError(null);
      })
      .catch((e) => !signal.aborted && setError(e instanceof ApiError ? e.message : t("history.loadError")))
      .finally(() => !signal.aborted && setLoading(false));
    return () => request.abort();
  }, [filter, search, offset, t]);

  function chooseFilter(next: Filter) {
    setOffset(0);
    setParams(next ? { filter: next } : {}, { replace: true });
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>{t("history.title")}</h1>
          <p className="lead">{t("history.lead")}</p>
        </div>
        <Link to="/new" className="btn primary">
          {t("nav.new")}
        </Link>
      </div>
      <div className="filters">
        <input
          type="search"
          placeholder={t("history.search")}
          value={text}
          onChange={(e) => setText(e.target.value)}
          aria-label={t("history.search")}
        />
        <select
          value={filter}
          onChange={(e) => chooseFilter(e.target.value as Filter)}
          aria-label={t("history.filter")}
        >
          {FILTERS.map((f) => (
            <option key={f} value={f}>
              {t(FILTER_LABEL[f])}
            </option>
          ))}
        </select>
      </div>
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      {!page && !error && <SkeletonRows rows={5} />}
      {page && page.items.length === 0 && !loading && (
        <section className="card empty">
          <p>{search || filter ? t("history.noMatch") : t("history.empty")}</p>
          <Link to="/new" className="btn primary">
            {t("history.start")}
          </Link>
        </section>
      )}
      {page && page.items.length > 0 && (
        <>
          <ul className={`history${loading ? " refreshing" : ""}`} aria-busy={loading}>
            {page.items.map((c) => (
              <li key={c.id}>
                <CaseRow c={c} showExpiry />
              </li>
            ))}
          </ul>
          <div className="pager">
            <button className="btn small" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
              {t("history.previous")}
            </button>
            <span className="muted small" aria-live="polite">
              {t("history.range", { from: offset + 1, to: offset + page.items.length, total: page.total })}
            </span>
            <button
              className="btn small"
              disabled={offset + PAGE >= page.total}
              onClick={() => setOffset(offset + PAGE)}
            >
              {t("history.next")}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
