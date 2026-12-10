// Words for values that come from the API: flags, fields and checks are translated by their
// code; the API's English message is the fallback for a code this app does not know yet.
import type { CaseFlag } from "../api";
import { hasKey, type Key } from "../i18n";

type T = (key: Key, vars?: Record<string, string | number>) => string;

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
