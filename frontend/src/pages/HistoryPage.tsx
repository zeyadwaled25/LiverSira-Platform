import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError, type CasePage, type CaseSummary } from "../api";
import { useI18n, type Key } from "../i18n";
import { FlagIcon } from "../components/Icons";
import { imageLabel } from "../components/text";

const PAGE = 10;
type Filter = "" | "flagged" | "clear";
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
  const { t, dateTime } = useI18n();
  const [params] = useSearchParams();
  const [filter, setFilter] = useState<Filter>(() =>
    params.get("filter") === "flagged" ? "flagged" : params.get("filter") === "clear" ? "clear" : "",
  );
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<CasePage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(query);
      setOffset(0);
    }, 300);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    const flagged = filter === "" ? undefined : filter === "flagged";
    api
      .cases({ flagged, q: search, limit: PAGE, offset })
      .then((p) => {
        setPage(p);
        setError(null);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : t("history.loadError")));
  }, [filter, search, offset, t]);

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
          placeholder={t("history.search")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label={t("history.search")}
        />
        <select
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value as Filter);
            setOffset(0);
          }}
          aria-label={t("history.filter")}
        >
          <option value="">{t("history.all")}</option>
          <option value="flagged">{t("history.flagged")}</option>
          <option value="clear">{t("history.clear")}</option>
        </select>
      </div>
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      {page && page.items.length === 0 && (
        <section className="card empty">
          <p>{search || filter ? t("history.noMatch") : t("history.empty")}</p>
          <Link to="/new" className="btn primary">
            {t("history.start")}
          </Link>
        </section>
      )}
      {page && page.items.length > 0 && (
        <>
          <ul className="history">
            {page.items.map((c) => (
              <li key={c.id}>
                <Link to={`/cases/${c.id}`} className="card history-item">
                  <span className="history-main">
                    <strong>
                      <bdi>{c.image_name}</bdi>
                    </strong>
                    <span className="muted small">{dateTime(c.created_at)}</span>
                    {c.expires_at && (
                      <span className="muted small">{t("history.expires", { date: dateTime(c.expires_at) })}</span>
                    )}
                  </span>
                  <span className="history-result">
                    <span>{imageText(t, c)}</span>
                    <span className="muted small">{reportText(t, c)}</span>
                  </span>
                  {c.flag_count > 0 ? (
                    <span className="tag flag">
                      <FlagIcon size={14} />{" "}
                      {c.flag_count === 1 ? t("history.oneFlag") : t("history.flags", { n: c.flag_count })}
                    </span>
                  ) : (
                    <span className="tag">{t("history.noFlags")}</span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
          <div className="pager">
            <button className="btn small" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
              {t("history.previous")}
            </button>
            <span className="muted small">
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
