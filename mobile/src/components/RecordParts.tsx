// The patient's whole record on the phone: the status summary, two examinations side by side, the
// medical history (procedures, medicines, conditions, allergies) and lab results. The same API and words
// as the web app's patient page.
import { router } from "expo-router";
import { useEffect, useState, type ReactNode } from "react";
import { Image, Pressable, StyleSheet, View } from "react-native";
import {
  api,
  ApiError,
  caseImageSource,
  type CaseBrief,
  type HistoryEntry,
  type HistoryKind,
  type ImagingComparison,
  type LabComparison,
  type LabResultSet,
  type LabTest,
  type PatientRecord,
  type PatientSummary,
} from "../lib/api";
import { hasKey, useI18n } from "../lib/i18n";
import {
  attentionText,
  attentionTone,
  deltaText,
  formatDay,
  imagingValue,
  mentionText,
  num,
  rangeText,
  toDay,
  toNumber,
  today,
} from "../lib/recordText";
import { imageLabel } from "../lib/text";
import { colors, radius, space } from "../lib/theme";
import { Banner, Button, Card, H2, Input, LinkText, Muted, Pill, Row, Segmented, SkeletonBlock, SkeletonCard, Txt } from "./ui";
import type { ImageSource } from "./ZoomableImage";

// ---- summary ----------------------------------------------------------------------------------------

/** Loads and shows the patient's whole status. ``compact``: the short version on New case. */
export function PatientSummaryCard({ patientId, compact = false }: { patientId: number; compact?: boolean }) {
  const { t } = useI18n();
  // Kept with the patient it belongs to, so another patient never shows the last one's summary.
  const [loaded, setLoaded] = useState<{ id: number; summary: PatientSummary | null } | null>(null);
  useEffect(() => {
    let live = true;
    api
      .patientSummary(patientId)
      .then((s) => live && setLoaded({ id: patientId, summary: s }))
      .catch(() => live && setLoaded({ id: patientId, summary: null }));
    return () => {
      live = false;
    };
  }, [patientId]);
  if (loaded?.id !== patientId) return <SkeletonCard />;
  const summary = loaded.summary;
  if (!summary) return <Muted>{t("common.error")}</Muted>;
  return <SummaryView summary={summary} compact={compact} />;
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={{ gap: space.xs }}>
      <Txt weight="semibold" size={15} accessibilityRole="header">
        {title}
      </Txt>
      {children}
    </View>
  );
}

export function SummaryView({ summary: s, compact = false }: { summary: PatientSummary; compact?: boolean }) {
  const { t, lang } = useI18n();
  const sex = s.sex && hasKey(`patients.${s.sex}`) ? t(`patients.${s.sex}`) : null;
  const who =
    s.age !== null && sex ? t("rec.ageSex", { age: s.age, sex }) : s.age !== null ? t("rec.age", { age: s.age }) : sex;
  const changes = s.imaging_changes.filter((r) => r.changed);
  const labChanges = s.lab_changes.filter((r) => r.trend && r.trend !== "stable");
  const latest = s.latest_examination;
  return (
    <View style={{ gap: space.md }}>
      {who ? <Muted>{who}</Muted> : null}
      {!s.shared_history && <Banner>{t("rec.notShared")}</Banner>}
      <Section title={t("rec.attention")}>
        {s.attention.length === 0 ? (
          <Muted>{t("rec.nothingToCheck")}</Muted>
        ) : (
          s.attention.map((p, i) => (
            <Banner key={i} tone={attentionTone(p) === "flag" ? "flag" : "info"}>
              {attentionText(t, p)}
            </Banner>
          ))
        )}
      </Section>
      <Section title={`${t("rec.imaging")} · ${t("rec.examCount", { n: s.examinations })}`}>
        {latest ? (
          <>
            <ExamLine brief={latest} />
            {s.previous_examination && (
              <View style={{ gap: 2 }}>
                <Txt weight="semibold" size={13}>
                  {t("rec.sinceLast")}
                </Txt>
                {changes.length === 0 ? (
                  <Muted>{t("rec.noChange")}</Muted>
                ) : (
                  changes.map((r) => (
                    <Txt key={r.field} size={13}>
                      {t(`rec.field.${r.field}`)}:{" "}
                      {t("rec.fromTo", {
                        from: imagingValue(t, r.field, r.previous),
                        to: imagingValue(t, r.field, r.current),
                      })}
                    </Txt>
                  ))
                )}
              </View>
            )}
          </>
        ) : (
          <Muted>{t("rec.noExams")}</Muted>
        )}
      </Section>
      <Section title={t("rec.labs")}>
        {s.latest_labs ? (
          <>
            <Txt size={13} weight="medium">
              {t("rec.latestLabs", { date: formatDay(lang, s.latest_labs.taken_on) })}
            </Txt>
            {s.abnormal.length === 0 ? (
              <Muted>{t("rec.allInRange")}</Muted>
            ) : (
              <Row wrap gap={space.xs}>
                {s.abnormal.map((a) => (
                  <Pill
                    key={a.code}
                    tone={a.status === "high" ? "flag" : "neutral"}
                    text={`${a.name} ${num(a.value)} ${a.unit} · ${t(`rec.status.${a.status}`)}`}
                  />
                ))}
              </Row>
            )}
            {!compact &&
              labChanges.map((r) => (
                <Row key={r.code} wrap gap={space.xs}>
                  <Txt size={13} ltr>
                    {r.name}: {num(r.previous)} → {num(r.current)} ({deltaText(r)})
                  </Txt>
                  <TrendPill trend={r.trend} />
                </Row>
              ))}
          </>
        ) : (
          <Muted>{t("rec.noLabs")}</Muted>
        )}
      </Section>
      <Section title={t("rec.medications")}>
        <EntryLines items={s.medications} empty={t("rec.noMedications")} />
      </Section>
      <Section title={t("rec.procedures")}>
        <EntryLines items={s.procedures} empty={t("rec.noProcedures")} />
      </Section>
      {(!compact || s.conditions.length + s.allergies.length > 0) && (
        <Section title={`${t("rec.conditions")} · ${t("rec.allergies")}`}>
          <EntryLines items={[...s.conditions, ...s.allergies]} empty={t("rec.none")} />
        </Section>
      )}
    </View>
  );
}

function TrendPill({ trend }: { trend: string | null }) {
  const { t } = useI18n();
  if (!trend) return null;
  return <Pill text={t(`rec.trend.${trend}`)} tone={trend === "worsened" ? "flag" : trend === "improved" ? "ok" : "neutral"} />;
}

function ExamLine({ brief }: { brief: CaseBrief }) {
  const { t, dateTime } = useI18n();
  return (
    <View style={{ gap: 2 }}>
      <Row wrap gap={space.xs}>
        <Txt size={13} weight="semibold">
          {t("rec.latestExam")} · {dateTime(brief.created_at)}
        </Txt>
        <LinkText title={t("rec.openCase")} onPress={() => router.push(`/case/${brief.id}`)} />
      </Row>
      <Txt size={13}>
        {t("rec.field.image_label")}:{" "}
        {brief.image_status === "ok" ? imageLabel(t, brief.image_label) : t("rec.imageStatus.rejected")}
      </Txt>
      {brief.report_status === "ok" && (
        <Txt size={13}>
          {t("rec.field.lesion_mentioned")}: {mentionText(t, brief.lesion_mentioned)}
          {brief.lesion_count !== null ? ` · ${t("rec.field.lesion_count")}: ${brief.lesion_count}` : ""}
        </Txt>
      )}
      {brief.flag_count > 0 && (
        <Txt size={13} color={colors.flagText}>
          {t("rec.field.flag_count")}: {brief.flag_count}
        </Txt>
      )}
      <Txt size={13}>
        {t("rec.doctorReading")}: {brief.interpretation ?? t("rec.notReviewed")}
      </Txt>
    </View>
  );
}

function entryDates(t: (k: string, v?: Record<string, string | number>) => string, lang: "en" | "ar", e: HistoryEntry) {
  if (e.kind === "procedure") return e.started_on ? t("rec.on", { date: formatDay(lang, e.started_on) }) : "";
  if (e.ended_on)
    return t("rec.fromTo", { from: e.started_on ? formatDay(lang, e.started_on) : "…", to: formatDay(lang, e.ended_on) });
  return e.started_on ? t("rec.since", { date: formatDay(lang, e.started_on) }) : "";
}

function EntryLines({ items, empty }: { items: HistoryEntry[]; empty: string }) {
  const { t, lang } = useI18n();
  if (items.length === 0) return <Muted>{empty}</Muted>;
  return (
    <>
      {items.map((e) => (
        <View key={e.id}>
          <Txt size={14} weight="semibold">
            {e.name}
            {e.kind === "condition" || e.kind === "allergy" ? ` · ${t(`rec.kind.${e.kind}`)}` : ""}
          </Txt>
          <Muted>{[e.detail, entryDates(t, lang, e)].filter(Boolean).join(" · ")}</Muted>
        </View>
      ))}
    </>
  );
}

// ---- compare two examinations -------------------------------------------------------------------------

export function ImagingCompareView({ patientId }: { patientId: number }) {
  const { t, dateTime } = useI18n();
  const [pick, setPick] = useState<{ previous?: number; current?: number }>({});
  const [data, setData] = useState<ImagingComparison | null>(null);
  const [failed, setFailed] = useState(false);
  const { previous, current } = pick;
  useEffect(() => {
    let live = true;
    api
      .compareImaging(patientId, previous, current)
      .then((d) => live && setData(d))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [patientId, previous, current]);
  if (failed) return <Muted>{t("common.error")}</Muted>;
  if (!data) return <SkeletonCard />;
  if (data.examinations.length < 2 || !data.previous || !data.current) return <Muted>{t("rec.compareNeedTwo")}</Muted>;
  const options = data.examinations.map((b) => ({ value: String(b.id), label: dateTime(b.created_at) }));
  return (
    <View style={{ gap: space.md }}>
      <Muted>{t("rec.compareLead")}</Muted>
      <Muted weight="medium">{t("rec.previous")}</Muted>
      <Segmented
        scroll
        label={t("rec.previous")}
        value={String(data.previous.id)}
        options={options}
        onChange={(v) => setPick({ previous: Number(v), current: data.current!.id })}
      />
      <Muted weight="medium">{t("rec.current")}</Muted>
      <Segmented
        scroll
        label={t("rec.current")}
        value={String(data.current.id)}
        options={options}
        onChange={(v) => setPick({ previous: data.previous!.id, current: Number(v) })}
      />
      <Row gap={space.sm} style={{ alignItems: "flex-start" }}>
        <ExamThumb brief={data.previous} label={t("rec.previous")} />
        <ExamThumb brief={data.current} label={t("rec.current")} />
      </Row>
      {data.rows.map((r) => (
        <View key={r.field} style={[styles.compareRow, r.changed && styles.changed]}>
          <Row style={{ justifyContent: "space-between" }}>
            <Txt size={13} weight="semibold">
              {t(`rec.field.${r.field}`)}
            </Txt>
            <Pill text={r.changed ? t("rec.changed") : t("rec.same")} tone={r.changed ? "flag" : "neutral"} />
          </Row>
          <Txt size={13}>
            {t("rec.previous")}: {imagingValue(t, r.field, r.previous)}
          </Txt>
          <Txt size={13}>
            {t("rec.current")}: {imagingValue(t, r.field, r.current)}
          </Txt>
        </View>
      ))}
      <View style={styles.compareRow}>
        <Txt size={13} weight="semibold">
          {t("rec.doctorReading")}
        </Txt>
        <Txt size={13}>
          {t("rec.previous")}: {data.previous.interpretation ?? t("rec.notReviewed")}
        </Txt>
        <Txt size={13}>
          {t("rec.current")}: {data.current.interpretation ?? t("rec.notReviewed")}
        </Txt>
      </View>
    </View>
  );
}

function ExamThumb({ brief, label }: { brief: CaseBrief; label: string }) {
  const { dateTime } = useI18n();
  const [source, setSource] = useState<ImageSource | null>(null);
  useEffect(() => {
    let live = true;
    caseImageSource(brief.id)
      .then((s) => live && setSource(s))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [brief.id]);
  return (
    <Pressable
      style={{ flex: 1, gap: space.xs }}
      accessibilityRole="button"
      accessibilityLabel={`${label}: ${brief.image_name}`}
      onPress={() => router.push(`/case/${brief.id}`)}
    >
      <Txt size={13} weight="semibold">
        {label}
      </Txt>
      <Muted>{dateTime(brief.created_at)}</Muted>
      {source ? (
        <Image source={source} style={styles.thumb} resizeMode="contain" />
      ) : (
        <SkeletonBlock height={140} />
      )}
    </Pressable>
  );
}

// ---- medical history ----------------------------------------------------------------------------------

const KINDS: HistoryKind[] = ["procedure", "medication", "condition", "allergy"];

export function HistoryView({ patientId, record, onChange }: { patientId: number; record: PatientRecord; onChange: () => void }) {
  const { t, lang } = useI18n();
  const groups: [string, HistoryEntry[], string][] = [
    [t("rec.procedures"), record.history.filter((e) => e.kind === "procedure"), t("rec.noProcedures")],
    [t("rec.medications"), record.history.filter((e) => e.kind === "medication" && e.active), t("rec.noMedications")],
    [t("rec.pastMedications"), record.history.filter((e) => e.kind === "medication" && !e.active), ""],
    [t("rec.conditions"), record.history.filter((e) => e.kind === "condition"), t("rec.none")],
    [t("rec.allergies"), record.history.filter((e) => e.kind === "allergy"), t("rec.none")],
  ];
  return (
    <View style={{ gap: space.md }}>
      {groups.map(([title, items, empty]) =>
        items.length === 0 && !empty ? null : (
          <Card key={title}>
            <H2>{title}</H2>
            {items.length === 0 ? (
              <Muted>{empty}</Muted>
            ) : (
              items.map((e) => <EntryItem key={e.id} patientId={patientId} entry={e} onChange={onChange} />)
            )}
          </Card>
        ),
      )}
      <Card>
        <H2>{t("rec.addHistory")}</H2>
        <HistoryForm patientId={patientId} onSaved={onChange} />
      </Card>
      <Card>
        <H2>{t("rec.timeline")}</H2>
        {record.timeline.length === 0 ? (
          <Muted>{t("rec.noTimeline")}</Muted>
        ) : (
          record.timeline.map((i, n) => (
            <View key={`${i.kind}-${i.ref_id}-${n}`} style={styles.timelineItem}>
              <Muted>{formatDay(lang, i.on)}</Muted>
              <Row wrap gap={space.xs}>
                <Pill text={t(`rec.tl.${i.kind}`)} />
                {i.kind === "examination" ? (
                  <LinkText title={i.title} onPress={() => router.push(`/case/${i.ref_id}`)} />
                ) : (
                  <Txt size={14} ltr>
                    {i.title}
                  </Txt>
                )}
              </Row>
            </View>
          ))
        )}
      </Card>
    </View>
  );
}

function EntryItem({ patientId, entry: e, onChange }: { patientId: number; entry: HistoryEntry; onChange: () => void }) {
  const { t, lang } = useI18n();
  const [mode, setMode] = useState<"stop" | "remove" | null>(null);
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    setError(null);
    let day: string | null = null;
    if (mode === "stop") {
      day = toDay(value || today());
      if (!day) return setError(t("m.badDate"));
    }
    setBusy(true);
    try {
      if (mode === "stop") await api.stopHistory(patientId, e.id, day!);
      else await api.removeHistory(patientId, e.id, value.trim());
      setMode(null);
      onChange();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.entry}>
      <Row wrap gap={space.xs}>
        <Txt weight="semibold" size={15}>
          {e.name}
        </Txt>
        {(e.kind === "medication" || e.kind === "condition") && (
          <Pill text={e.active ? t("rec.active") : t("rec.stopped")} tone={e.active ? "ok" : "neutral"} />
        )}
      </Row>
      {e.detail ? <Txt size={13}>{e.detail}</Txt> : null}
      <Muted>
        {[entryDates(t, lang, e), e.recorded_by_name && !e.recorded_by_me ? t("rec.recordedBy", { name: e.recorded_by_name }) : ""]
          .filter(Boolean)
          .join(" · ")}
      </Muted>
      {mode === null ? (
        <Row gap={space.lg}>
          {e.active && <LinkText title={t("rec.stop")} onPress={() => (setValue(today()), setMode("stop"))} />}
          {e.recorded_by_me && <LinkText title={t("rec.remove")} onPress={() => (setValue(""), setMode("remove"))} />}
        </Row>
      ) : (
        <View style={{ gap: space.sm }}>
          <Input
            label={mode === "stop" ? t("rec.stopOn") : t("rec.removeReason")}
            hint={mode === "stop" ? t("m.dateHint") : undefined}
            ltr={mode === "stop"}
            value={value}
            onChangeText={setValue}
            maxLength={500}
          />
          {error ? <Banner tone="flag">{error}</Banner> : null}
          <Row gap={space.sm}>
            <Button
              small
              variant={mode === "remove" ? "danger" : "primary"}
              title={mode === "stop" ? t("rec.save") : t("rec.removeConfirm")}
              busy={busy}
              disabled={mode === "remove" && value.trim().length < 3}
              onPress={submit}
            />
            <Button small variant="ghost" title={t("rec.cancel")} onPress={() => setMode(null)} />
          </Row>
        </View>
      )}
    </View>
  );
}

function HistoryForm({ patientId, onSaved }: { patientId: number; onSaved: () => void }) {
  const { t } = useI18n();
  const [kind, setKind] = useState<HistoryKind>("procedure");
  const [name, setName] = useState("");
  const [detail, setDetail] = useState("");
  const [started, setStarted] = useState("");
  const [ended, setEnded] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const hasEnd = kind === "medication" || kind === "condition";

  async function save() {
    setError(null);
    const startedOn = started.trim() ? toDay(started) : null;
    const endedOn = hasEnd && ended.trim() ? toDay(ended) : null;
    if ((started.trim() && !startedOn) || (hasEnd && ended.trim() && !endedOn)) return setError(t("m.badDate"));
    setBusy(true);
    try {
      await api.addHistory(patientId, {
        kind,
        name: name.trim(),
        detail: detail.trim() || null,
        started_on: startedOn,
        ended_on: endedOn,
      });
      setName("");
      setDetail("");
      setStarted("");
      setEnded("");
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={{ gap: space.md }}>
      <Segmented
        scroll
        label={t("rec.kind")}
        value={kind}
        onChange={(k) => (setKind(k), setSaved(false))}
        options={KINDS.map((k) => ({ value: k, label: t(`rec.kind.${k}`) }))}
      />
      <Input
        label={t("rec.name")}
        value={name}
        onChangeText={(v) => (setName(v), setSaved(false))}
        placeholder={t(`rec.namePlaceholder.${kind}`)}
        maxLength={200}
        testID="history-name"
      />
      <Input
        label={t("rec.detail")}
        value={detail}
        onChangeText={setDetail}
        placeholder={t(`rec.detailPlaceholder.${kind}`)}
        multiline
        maxLength={2000}
      />
      <Input
        label={t(`rec.startedOn.${kind}`)}
        hint={t("m.dateHint")}
        ltr
        value={started}
        onChangeText={setStarted}
        placeholder="2026-05-10"
        keyboardType="numbers-and-punctuation"
        testID="history-date"
      />
      {hasEnd && (
        <Input
          label={t("rec.endedOn")}
          ltr
          value={ended}
          onChangeText={setEnded}
          placeholder="2026-05-10"
          keyboardType="numbers-and-punctuation"
        />
      )}
      {error ? <Banner tone="flag">{error}</Banner> : null}
      {saved ? <Banner tone="action">{t("rec.saved")}</Banner> : null}
      <Button variant="primary" title={t("rec.save")} busy={busy} disabled={!name.trim()} onPress={save} testID="history-save" />
    </View>
  );
}

// ---- lab results --------------------------------------------------------------------------------------

export function LabsView({ patientId, labs, onChange }: { patientId: number; labs: LabResultSet[]; onChange: () => void }) {
  const { t, lang } = useI18n();
  const [tests, setTests] = useState<LabTest[] | null>(null);
  useEffect(() => {
    api
      .labTests()
      .then(setTests)
      .catch(() => setTests([]));
  }, []);
  const [removing, setRemoving] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  return (
    <View style={{ gap: space.md }}>
      <Card>
        <H2>{t("rec.compareLabsTitle")}</H2>
        {labs.length < 2 ? <Muted>{t("rec.compareLabsNeedTwo")}</Muted> : <LabCompareView key={labs.map((l) => l.id).join("-")} patientId={patientId} labs={labs} />}
      </Card>
      <Card>
        <H2>{t("rec.labHistory")}</H2>
        {labs.length === 0 && <Muted>{t("rec.noLabs")}</Muted>}
        {labs.map((l) => (
          <View key={l.id} style={styles.entry}>
            <Row style={{ justifyContent: "space-between" }}>
              <Txt weight="semibold">{formatDay(lang, l.taken_on)}</Txt>
              {l.recorded_by_me && removing !== l.id && (
                <LinkText title={t("rec.remove")} onPress={() => (setReason(""), setRemoving(l.id))} />
              )}
            </Row>
            <Txt size={13} ltr>
              {Object.entries(l.results)
                .map(([code, v]) => `${tests?.find((x) => x.code === code)?.name ?? code} ${num(v)}`)
                .join(" · ")}
            </Txt>
            {l.note ? <Muted>{l.note}</Muted> : null}
            {removing === l.id && (
              <View style={{ gap: space.sm }}>
                <Input label={t("rec.removeReason")} value={reason} onChangeText={setReason} maxLength={500} />
                <Row gap={space.sm}>
                  <Button
                    small
                    variant="danger"
                    title={t("rec.removeConfirm")}
                    disabled={reason.trim().length < 3}
                    onPress={async () => {
                      await api.removeLabs(patientId, l.id, reason.trim()).catch(() => {});
                      setRemoving(null);
                      onChange();
                    }}
                  />
                  <Button small variant="ghost" title={t("rec.cancel")} onPress={() => setRemoving(null)} />
                </Row>
              </View>
            )}
          </View>
        ))}
      </Card>
      <Card>
        <H2>{t("rec.addLabs")}</H2>
        {tests ? <LabForm patientId={patientId} tests={tests} onSaved={onChange} /> : <SkeletonCard />}
      </Card>
    </View>
  );
}

function LabCompareView({ patientId, labs }: { patientId: number; labs: LabResultSet[] }) {
  const { t, lang } = useI18n();
  const [pick, setPick] = useState({ previous: labs[1].id, current: labs[0].id });
  const [data, setData] = useState<LabComparison | null>(null);
  const { previous, current } = pick;
  useEffect(() => {
    let live = true;
    api
      .compareLabs(patientId, previous, current)
      .then((d) => live && setData(d))
      .catch(() => live && setData(null));
    return () => {
      live = false;
    };
  }, [patientId, previous, current]);
  const options = labs.map((l) => ({ value: String(l.id), label: formatDay(lang, l.taken_on) }));
  return (
    <View style={{ gap: space.sm }}>
      <Muted weight="medium">{t("rec.previous")}</Muted>
      <Segmented scroll label={t("rec.previous")} value={String(pick.previous)} options={options}
        onChange={(v) => setPick({ ...pick, previous: Number(v) })} />
      <Muted weight="medium">{t("rec.current")}</Muted>
      <Segmented scroll label={t("rec.current")} value={String(pick.current)} options={options}
        onChange={(v) => setPick({ ...pick, current: Number(v) })} />
      {!data ? (
        <SkeletonBlock height={120} />
      ) : (
        data.rows.map((r) => (
          <View key={r.code} style={styles.compareRow}>
            <Row style={{ justifyContent: "space-between" }}>
              <Txt size={14} weight="semibold" ltr>
                {r.name}
              </Txt>
              <TrendPill trend={r.trend} />
            </Row>
            <Txt size={14} ltr>
              {num(r.previous)} → {num(r.current)} {r.unit}
              {r.current_status && r.current_status !== "normal" ? ` (${t(`rec.status.${r.current_status}`)})` : ""}
            </Txt>
            <Muted ltr>
              {deltaText(r)} · {t("rec.range")}: {rangeText(r)}
            </Muted>
          </View>
        ))
      )}
      <Muted>{t("rec.rangeNote")}</Muted>
    </View>
  );
}

function LabForm({ patientId, tests, onSaved }: { patientId: number; tests: LabTest[]; onSaved: () => void }) {
  const { t } = useI18n();
  const [day, setDay] = useState(today());
  const [values, setValues] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);

  async function save() {
    setError(null);
    const takenOn = toDay(day);
    if (!takenOn) return setError(t("m.badDate"));
    const results: Record<string, number> = {};
    for (const [code, raw] of Object.entries(values)) {
      const v = toNumber(raw);
      if (v === null) continue;
      if (Number.isNaN(v)) return setError(t("rec.badNumber", { test: tests.find((x) => x.code === code)?.name ?? code }));
      results[code] = v;
    }
    if (Object.keys(results).length === 0) return setError(t("rec.labsNeedOne"));
    setBusy(true);
    try {
      await api.addLabs(patientId, { taken_on: takenOn, results });
      setValues({});
      setSaved(true);
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("common.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={{ gap: space.md }}>
      <Muted>{t("rec.labHint")}</Muted>
      <Input label={t("rec.labDate")} hint={t("m.dateHint")} ltr value={day} onChangeText={setDay}
        keyboardType="numbers-and-punctuation" />
      {(["liver", "blood", "kidney", "tumour"] as const).map((g) => (
        <View key={g} style={{ gap: space.sm }}>
          <Txt weight="semibold">{t(`rec.labGroup.${g}`)}</Txt>
          <View style={styles.labGrid}>
            {tests
              .filter((x) => x.group === g)
              .map((x) => (
                <View key={x.code} style={styles.labCell}>
                  <Input
                    label={`${x.name} ${x.unit}`.trim()}
                    ltr
                    value={values[x.code] ?? ""}
                    placeholder={rangeText({ ...x, unit: "" })}
                    keyboardType="decimal-pad"
                    onChangeText={(v) => (setValues({ ...values, [x.code]: v }), setSaved(false))}
                    testID={`lab-${x.code}`}
                  />
                </View>
              ))}
          </View>
        </View>
      ))}
      {error ? <Banner tone="flag">{error}</Banner> : null}
      {saved ? <Banner tone="action">{t("rec.saved")}</Banner> : null}
      <Button variant="primary" title={t("rec.saveLabs")} busy={busy} onPress={save} testID="labs-save" />
    </View>
  );
}

const styles = StyleSheet.create({
  thumb: { width: "100%", height: 140, borderRadius: radius - 4, backgroundColor: "#000" },
  compareRow: {
    gap: 2,
    padding: space.sm,
    borderRadius: radius - 4,
    borderWidth: 1,
    borderColor: colors.border,
  },
  changed: { backgroundColor: colors.disclaimerBg, borderColor: colors.flagBorder },
  entry: { gap: 2, paddingVertical: space.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  timelineItem: { gap: 2, paddingVertical: space.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  labGrid: { flexDirection: "row", flexWrap: "wrap", gap: space.sm },
  labCell: { width: "47%" },
});

