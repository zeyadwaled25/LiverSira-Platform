import type { CheckId, ImageCheck, ImageValidation } from "../api";
import { hasKey, useI18n } from "../i18n";
import { BlockedIcon, CheckIcon, FlagIcon, QuestionIcon } from "./Icons";

export const CHECK_ORDER: CheckId[] = ["file", "resolution", "colour", "sharpness", "exposure", "layout", "liver"];

export type ChecksState =
  | { kind: "running" }
  | { kind: "done"; result: ImageValidation }
  | { kind: "error"; message: string };

function StatusIcon({ status }: { status: ImageCheck["status"] | "pending" }) {
  if (status === "pending") return <span className="spinner small" aria-hidden="true" />;
  if (status === "pass") return <CheckIcon />;
  if (status === "warn") return <FlagIcon />;
  if (status === "fail") return <BlockedIcon />;
  return <QuestionIcon />;
}

interface Props {
  state: ChecksState;
  liverConfirmed: boolean;
  onLiverConfirmed: (value: boolean) => void;
  onRetry: () => void;
}

/** The checks run on the image before analysis, one row each, with their status. */
export default function ImageChecks({ state, liverConfirmed, onLiverConfirmed, onRetry }: Props) {
  const { t } = useI18n();

  function message(check: ImageCheck, result: ImageValidation): string {
    const key = `check.${check.id}.${check.status}`;
    if (!hasKey(key)) return check.message;
    return t(key, { format: result.format ?? "", width: result.width ?? "", height: result.height ?? "" });
  }

  const byId = new Map(state.kind === "done" ? state.result.checks.map((c) => [c.id, c]) : []);
  // A file that cannot be read has no other checks: show just that row.
  const ids = state.kind === "done" && !state.result.width ? (["file"] as CheckId[]) : CHECK_ORDER;

  return (
    <section className="checks" aria-labelledby="checks-title" aria-busy={state.kind === "running"}>
      <div className="checks-head">
        <h3 id="checks-title">{t("checks.title")}</h3>
        <span className="muted small" role="status">
          {state.kind === "running" ? t("checks.running") : state.kind === "done" ? t("checks.done") : ""}
        </span>
      </div>
      {state.kind === "error" ? (
        <div className="file-error" role="alert">
          <BlockedIcon />
          <div>
            <strong>{t("checks.failed")}</strong>
            <p className="muted small">{state.message}</p>
            <button type="button" className="btn small" onClick={onRetry}>
              {t("checks.retry")}
            </button>
          </div>
        </div>
      ) : (
        <ol className="check-list">
          {ids.map((id) => {
            const check = byId.get(id);
            const status = check?.status ?? "pending";
            return (
              <li key={id} className={`check-row ${status}`}>
                <span className="check-icon">
                  <StatusIcon status={status} />
                </span>
                <div className="check-body">
                  <div className="check-title">
                    <strong>{t(`check.${id}`)}</strong>
                    <span className="check-status">
                      {check ? t(`checks.status.${check.status}`) : t("checks.pending")}
                    </span>
                    {check?.heuristic && (
                      <span className="tag" title={t("checks.heuristicHint")}>
                        {t("checks.heuristic")}
                      </span>
                    )}
                  </div>
                  {check && state.kind === "done" && <p className="check-msg">{message(check, state.result)}</p>}
                  {id === "liver" && check && state.kind === "done" && state.result.ok && (
                    <label className="check liver-confirm">
                      <input
                        type="checkbox"
                        checked={liverConfirmed}
                        onChange={(e) => onLiverConfirmed(e.target.checked)}
                      />
                      <span>
                        <strong>{t("check.liver.confirm")}</strong>
                      </span>
                    </label>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      )}
      {state.kind === "done" && state.result.checks.some((c) => c.heuristic) && (
        <p className="muted small">
          <span className="tag">{t("checks.heuristic")}</span> {t("checks.heuristicHint")}
        </p>
      )}
    </section>
  );
}
