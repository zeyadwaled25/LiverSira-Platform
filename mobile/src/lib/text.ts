// Words for values that come from the API: flags, fields, checks and statuses are translated by their
// code; the API's English message is the fallback for a code this app does not know yet. The same rules
// as the web app (frontend/src/components/text.ts, CaseList, HistoryPage).
import type { CaseFlag, CaseSummary } from "./api";
import { hasKey, type T } from "./i18n";

export function flagText(t: T, flag: CaseFlag): string {
  const key = `flag.${flag.code}`;
  return hasKey(key) ? t(key) : flag.message;
}

export function fieldName(t: T, flag: CaseFlag): string {
  const key = `field.${flag.field}`;
  return hasKey(key) ? t(key) : flag.field_name;
}

export function imageLabel(t: T, label: string | null): string {
  const key = `image.label.${label}`;
  return hasKey(key) ? t(key) : (label ?? "");
}

/** A translated label for a code, or the code itself. */
export function label(t: T, prefix: string, code: string): string {
  const key = `${prefix}.${code}`;
  return hasKey(key) ? t(key) : code;
}

export function imageText(t: T, c: CaseSummary): string {
  return c.image_status === "ok"
    ? t("history.image", { label: imageLabel(t, c.image_label) })
    : t("history.imageRejected");
}

export function reportText(t: T, c: CaseSummary): string {
  if (c.report_status === null) return t("history.noReport");
  if (c.report_status === "unavailable") return t("history.reportUnavailable");
  return c.same_exam ? t("history.reportSame") : t("history.reportSeparate");
}

/** Has the doctor reviewed this case? The same rule as the dashboard's "Waiting for your review" count. */
export function reviewStatus(c: CaseSummary): "done" | "pending" | null {
  if (c.review_state && c.review_state !== "NOT_STARTED") return "done";
  return c.image_status === "ok" ? "pending" : null;
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "") + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}

const PASSWORD_OK = (p: string) => p.length >= 8 && /[A-Za-z]/.test(p) && /\d/.test(p);
export { PASSWORD_OK as strongEnough };

/**
 * True when free text a person wrote (a note to a patient) reads left to right: its first letter is
 * not Arabic or Hebrew. An English note then stays left-aligned in the Arabic app.
 */
export function writtenLtr(text: string): boolean {
  const first = text.match(/[A-Za-zÀ-ɏ֐-ࣿיִ-﷿ﹰ-﻿]/)?.[0];
  return first !== undefined && !/[֐-ࣿיִ-﷿ﹰ-﻿]/.test(first);
}
