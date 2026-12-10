import type { ReactNode } from "react";
import type { CaseFlag } from "../api";
import { useI18n } from "../i18n";
import { FlagIcon, InfoIcon } from "./Icons";
import { flagText } from "./text";

/** A review flag next to the field it is about: what to check, and the pipeline's code. */
export function FlagBox({ flag, label = false }: { flag: CaseFlag; label?: boolean }) {
  const { t } = useI18n();
  return (
    <div className="flag-box">
      <div className="flag-box-body">
        <FlagIcon />
        <span>
          {label && <strong>{t("banner.flag")} </strong>}
          {flagText(t, flag)}
        </span>
      </div>
      {flag.pipeline_code && (
        <div className="flag-code">
          {t("report.pipelineFlag", { code: "" })}
          <code dir="ltr">{flag.pipeline_code}</code>
        </div>
      )}
    </div>
  );
}

/** A fact about the model or the data. Never asks the doctor to act. */
export function InfoNote({ children }: { children: ReactNode }) {
  return (
    <div className="note">
      <InfoIcon />
      <span>{children}</span>
    </div>
  );
}
