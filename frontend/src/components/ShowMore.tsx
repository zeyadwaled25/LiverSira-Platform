import { useState } from "react";
import { useI18n } from "../i18n";

/** Rows shown at first, and added by each "Show more". */
export const STEP = 100;

/** A long list shows its first rows and the rest on request, so a page with hundreds of rows still
 * appears at once (the Patients table: 2,000 rows took ~1.5 s to paint at 4x CPU slowdown, 100 rows
 * 0.15 s). Every row shown is a real row: search in page, screen readers and printing work as usual. */
export function useShowMore<T>(items: T[], step = STEP) {
  const [count, setCount] = useState(step);
  return {
    shown: items.length > count ? items.slice(0, count) : items,
    hidden: Math.max(0, items.length - count),
    more: () => setCount((c) => c + step),
  };
}

export function ShowMoreButton({ hidden, more }: { hidden: number; more: () => void }) {
  const { t } = useI18n();
  if (hidden === 0) return null;
  return (
    <button type="button" className="btn small show-more" onClick={more}>
      {t("list.showMore", { n: hidden })}
    </button>
  );
}
