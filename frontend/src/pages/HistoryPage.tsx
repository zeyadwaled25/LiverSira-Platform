import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type CasePage, type CaseSummary } from "../api";
import { FlagIcon } from "../components/Icons";
import { dateTime } from "../format";

const PAGE = 10;
type Filter = "" | "flagged" | "clear";

function imageText(c: CaseSummary) {
  return c.image_status === "ok" ? `Image: ${c.image_label}` : "Image not analysed (CEUS or Doppler)";
}

function reportText(c: CaseSummary) {
  if (c.report_status === null) return "No report";
  if (c.report_status === "unavailable") return "Report not analysed";
  return c.same_exam ? "Report · same examination" : "Report · not compared";
}

export default function HistoryPage() {
  const [filter, setFilter] = useState<Filter>("");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<CasePage | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(query);
      setOffset(0);
    }, 300);
    return () => clearTimeout(t);
  }, [query]);

  useEffect(() => {
    const flagged = filter === "" ? undefined : filter === "flagged";
    api
      .cases({ flagged, q: search, limit: PAGE, offset })
      .then((p) => {
        setPage(p);
        setError(null);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Could not load the history."));
  }, [filter, search, offset]);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>History</h1>
          <p className="lead">Your saved cases, newest first. Open one to review it again, or delete it.</p>
        </div>
        <Link to="/" className="btn primary">
          New case
        </Link>
      </div>
      <div className="filters">
        <input
          placeholder="Search by image file name…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Search by image file name"
        />
        <select
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value as Filter);
            setOffset(0);
          }}
          aria-label="Review flags"
        >
          <option value="">All cases</option>
          <option value="flagged">With review flags</option>
          <option value="clear">No review flags</option>
        </select>
      </div>
      {error && (
        <div className="banner flag" role="alert">
          {error}
        </div>
      )}
      {page && page.items.length === 0 && (
        <section className="card empty">
          <p>{search || filter ? "No cases match." : "No cases yet."}</p>
          <Link to="/" className="btn primary">
            Start a new case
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
                    <strong>{c.image_name}</strong>
                    <span className="muted small">{dateTime(c.created_at)}</span>
                  </span>
                  <span className="history-result">
                    <span>{imageText(c)}</span>
                    <span className="muted small">{reportText(c)}</span>
                  </span>
                  {c.flag_count > 0 ? (
                    <span className="tag flag">
                      <FlagIcon size={14} /> {c.flag_count} review {c.flag_count === 1 ? "flag" : "flags"}
                    </span>
                  ) : (
                    <span className="tag">No review flags</span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
          <div className="pager">
            <button className="btn small" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
              Previous
            </button>
            <span className="muted small">
              {offset + 1}–{offset + page.items.length} of {page.total}
            </span>
            <button
              className="btn small"
              disabled={offset + PAGE >= page.total}
              onClick={() => setOffset(offset + PAGE)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
