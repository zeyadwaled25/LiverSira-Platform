import { router, useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { View } from "react-native";
import { DeidentifiedNote, FlagBanner, ImageCard, InfoNote, ReportCard } from "../../components/CaseParts";
import { OfflineNote } from "../../components/OfflineNote";
import { ReviewPanel } from "../../components/ReviewPanel";
import { Banner, Button, Disclaimer, Loading, Muted, Row, Screen, Segmented, SkeletonCard } from "../../components/ui";
import type { ImageSource } from "../../components/ZoomableImage";
import { api, ApiError, caseImageFile, caseImageSource, type Case } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useCaseDraft } from "../../lib/caseDraft";
import { confirm } from "../../lib/confirm";
import { useI18n } from "../../lib/i18n";
import { loadOrSaved } from "../../lib/offline";
import { space } from "../../lib/theme";

type Tab = "image" | "report";

export default function CaseReview() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const caseId = Number(id);
  const { t, dateTime } = useI18n();
  const { user } = useAuth();
  const { clear, setImage, setReport, setSameExam } = useCaseDraft();
  // Kept with the case id they belong to, so opening another case never shows this one.
  const [loaded, setLoaded] = useState<{ id: number; data: Case; savedAt: string | null } | null>(null);
  const [image, setImageSource] = useState<{ id: number; source: ImageSource } | null>(null);
  const [failed, setFailed] = useState<{ id: number; error: string } | null>(null);
  const data = loaded?.id === caseId ? loaded.data : null;
  const savedAt = loaded?.id === caseId ? loaded.savedAt : null;
  const source = image?.id === caseId ? image.source : null;
  const error = failed?.id === caseId ? failed.error : null;
  const [tab, setTab] = useState<Tab>("image");

  useEffect(() => {
    let live = true;
    loadOrSaved(`case:${caseId}`, () => api.getCase(caseId))
      .then((c) => live && setLoaded({ id: caseId, ...c }))
      .catch(
        (e) => live && setFailed({ id: caseId, error: e instanceof ApiError ? e.message : t("case.loadError") }),
      );
    caseImageSource(caseId)
      .then((s) => live && setImageSource({ id: caseId, source: s }))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [caseId, t]);

  // Back to New case with this case's inputs, minus the part the user wants to replace.
  async function reopen(keepImage: boolean) {
    if (!data) return;
    clear();
    if (keepImage) {
      const image = await caseImageFile(data.id, data.image.input_name ?? "image.jpg").catch(() => null);
      if (image) setImage(image);
    }
    setReport(data.report?.text ?? "");
    setSameExam(data.same_exam);
    router.navigate("/doctor/new");
  }

  async function remove() {
    if (!data) return;
    const yes = await confirm(t("m.confirmTitle"), t("case.deleteConfirm"), t("case.deleteYes"), t("case.keep"));
    if (!yes) return;
    try {
      await api.removeCase(data.id);
      router.back();
    } catch (e) {
      setFailed({ id: data.id, error: e instanceof ApiError ? e.message : t("common.error") });
    }
  }

  if (error && !data) {
    return (
      <Screen>
        <Banner tone="flag">{error}</Banner>
        <Button title={t("case.backToHistory")} onPress={() => router.navigate("/doctor/history")} />
      </Screen>
    );
  }
  if (!data) {
    return (
      <Screen>
        <Loading label={t("case.loading")} />
        <SkeletonCard lines={3} />
        <SkeletonCard lines={6} />
      </Screen>
    );
  }

  // A linked patient's case another doctor filed: read only (the server refuses any change anyway).
  const mine = data.doctor_user_id === undefined || data.doctor_user_id === user?.id;
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <OfflineNote savedAt={savedAt} />
        <Muted>{t("case.saved", { date: dateTime(data.created_at) })}</Muted>
        {!mine && <InfoNote>{t("case.filedBy", { name: data.doctor_name ?? "" })}</InfoNote>}
        <FlagBanner data={data} onReveal={(field) => setTab(field === "image" ? "image" : "report")} />
        {data.report !== null && !data.same_exam && (
          <Banner tone="info">{`${t("banner.separateStrong")} ${t("banner.separate")}`}</Banner>
        )}

        <Segmented
          label={t("case.parts")}
          value={tab}
          onChange={setTab}
          options={[
            { value: "image", label: t("case.tabImage"), icon: "image" },
            { value: "report", label: t("case.tabReport"), icon: "file-text" },
          ]}
        />
        {tab === "image" ? (
          <ImageCard image={data.image} source={source} onAnotherImage={mine ? () => reopen(false) : undefined} />
        ) : (
          <ReportCard data={data} onAddReport={mine ? () => reopen(true) : undefined} />
        )}

        <InfoNote>{t("case.resultNote")}</InfoNote>
        {data.same_exam && data.same_exam_basis ? <InfoNote>{t("case.sameExamBasis")}</InfoNote> : null}
        <DeidentifiedNote data={data} />

        <ReviewPanel data={data} readOnly={!mine} />

        {error ? <Banner tone="flag">{error}</Banner> : null}
        {mine && (
          <View style={{ gap: space.sm }}>
            <Row>
              <Button style={{ flex: 1 }} variant="danger" icon="trash-2" title={t("case.delete")} onPress={remove} />
              <Button
                style={{ flex: 1 }}
                title={t("case.close")}
                onPress={() => {
                  clear();
                  router.navigate("/doctor/new");
                }}
              />
            </Row>
            <Muted>{t("case.footNote")}</Muted>
          </View>
        )}
      </Screen>
      <Disclaimer />
    </View>
  );
}
