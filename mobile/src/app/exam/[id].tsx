import { useLocalSearchParams } from "expo-router";
import { Banner, Card, Muted, Screen, SkeletonCard, Txt } from "../../components/ui";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";
import { writtenLtr } from "../../lib/text";
import { useLoad } from "../../lib/useLoad";
import { OfflineNote } from "../../components/OfflineNote";

/** One published report, as the doctor wrote it for the patient. */
export default function ExamReport() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, dateTime } = useI18n();
  const { data: exam, savedAt, error, refreshing, refresh } = useLoad(
    () => api.myExamination(Number(id)),
    [id],
    `exam:${id}`,
  );
  return (
    <Screen refreshing={refreshing} onRefresh={refresh}>
      {error ? <Banner tone="flag">{error}</Banner> : null}
      <OfflineNote savedAt={savedAt} />
      {!exam && !error && <SkeletonCard lines={6} />}
      {exam && (
        <Card>
          <Txt weight="semibold">{exam.doctor_name}</Txt>
          <Muted>{t("m.examined", { date: dateTime(exam.examined_at) })}</Muted>
          {exam.report ? (
            <>
              <Muted>
                {t("m.published", { date: dateTime(exam.report.published_at) })}
                {exam.report.corrected ? ` · ${t("care.corrected")}` : ""}
              </Muted>
              <Txt selectable ltr={writtenLtr(exam.report.body)}>
                {exam.report.body}
              </Txt>
            </>
          ) : (
            <Muted>{t("care.inProgress")}</Muted>
          )}
        </Card>
      )}
    </Screen>
  );
}
