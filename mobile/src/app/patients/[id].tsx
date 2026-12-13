import { router, useLocalSearchParams } from "expo-router";
import { Stack } from "expo-router/js-stack";
import { CaseList } from "../../components/CaseRow";
import { Banner, Button, Card, H1, H2, KeyValue, Muted, Pill, Screen, Segmented, SkeletonCard } from "../../components/ui";
import { api, ApiError } from "../../lib/api";
import { useCaseDraft } from "../../lib/caseDraft";
import { useI18n } from "../../lib/i18n";
import { label } from "../../lib/text";
import { useLoad } from "../../lib/useLoad";
import { useState } from "react";
import { HistoryView, ImagingCompareView, LabsView, PatientSummaryCard } from "../../components/RecordParts";

const TABS = ["summary", "exams", "compare", "history", "labs"] as const;
type Tab = (typeof TABS)[number];

/** One linked patient's whole record: the status summary, examinations, two examinations side by side,
 * the medical history and lab results (the same sections as the web app's patient page). */
export default function PatientRecord() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const patientId = Number(id);
  const { t, dateTime } = useI18n();
  const { setPatientId } = useCaseDraft();
  const [tab, setTab] = useState<Tab>("summary");
  const [version, setVersion] = useState(0);
  const record = useLoad(() => api.patientRecord(patientId), [patientId, version]);
  const changed = () => setVersion((v) => v + 1);
  const { data, error, refreshing, refresh } = useLoad(
    () =>
      Promise.all([api.patient(patientId), api.cases({ patient_id: patientId, limit: 50 })]).catch((e) => {
        throw e instanceof ApiError && e.status === 404 ? new ApiError(404, t("patient.noAccess")) : e;
      }),
    [patientId],
  );

  if (error) {
    return (
      <Screen>
        <Banner tone="flag">{error}</Banner>
        <Button title={t("patient.back")} onPress={() => router.back()} />
      </Screen>
    );
  }
  if (!data) {
    return (
      <Screen>
        <SkeletonCard />
        <SkeletonCard />
      </Screen>
    );
  }
  const [patient, cases] = data;
  return (
    <Screen refreshing={refreshing} onRefresh={() => (refresh(), changed())}>
      <Stack.Screen options={{ title: patient.display_name }} />
      <Muted ltr>{patient.public_ref}</Muted>
      <H1>{patient.display_name}</H1>
      <Button
        variant="primary"
        icon="upload"
        title={t("patient.newCase")}
        onPress={() => {
          setPatientId(patient.id);
          router.navigate("/doctor/new");
        }}
      />
      <Segmented
        scroll
        label={t("rec.tabs")}
        value={tab}
        onChange={setTab}
        options={TABS.map((k) => ({ value: k, label: t(`rec.tab.${k}`) }))}
      />
      {tab === "summary" && (
        <>
          <Card>
            <H2>{t("rec.summaryTitle")}</H2>
            <Muted>{t("rec.summaryLead")}</Muted>
            <PatientSummaryCard key={version} patientId={patient.id} />
          </Card>
          <Card>
            <H2>{t("patient.details")}</H2>
            <KeyValue name={t("patients.ref")} value={patient.public_ref} ltr />
            <KeyValue name={t("patients.birthYear")} value={patient.birth_year ?? "—"} />
            <KeyValue name={t("patients.sex")} value={patient.sex ? label(t, "patients", patient.sex) : "—"} />
            <KeyValue name={t("patients.link")} value={<Pill text={t("care.ACTIVE")} tone="ok" />} />
            <KeyValue
              name={t("patient.since")}
              value={patient.link.accepted_at ? dateTime(patient.link.accepted_at) : "—"}
            />
            <KeyValue name={t("patients.consent")} value={patient.consent ? t(`consent.${patient.consent}`) : "—"} />
          </Card>
        </>
      )}
      {tab === "exams" && (
        <>
          <H2>{t("patient.examinations")}</H2>
          {cases.items.length === 0 ? <Muted>{t("patient.noCases")}</Muted> : <CaseList items={cases.items} />}
        </>
      )}
      {tab === "compare" && (
        <Card>
          <H2>{t("rec.compareTitle")}</H2>
          <ImagingCompareView patientId={patient.id} />
        </Card>
      )}
      {tab === "history" &&
        (record.data ? <HistoryView patientId={patient.id} record={record.data} onChange={changed} /> : <SkeletonCard />)}
      {tab === "labs" &&
        (record.data ? <LabsView patientId={patient.id} labs={record.data.labs} onChange={changed} /> : <SkeletonCard />)}
    </Screen>
  );
}
