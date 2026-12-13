// Words for the patient record screens: dates, comparison values and the summary's points to check.
import type { AttentionPoint, ImagingRow, LabRow } from "../api";
import { hasKey, type Key, type Lang } from "../i18n";
import { imageLabel } from "./text";

type T = (key: Key, vars?: Record<string, string | number>) => string;

/** A calendar day (YYYY-MM-DD, or a timestamp) in the user's language. */
export function formatDay(lang: Lang, iso: string): string {
  const day = iso.length === 10 ? `${iso}T00:00:00Z` : /[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`;
  return new Date(day).toLocaleDateString(lang === "ar" ? "ar-EG-u-nu-latn" : "en", {
    dateStyle: "medium",
    timeZone: iso.length === 10 ? "UTC" : undefined,
  });
}

/** Today as YYYY-MM-DD in the user's time zone (the default for a date field). */
export function today(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** A number without trailing zeros (12.50 -> 12.5). */
export function num(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return String(Math.round(value * 1000) / 1000);
}

export function rangeText(row: { low: number | null; high: number | null; unit: string }): string {
  const range = row.low !== null && row.high !== null ? `${num(row.low)}–${num(row.high)}` : row.high !== null ? `≤ ${num(row.high)}` : "";
  return [range, row.unit].filter(Boolean).join(" ");
}

export function mentionText(t: T, value: string | null): string {
  if (value === null) return "—";
  const key = `rec.mention.${value}`;
  return hasKey(key) ? t(key) : value;
}

/** One value of the examination comparison. */
export function imagingValue(t: T, field: ImagingRow["field"], value: string | number | null): string {
  switch (field) {
    case "image_status":
      return value ? t(`rec.imageStatus.${value}` as Key) : "—";
    case "image_label":
      return value ? imageLabel(t, String(value)) : "—";
    case "report_status":
      return t(`rec.reportStatus.${value ?? "none"}` as Key);
    case "lesion_mentioned":
      return mentionText(t, value === null ? null : String(value));
    case "next_action": {
      const key = `review.action.${value}`;
      return value && hasKey(key) ? t(key) : t("rec.notReviewed");
    }
    default:
      return value === null ? "—" : String(value);
  }
}

export function deltaText(row: LabRow): string {
  if (row.delta === null) return "—";
  const sign = row.delta > 0 ? "+" : "";
  const pct = row.delta_percent !== null ? ` (${sign}${num(row.delta_percent)}%)` : "";
  return `${sign}${num(row.delta)}${pct}`;
}

/** A point to check, in the user's language. */
export function attentionText(t: T, point: AttentionPoint): string {
  const vars: Record<string, string | number> = {};
  for (const [k, v] of Object.entries(point))
    if ((typeof v === "string" || typeof v === "number") && k !== "code") vars[k] = v;
  if (point.code === "image_label_changed") {
    vars.previous = imageLabel(t, String(point.previous));
    vars.current = imageLabel(t, String(point.current));
  }
  const key = `rec.att.${point.code}`;
  return hasKey(key) ? t(key, vars) : point.code;
}

/** Severity of a point, for its colour: flag (amber) or info (grey). */
export function attentionTone(point: AttentionPoint): "flag" | "info" {
  return ["latest_flags", "lab_worsened", "labs_worsened", "afp_high", "image_label_changed", "lesion_count_changed"].includes(point.code)
    ? "flag"
    : "info";
}
