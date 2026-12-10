import type { Case, CaseField } from "../api";
import { FlagIcon, InfoIcon } from "./Icons";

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
  const { flags } = data;
  if (flags.length === 0) {
    return (
      <div className="banner neutral" role="status">
        <FlagIcon />
        <span>
          No review flags for this case.
          {data.compared && " Image and report were confirmed as the same examination."}
        </span>
      </div>
    );
  }
  const first = flags[0];
  // A flag about the case as a whole (or the whole report) is spelled out; field flags name the field.
  const spelled = flags.length === 1 && (first.field === "report" || first.code === "report_no_lesion_image_lesion");
  const names = [...new Set(flags.map((f) => f.field_name))].join(", ");
  return (
    <div className="banner flag" role="status">
      <FlagIcon />
      {spelled ? (
        <span>
          <strong>Review flag:</strong> {first.message}
        </span>
      ) : (
        <span>
          <strong>
            {flags.length} review {flags.length === 1 ? "flag" : "flags"}:
          </strong>{" "}
          {names}
        </span>
      )}
      {first.field !== "image" && (
        <button type="button" className="banner-link" onClick={() => goTo(first.field, onReveal)}>
          Go to field
        </button>
      )}
    </div>
  );
}

/** Shown instead of a comparison when the user did not confirm one examination. */
export function NotComparedNote() {
  return (
    <div className="note" role="note">
      <InfoIcon />
      <span>
        <strong>Image and report results are shown separately.</strong> They were not confirmed as the same examination,
        so they are not compared.
      </span>
    </div>
  );
}
