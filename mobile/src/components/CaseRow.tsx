import { router } from "expo-router";
import { Pressable, View } from "react-native";
import type { CaseSummary } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useI18n } from "../lib/i18n";
import { imageText, reportText, reviewStatus } from "../lib/text";
import { colors, radius, space } from "../lib/theme";
import { Icon, Muted, Pill, Row, Txt } from "./ui";

/** One case as a link to its review: the same row on the dashboard, History and a patient's page. */
export function CaseRow({ c, showExpiry = false }: { c: CaseSummary; showExpiry?: boolean }) {
  const { t, dateTime, rtl } = useI18n();
  const { user } = useAuth();
  const other = c.doctor_user_id !== undefined && c.doctor_user_id !== user?.id;
  const review = reviewStatus(c);
  return (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push(`/case/${c.id}`)}
      style={({ pressed }) => ({
        backgroundColor: colors.card,
        borderRadius: radius,
        borderWidth: 1,
        borderColor: colors.border,
        padding: space.md,
        gap: 6,
        opacity: pressed ? 0.8 : 1,
      })}
    >
      <Row>
        <View style={{ flex: 1 }}>
          <Txt weight="semibold" numberOfLines={1} ltr={!rtl}>
            {c.image_name}
          </Txt>
          <Muted>{dateTime(c.created_at)}</Muted>
        </View>
        <Icon name={rtl ? "chevron-left" : "chevron-right"} color={colors.text2} />
      </Row>
      <Txt size={14}>{imageText(t, c)}</Txt>
      <Muted>{reportText(t, c)}</Muted>
      {other && <Muted>{t("case.filedByShort", { name: c.doctor_name ?? "" })}</Muted>}
      {showExpiry && c.expires_at ? <Muted>{t("history.expires", { date: dateTime(c.expires_at) })}</Muted> : null}
      <Row wrap gap={6}>
        {other && <Pill text={t("case.readOnly")} />}
        {review === "done" && <Pill text={t("dash.reviewed")} tone="ok" />}
        {review === "pending" && !other && <Pill text={t("dash.toReview")} />}
        {c.review_priority === 1 && <Pill tone="flag" text={t("history.critical")} />}
        {c.flag_count > 0 ? (
          <Pill tone="flag" text={c.flag_count === 1 ? t("history.oneFlag") : t("history.flags", { n: c.flag_count })} />
        ) : c.review_priority === 3 ? (
          <Pill tone="flag" text={t("history.c3Count")} />
        ) : (
          <Pill text={t("history.noFlags")} />
        )}
      </Row>
    </Pressable>
  );
}

export function CaseList({ items }: { items: CaseSummary[] }) {
  return (
    <View style={{ gap: space.sm }}>
      {items.map((c) => (
        <CaseRow key={c.id} c={c} />
      ))}
    </View>
  );
}
