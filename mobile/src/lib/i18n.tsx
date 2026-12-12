// English and Arabic. The words are shared with the web app; the direction (right-to-left for Arabic)
// is applied to the whole app at once, without restarting it.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { getLocales } from "expo-localization";
import { ar, en, type Lang } from "../shared/strings";
import { mobileAr, mobileEn } from "./mobileStrings";
import { LANG_KEY, storage } from "./storage";

export type { Lang };

const DICTS: Record<Lang, Record<string, string>> = {
  en: { ...en, ...mobileEn },
  ar: { ...ar, ...mobileAr },
};

/** True when a key exists, for codes that come from the API (flags, checks, statuses). */
export function hasKey(key: string): boolean {
  return key in DICTS.en;
}

export type T = (key: string, vars?: Record<string, string | number>) => string;

export function translate(lang: Lang, key: string, vars?: Record<string, string | number>): string {
  let text = DICTS[lang][key] ?? DICTS.en[key] ?? key;
  if (vars) for (const [k, v] of Object.entries(vars)) text = text.split(`{${k}}`).join(String(v));
  return text;
}

/** The API stores UTC; SQLite drops the zone, so a bare timestamp is UTC. */
export function formatDateTime(lang: Lang, iso: string): string {
  const value = /[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`;
  return new Date(value).toLocaleString(lang === "ar" ? "ar-EG-u-nu-latn" : "en", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

interface I18n {
  lang: Lang;
  rtl: boolean;
  setLang: (lang: Lang) => void;
  t: T;
  dateTime: (iso: string) => string;
}

const I18nContext = createContext<I18n | null>(null);

function deviceLang(): Lang {
  try {
    return getLocales()[0]?.languageCode === "ar" ? "ar" : "en";
  } catch {
    return "en";
  }
}

export function I18nProvider({ children, lang: fixed }: { children: ReactNode; lang?: Lang }) {
  const [lang, setLangState] = useState<Lang>(() => fixed ?? deviceLang());

  useEffect(() => {
    if (fixed) return;
    storage
      .get(LANG_KEY)
      .then((saved) => (saved === "en" || saved === "ar") && setLangState(saved))
      .catch(() => {});
  }, [fixed]);

  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    storage.set(LANG_KEY, next).catch(() => {});
  }, []);

  const value = useMemo<I18n>(
    () => ({
      lang,
      rtl: lang === "ar",
      setLang,
      t: (key, vars) => translate(lang, key, vars),
      dateTime: (iso) => formatDateTime(lang, iso),
    }),
    [lang, setLang],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n outside I18nProvider");
  return ctx;
}
