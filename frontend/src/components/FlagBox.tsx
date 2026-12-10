import type { ReactNode } from "react";
import type { CaseFlag } from "../api";
import { FlagIcon, InfoIcon } from "./Icons";

/** A review flag next to the field it is about: what to check, and the pipeline's code. */
export function FlagBox({ flag, label = false }: { flag: CaseFlag; label?: boolean }) {
  return (
    <div className="flag-box">
      <div className="flag-box-body">
        <FlagIcon />
        <span>
          {label && <strong>Review flag: </strong>}
          {flag.message}
        </span>
      </div>
      {flag.pipeline_code && <div className="flag-code">Pipeline flag: {flag.pipeline_code}</div>}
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
