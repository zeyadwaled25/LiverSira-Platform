import { router } from "expo-router";
import { Pressable, View } from "react-native";
import { Banner, Icon, Muted, Pill, Row, Screen, SkeletonCard, Txt } from "../../components/ui";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";
import { colors, radius, space } from "../../lib/theme";
import { useLoad } from "../../lib/useLoad";
import { OfflineNote } from "../../components/OfflineNote";

/** The patient's examinations: a neutral status, and the report once their doctor publishes it. The
 * patient never sees the AI results or the review flags (the server sends an allowlist). */
export default function MyExaminations() {
  const { t, dateTime, rtl } = useI18n();
  const { data: exams, savedAt, error, refreshing, refresh } = useLoad(() => api.myExaminations(), [], "exams");
  return (
    <Screen refreshing={refreshing} onRefresh={refresh}>
      {error ? <Banner tone="flag">{error}</Banner> : null}
      <OfflineNote savedAt={savedAt} />
      {!exams && !error && <SkeletonCard />}
      {exams && exams.length === 0 && <Muted>{t("care.noExaminations")}</Muted>}
      {exams?.map((exam) => {
        const ready = exam.status === "REPORT_AVAILABLE";
        return (
          <Pressable
            key={exam.id}
            disabled={!ready}
            accessibilityRole={ready ? "link" : undefined}
            onPress={() => router.push(`/exam/${exam.id}`)}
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
              <View style={{ flex: 1, gap: 2 }}>
                <Txt weight="semibold">{dateTime(exam.examined_at)}</Txt>
                <Muted>{exam.doctor_name}</Muted>
              </View>
              {ready ? <Icon name={rtl ? "chevron-left" : "chevron-right"} color={colors.text2} /> : null}
            </Row>
            <Pill text={ready ? t("care.reportAvailable") : t("care.inProgress")} tone={ready ? "ok" : "neutral"} />
          </Pressable>
        );
      })}
    </Screen>
  );
}
