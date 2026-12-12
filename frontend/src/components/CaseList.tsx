import { Link } from "react-router-dom";
import type { CaseSummary } from "../api";
import { useI18n } from "../i18n";
import { imageText, reportText } from "../pages/HistoryPage";
import { FlagIcon } from "./Icons";

/** A short list of cases (dashboard, patient page), each a link to its review. */
export default function CaseList({ items }: { items: CaseSummary[] }) {
  const { t, dateTime } = useI18n();
  return (
    <ul className="history compact">
      {items.map((c) => (
        <li key={c.id}>
          <Link to={`/cases/${c.id}`} className="card history-item">
            <span className="history-main">
              <strong>
                <bdi>{c.image_name}</bdi>
              </strong>
              <span className="muted small">{dateTime(c.created_at)}</span>
            </span>
            <span className="history-result">
              <span>{imageText(t, c)}</span>
              <span className="muted small">{reportText(t, c)}</span>
            </span>
            <span className="history-tags">
              {c.review_state && c.review_state !== "NOT_STARTED" ? (
                <span className="tag ok">{t("dash.reviewed")}</span>
              ) : (
                c.image_status === "ok" && <span className="tag">{t("dash.toReview")}</span>
              )}
              {c.flag_count > 0 && (
                <span className="tag flag">
                  <FlagIcon size={14} />{" "}
                  {c.flag_count === 1 ? t("history.oneFlag") : t("history.flags", { n: c.flag_count })}
                </span>
              )}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
