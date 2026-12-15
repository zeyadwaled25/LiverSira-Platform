import { Link } from "react-router-dom";
import type { CaseSummary } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { imageText, reportText } from "../pages/HistoryPage";
import { FlagIcon } from "./Icons";

/** Has the doctor reviewed this case? The same rule as the dashboard's "Waiting for your review" count
 * and the History filters. */
export function reviewStatus(c: CaseSummary): "done" | "pending" | null {
  if (c.review_state && c.review_state !== "NOT_STARTED") return "done";
  return c.image_status === "ok" ? "pending" : null;
}

/** One case as a link to its review: the same row on the dashboard, History and a patient's page. */
export function CaseRow({ c, showExpiry = false }: { c: CaseSummary; showExpiry?: boolean }) {
  const { t, dateTime } = useI18n();
  const { user } = useAuth();
  const other = c.doctor_user_id !== undefined && c.doctor_user_id !== user?.id;
  const review = reviewStatus(c);
  return (
    <Link to={`/cases/${c.id}`} className="card history-item">
      <span className="history-main">
        <strong>
          <bdi>{c.image_name}</bdi>
        </strong>
        <span className="muted small">{dateTime(c.created_at)}</span>
        {other && <span className="muted small">{t("case.filedByShort", { name: c.doctor_name ?? "" })}</span>}
        {showExpiry && c.expires_at && (
          <span className="muted small">{t("history.expires", { date: dateTime(c.expires_at) })}</span>
        )}
      </span>
      <span className="history-result">
        <span>{imageText(t, c)}</span>
        <span className="muted small">{reportText(t, c)}</span>
      </span>
      <span className="history-tags">
        {other && <span className="tag">{t("case.readOnly")}</span>}
        {review === "done" && <span className="tag ok">{t("dash.reviewed")}</span>}
        {review === "pending" && !other && <span className="tag">{t("dash.toReview")}</span>}
        {c.review_priority === 1 && <span className="tag flag">{t("history.critical")}</span>}
        {c.flag_count > 0 ? (
          <span className="tag flag">
            <FlagIcon size={14} /> {c.flag_count === 1 ? t("history.oneFlag") : t("history.flags", { n: c.flag_count })}
          </span>
        ) : c.review_priority === 3 ? (
          <span className="tag flag">
            <FlagIcon size={14} /> {t("history.c3Count")}
          </span>
        ) : (
          <span className="tag">{t("history.noFlags")}</span>
        )}
      </span>
    </Link>
  );
}

/** A short list of cases (dashboard, patient page). */
export default function CaseList({ items }: { items: CaseSummary[] }) {
  return (
    <ul className="history compact">
      {items.map((c) => (
        <li key={c.id}>
          <CaseRow c={c} />
        </li>
      ))}
    </ul>
  );
}
