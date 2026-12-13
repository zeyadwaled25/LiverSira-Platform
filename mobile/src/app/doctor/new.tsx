import { router, useFocusEffect, useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Image, KeyboardAvoidingView, Platform, View } from "react-native";
import { ImageChecks, type ChecksState } from "../../components/ImageChecks";
import { PatientSummaryCard } from "../../components/RecordParts";
import { Banner, Button, Card, H1, H2, Icon, Input, LinkText, Loading, Muted, Row, Screen, Segmented, SkeletonCard, Txt } from "../../components/ui";
import { api, ApiError, type Patient, type PickedImage } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useCaseDraft } from "../../lib/caseDraft";
import { useI18n } from "../../lib/i18n";
import { MAX_MB, pickImage } from "../../lib/pickImage";
import { colors, radius, space } from "../../lib/theme";

const MAX_REPORT = 20000;

type Phase = { kind: "edit" } | { kind: "loading" } | { kind: "error"; message: string };

/** New case: one B-mode image (camera or photos), the image checks, an optional report, then Analyse. */
export default function NewCase() {
  const { t } = useI18n();
  const { draft, setImage, setReport, setSameExam, setPatientId, clear } = useCaseDraft();
  const [phase, setPhase] = useState<Phase>({ kind: "edit" });
  const [fileError, setFileError] = useState<string | null>(null);
  // The checks are kept with the image they belong to, so a new image never shows the last one's result.
  const [checked, setChecked] = useState<{ image: PickedImage; state: ChecksState } | null>(null);
  const checks: ChecksState | null = !draft.image
    ? null
    : checked?.image === draft.image
      ? checked.state
      : { kind: "running" };
  // Phase 2: a verified doctor may file the examination under a linked (synthetic) patient.
  const { can } = useAuth();
  const canUsePatients = can("patients:invite");
  const [patients, setPatients] = useState<Patient[]>([]);
  const params = useLocalSearchParams<{ patient?: string }>();

  useEffect(() => {
    const asked = Number(params.patient);
    if (Number.isInteger(asked) && asked > 0) setPatientId(asked);
  }, [params.patient, setPatientId]);

  useFocusEffect(
    useCallback(() => {
      if (!canUsePatients) return;
      api
        .patients()
        .then((list) => setPatients(list.filter((p) => p.access)))
        .catch(() => setPatients([]));
    }, [canUsePatients]),
  );

  // Run the image checks whenever the image changes. Analysis waits for them.
  const runChecks = useCallback((image: PickedImage) => {
    let live = true;
    api
      .validateImage(image)
      .then((result) => live && setChecked({ image, state: { kind: "done", result } }))
      .catch(
        (e) =>
          live &&
          setChecked({ image, state: { kind: "error", message: e instanceof ApiError ? e.message : String(e) } }),
      );
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    if (draft.image) return runChecks(draft.image);
  }, [draft.image, runChecks]);

  function retryChecks() {
    if (!draft.image) return;
    setChecked(null);
    runChecks(draft.image);
  }

  async function choose(source: "camera" | "library") {
    const result = await pickImage(source);
    if (result.kind === "cancelled") return;
    if (result.kind === "picked") {
      setFileError(null);
      setImage(result.image);
    } else if (result.kind === "denied") setFileError(source === "camera" ? t("m.cameraDenied") : t("m.libraryDenied"));
    else if (result.kind === "tooLarge") setFileError(t("new.tooLarge", { max: MAX_MB }));
    else setFileError(t("new.wrongFile"));
  }

  const checksDone = checks?.kind === "done";
  const checksOk = checks?.kind === "done" && checks.result.ok;
  const canAnalyse = !!draft.image && checksOk;
  const blocker = !draft.image ? t("new.needImage") : !checksDone ? t("new.needChecks") : !checksOk ? t("new.needFix") : null;

  async function analyse() {
    if (!draft.image || !canAnalyse) return;
    setPhase({ kind: "loading" });
    try {
      const created = await api.createCase(draft.image, draft.report, draft.sameExam, draft.patientId);
      // The case is saved: the next New case starts empty.
      clear();
      setChecked(null);
      setPhase({ kind: "edit" });
      router.push(`/case/${created.id}`);
    } catch (err) {
      if (err instanceof ApiError && (err.status === 415 || err.status === 422)) {
        setFileError(err.status === 415 ? t("new.wrongFile") : err.message);
        setPhase({ kind: "edit" });
      } else {
        setPhase({ kind: "error", message: err instanceof ApiError ? err.message : t("common.error") });
      }
    }
  }

  const hasReport = draft.report.trim().length > 0;

  if (phase.kind !== "edit") {
    return (
      <Screen>
        <H1>{t("case.title")}</H1>
        {phase.kind === "loading" ? (
          <>
            <Card>
              <Loading label={hasReport ? t("new.analysingBoth") : t("new.analysing")} />
              <Muted center>{t("new.noResultYet")}</Muted>
            </Card>
            <SkeletonCard lines={3} />
            <SkeletonCard lines={5} />
          </>
        ) : (
          <Card>
            <Txt weight="semibold">{t("new.failed")}</Txt>
            <Muted>{t("new.stillHere")}</Muted>
            <Muted>{phase.message}</Muted>
            <Button variant="primary" title={t("new.tryAgain")} onPress={analyse} />
            <Button title={t("new.back")} onPress={() => setPhase({ kind: "edit" })} />
          </Card>
        )}
      </Screen>
    );
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined} keyboardVerticalOffset={90}>
      <Screen>
        <Muted>{t("new.lead")}</Muted>

        <Card>
          <Step n={1} title={t("new.step1")} />
          {draft.image ? (
            <View style={{ gap: space.xs }}>
              <View style={{ backgroundColor: "#000", borderRadius: radius, overflow: "hidden", aspectRatio: 4 / 3 }}>
                <Image source={{ uri: draft.image.uri }} style={{ width: "100%", height: "100%" }} resizeMode="contain" accessibilityLabel={t("new.selected")} />
              </View>
              <Muted numberOfLines={1}>{draft.image.name}</Muted>
            </View>
          ) : (
            <View
              style={{
                borderWidth: 2,
                borderStyle: "dashed",
                borderColor: "#cbd5e1",
                borderRadius: radius,
                padding: space.xl,
                alignItems: "center",
                gap: space.sm,
                backgroundColor: colors.bg,
              }}
            >
              <Icon name="image" size={28} color={colors.text2} />
              <Txt weight="semibold" center>
                {t("m.noImage")}
              </Txt>
              <Muted center>{t("m.imageHint")}</Muted>
            </View>
          )}
          <Row>
            <Button style={{ flex: 1 }} icon="camera" title={t("new.camera")} onPress={() => choose("camera")} testID="camera" />
            <Button style={{ flex: 1 }} icon="image" title={t("m.gallery")} onPress={() => choose("library")} testID="gallery" />
          </Row>
          {draft.image && <Button variant="ghost" small title={t("new.remove")} onPress={() => setImage(null)} />}
          {draft.image?.name.startsWith("camera-") && <Muted>{t("new.cameraNote")}</Muted>}
          {fileError ? (
            <Banner tone="flag" icon="slash">
              <Txt weight="semibold" size={14} color={colors.flagText}>
                {fileError}
              </Txt>
              <Muted>{t("new.nothingAnalysed")}</Muted>
            </Banner>
          ) : null}
          {draft.image && checks ? <ImageChecks state={checks} onRetry={retryChecks} /> : null}
        </Card>

        <Card>
          <Step n={2} title={t("new.step2")} optional={t("new.optional")} />
          <Input
            ltr
            multiline
            value={draft.report}
            onChangeText={setReport}
            maxLength={MAX_REPORT}
            placeholder={t("m.reportPlaceholder")}
            accessibilityLabel={t("new.step2")}
            testID="report"
          />
          {hasReport && <Button variant="ghost" small title={t("new.clear")} onPress={() => setReport("")} />}
        </Card>

        {draft.patientId !== null && patients.some((p) => p.id === draft.patientId) && (
          // The patient's whole status right under the report, read before the new examination is added.
          <Card>
            <H2>{t("rec.forNewCase")}</H2>
            <PatientSummaryCard patientId={draft.patientId} compact />
            <LinkText title={t("rec.openRecord")} onPress={() => router.push(`/patients/${draft.patientId}`)} />
          </Card>
        )}

        <Card>
          <H2>{t("auto.title")}</H2>
          <Auto icon="check">{t("auto.organ")}</Auto>
          <Auto icon="check">{t("auto.deid")}</Auto>
          <Auto icon="alert-triangle" warn>
            {t("auto.burnedIn")}
          </Auto>
          <Auto icon="info">{hasReport ? (draft.sameExam ? t("auto.sameExam") : t("auto.separate")) : t("auto.noReport")}</Auto>
          {hasReport && (
            <LinkText title={draft.sameExam ? t("auto.notSame") : t("auto.isSame")} onPress={() => setSameExam(!draft.sameExam)} />
          )}
          {patients.length > 0 && (
            <View style={{ gap: space.xs }}>
              <Muted weight="medium">{t("new.patient")}</Muted>
              <Segmented
                scroll
                label={t("new.patient")}
                value={draft.patientId === null ? "" : String(draft.patientId)}
                onChange={(v) => setPatientId(v ? Number(v) : null)}
                options={[
                  { value: "", label: t("m.patientNone") },
                  ...patients.map((p) => ({ value: String(p.id), label: `${p.public_ref} · ${p.display_name}` })),
                ]}
              />
            </View>
          )}
          <Button variant="primary" title={t("new.analyse")} disabled={!canAnalyse} onPress={analyse} testID="analyse" />
          {blocker ? <Muted center>{blocker}</Muted> : null}
          <Muted center>{t("new.saved")}</Muted>
        </Card>
      </Screen>
    </KeyboardAvoidingView>
  );
}

function Step({ n, title, optional }: { n: number; title: string; optional?: string }) {
  return (
    <Row>
      <View
        style={{
          width: 26,
          height: 26,
          borderRadius: 13,
          backgroundColor: colors.action,
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <Txt weight="bold" size={13} color={colors.white} center>
          {String(n)}
        </Txt>
      </View>
      <H2 style={{ flexShrink: 1 }}>{title}</H2>
      {optional ? <Muted>{optional}</Muted> : null}
    </Row>
  );
}

function Auto({ icon, children, warn }: { icon: "check" | "alert-triangle" | "info"; children: string; warn?: boolean }) {
  return (
    <Row style={{ alignItems: "flex-start" }}>
      <View style={{ paddingTop: 3 }}>
        <Icon name={icon} size={15} color={warn ? colors.flagText : colors.action} />
      </View>
      <Txt size={13} color={warn ? colors.flagText : colors.text2} style={{ flex: 1 }}>
        {children}
      </Txt>
    </Row>
  );
}
