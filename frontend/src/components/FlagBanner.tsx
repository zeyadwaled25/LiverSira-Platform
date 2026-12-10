import type { Case, CaseField } from "../api";
import { useI18n } from "../i18n";
import { FlagIcon, InfoIcon } from "./Icons";
import { fieldName, flagText } from "./text";

export const fieldId = (field: CaseField) => `field-${field}`;

function goTo(field: CaseField, onReveal?: (field: CaseField) => void) {
  onReveal?.(field);
  // After a possible tab switch on small screens, so the field is rendered.
  requestAnimationFrame(() => {
    const el = document.getElementById(fieldId(field));
    el?.scrollIntoView?.({ behavior: "smooth", block: "center" });
    el?.focus?.({ preventScroll: true });
  });
}

/** The line at the top of Case review: the review flags, or that there are none. */
export default function FlagBanner({ data, onReveal }: { data: Case; onReveal?: (field: CaseField) => void }) {
  const { t, lang } = useI18n();
  const { flags } = data;
  if (flags.length === 0) {
    return (
      <div className="banner neutral" role="status">
        <FlagIcon />
        <span>
          {t("banner.none")}
          {data.compared && ` ${t("banner.confirmed")}`}
        </span>
      </div>
    );
  }
  const first = flags[0];
  // A flag about the case as a whole (or the whole report) is spelled out; field flags name the field.
  const spelled = flags.length === 1 && (first.field === "report" || first.code === "report_no_lesion_image_lesion");
  const names = [...new Set(flags.map((f) => fieldName(t, f)))].join(lang === "ar" ? "، " : ", ");
  return (
    <div className="banner flag" role="status">
      <FlagIcon />
      {spelled ? (
        <span>
          <strong>{t("banner.flag")}</strong> {flagText(t, first)}
        </span>
      ) : (
        <span>
          <strong>{flags.length === 1 ? t("banner.one") : t("banner.count", { n: flags.length })}</strong> {names}
        </span>
      )}
      {first.field !== "image" && (
        <button type="button" className="banner-link" onClick={() => goTo(first.field, onReveal)}>
          {t("banner.goTo")}
        </button>
      )}
    </div>
  );
}

/** Shown instead of a comparison when the user did not confirm one examination. */
export function NotComparedNote() {
  const { t } = useI18n();
  return (
    <div className="note" role="note">
      <InfoIcon />
      <span>
        <strong>{t("banner.separateStrong")}</strong> {t("banner.separate")}
      </span>
    </div>
  );
}
