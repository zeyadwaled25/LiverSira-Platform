import { ActivityIndicator, View } from "react-native";
import type { CheckId, ImageCheck, ImageValidation } from "../lib/api";
import { hasKey, useI18n } from "../lib/i18n";
import { colors, space } from "../lib/theme";
import { Banner, Button, Icon, Muted, Pill, Row, Txt, type IconName } from "./ui";

export const CHECK_ORDER: CheckId[] = ["file", "resolution", "colour", "sharpness", "exposure", "layout", "liver"];

export type ChecksState =
  | { kind: "running" }
  | { kind: "done"; result: ImageValidation }
  | { kind: "error"; message: string };

const ICONS: Record<ImageCheck["status"], { name: IconName; color: string }> = {
  pass: { name: "check-circle", color: colors.action },
  warn: { name: "flag", color: colors.flagText },
  fail: { name: "slash", color: colors.flagText },
  manual: { name: "help-circle", color: colors.text2 },
};

/** The checks run on the image before analysis, one row each, with their status. Analysis waits for them. */
export function ImageChecks({ state, onRetry }: { state: ChecksState; onRetry: () => void }) {
  const { t } = useI18n();

  function message(check: ImageCheck, result: ImageValidation): string {
    const key = `check.${check.id}.${check.status}`;
    if (!hasKey(key)) return check.message;
    return t(key, { format: result.format ?? "", width: result.width ?? "", height: result.height ?? "" });
  }

  if (state.kind === "error") {
    return (
      <Banner tone="flag" icon="slash" action={<Button small title={t("checks.retry")} onPress={onRetry} />}>
        <Txt weight="semibold" size={14} color={colors.flagText}>
          {t("checks.failed")}
        </Txt>
        <Muted>{state.message}</Muted>
      </Banner>
    );
  }

  const byId = new Map(state.kind === "done" ? state.result.checks.map((c) => [c.id, c]) : []);
  // A file that cannot be read has no other checks: show just that row.
  const ids = state.kind === "done" && !state.result.width ? (["file"] as CheckId[]) : CHECK_ORDER;
  return (
    <View style={{ gap: space.sm }} accessibilityLabel={t("checks.title")}>
      <Row style={{ justifyContent: "space-between" }}>
        <Txt weight="semibold">{t("checks.title")}</Txt>
        <Muted accessibilityLiveRegion="polite">
          {state.kind === "running" ? t("checks.running") : t("checks.done")}
        </Muted>
      </Row>
      {ids.map((id) => {
        const check = byId.get(id);
        const failed = check?.status === "fail";
        return (
          <View
            key={id}
            testID={`check-${id}`}
            style={{
              flexDirection: "row",
              gap: space.sm,
              padding: space.sm,
              borderRadius: 8,
              backgroundColor: failed ? colors.flagBg : check?.status === "warn" ? colors.disclaimerBg : colors.bg,
            }}
          >
            <View style={{ width: 20, paddingTop: 2 }}>
              {check ? (
                <Icon name={ICONS[check.status].name} size={16} color={ICONS[check.status].color} />
              ) : (
                <ActivityIndicator size="small" color={colors.action} />
              )}
            </View>
            <View style={{ flex: 1, gap: 2 }}>
              <Row wrap gap={6}>
                <Txt weight="semibold" size={14}>
                  {t(`check.${id}`)}
                </Txt>
                <Muted>{check ? t(`checks.status.${check.status}`) : t("checks.pending")}</Muted>
                {check?.heuristic && <Pill text={t("checks.heuristic")} />}
              </Row>
              {check && state.kind === "done" ? (
                <Txt size={13} color={failed ? colors.flagText : colors.text2}>
                  {message(check, state.result)}
                </Txt>
              ) : null}
            </View>
          </View>
        );
      })}
      {state.kind === "done" && state.result.checks.some((c) => c.heuristic) ? (
        <Muted>{t("checks.heuristicHint")}</Muted>
      ) : null}
    </View>
  );
}
