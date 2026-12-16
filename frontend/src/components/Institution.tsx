import { useI18n } from "../i18n";

/** The institution's own logo, when there is one: put the file in frontend/public/ and build with
 * VITE_INSTITUTION_LOGO=/institution-logo.svg (any image a browser shows; SVG or WebP keeps it small). Without it, a plain
 * building mark stands in. The name is "institution.name" in strings.ts. */
const LOGO_URL = (import.meta.env.VITE_INSTITUTION_LOGO as string | undefined) || "";

export function InstitutionLogo({ size = 28 }: { size?: number }) {
  if (LOGO_URL) {
    return <img src={LOGO_URL} alt="" width={size} height={size} decoding="async" className="institution-logo" />;
  }
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" className="institution-logo">
      <rect x="0.5" y="0.5" width="31" height="31" rx="7.5" fill="var(--card)" stroke="var(--border)" />
      <path d="M16 6.5 7 11.2V13h18v-1.8z" fill="var(--text-2)" />
      <path d="M9.5 14.5h2.6v8h-2.6zM14.7 14.5h2.6v8h-2.6zM19.9 14.5h2.6v8h-2.6z" fill="var(--text-2)" />
      <path d="M7 23.8h18v2.2H7z" fill="var(--text-2)" />
    </svg>
  );
}

/** The institution's name and logo, at the end of the header: the far side from the LiverSira name
 * (the right in English, the left in Arabic). */
export default function Institution() {
  const { t } = useI18n();
  const name = t("institution.name");
  return (
    <div className="institution" title={t("institution.label", { name })}>
      <span className="institution-name">{name}</span>
      <InstitutionLogo />
    </div>
  );
}
