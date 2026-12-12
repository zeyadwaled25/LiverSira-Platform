import { useEffect, useState } from "react";
import { Pressable, View } from "react-native";
import { api, ApiError, type Case, type DecisionKind, type NextAction, type ReviewState } from "../lib/api";
import { useI18n } from "../lib/i18n";
import { flagText, label, writtenLtr } from "../lib/text";
import { colors, space } from "../lib/theme";
import { Banner, Button, Card, H2, Icon, Input, Muted, Pill, Row, Segmented, Txt } from "./ui";

const NEXT_ACTIONS: NextAction[] = ["none", "follow_up", "further_imaging", "refer", "discuss"];
const DECISIONS: DecisionKind[] = ["MANUAL_REVIEW", "NO_FURTHER_ACTION", "FOLLOW_UP", "REFER"];

export function Checkbox({ checked, onChange, text }: { checked: boolean; onChange: (v: boolean) => void; text: string }) {
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked }}
      onPress={() => onChange(!checked)}
      style={{ flexDirection: "row", gap: space.sm, alignItems: "flex-start", paddingVertical: 4 }}
    >
      <View
        style={{
          width: 22,
          height: 22,
          borderRadius: 6,
          borderWidth: 2,
          borderColor: checked ? colors.action : "#94a3b8",
          backgroundColor: checked ? colors.action : colors.card,
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        {checked ? <Icon name="check" size={14} color={colors.white} /> : null}
      </View>
      <Txt size={14} style={{ flex: 1 }}>
        {text}
      </Txt>
    </Pressable>
  );
}

/** The doctor's review of a case: acknowledge the flags, write an interpretation and the next action,
 * record decisions, and for a patient's case write and publish the patient report. The server enforces
 * every rule; this panel only shows what it answers. `readOnly`: another doctor's case of a linked patient. */
export function ReviewPanel({ data, readOnly = false }: { data: Case; readOnly?: boolean }) {
  const { t, dateTime } = useI18n();
  const [state, setState] = useState<ReviewState | null>(null);
  const [acknowledged, setAcknowledged] = useState<string[]>([]);
  const [interpretation, setInterpretation] = useState("");
  const [nextAction, setNextAction] = useState<NextAction>("none");
  const [decision, setDecision] = useState<DecisionKind>("FOLLOW_UP");
  const [rationale, setRationale] = useState("");
  const [body, setBody] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .review(data.id)
      .then(setState)
      .catch((e) => setError(e instanceof ApiError ? e.message : t("common.error")));
  }, [data.id, t]);

  async function run(action: () => Promise<ReviewState>, after?: () => void) {
    setError(null);
    setBusy(true);
    try {
      setState(await action());
      after?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("common.error"));
      api.review(data.id).then(setState).catch(() => {});
    } finally {
      setBusy(false);
    }
  }

  if (!state) return error ? <Banner tone="flag">{error}</Banner> : null;
  const messageOf = (code: string) => {
    const flag = data.flags.find((f) => f.code === code);
    return flag ? flagText(t, flag) : code;
  };
  const report = state.patient_report;
  const published = report?.status === "PUBLISHED";

  return (
    <Card>
      <H2>{t("review.title")}</H2>
      <Row wrap>
        <Muted>{t("review.state")}:</Muted>
        <Pill text={label(t, "review.state", state.review_state)} tone={state.review_state === "NOT_STARTED" ? "neutral" : "ok"} />
      </Row>
      {!readOnly && (
        <View style={{ gap: space.sm }}>
          {state.flag_codes.length > 0 && (
            <View>
              <Muted weight="medium">{t("review.acknowledge")}</Muted>
              {state.flag_codes.map((code) => (
                <Checkbox
                  key={code}
                  text={messageOf(code)}
                  checked={acknowledged.includes(code)}
                  onChange={(on) => setAcknowledged(on ? [...acknowledged, code] : acknowledged.filter((c) => c !== code))}
                />
              ))}
            </View>
          )}
          <Input
            label={t("review.interpretation")}
            value={interpretation}
            onChangeText={setInterpretation}
            multiline
            maxLength={5000}
            style={{ minHeight: 90 }}
          />
          <Muted weight="medium">{t("review.nextAction")}</Muted>
          <Segmented
            scroll
            label={t("review.nextAction")}
            value={nextAction}
            onChange={setNextAction}
            options={NEXT_ACTIONS.map((a) => ({ value: a, label: label(t, "review.action", a) }))}
          />
          <Button
            variant="primary"
            title={t("review.save")}
            busy={busy}
            disabled={!interpretation.trim()}
            onPress={() =>
              run(
                () => api.addReview(data.id, { acknowledged_flags: acknowledged, interpretation, next_action: nextAction }),
                () => setInterpretation(""),
              )
            }
          />
        </View>
      )}
      {state.reviews.map((r) => (
        <Muted key={r.id}>
          {`${dateTime(r.created_at)} · ${label(t, "review.action", r.next_action)} · ${r.interpretation}`}
          {state.flag_codes.every((c) => r.acknowledged_flags.includes(c)) ? "" : ` · ${t("review.flagsOpen")}`}
        </Muted>
      ))}

      <Txt weight="semibold" style={{ marginTop: space.sm }}>
        {t("review.decisions")}
      </Txt>
      {!readOnly && (
        <View style={{ gap: space.sm }}>
          <Segmented
            scroll
            label={t("review.decision")}
            value={decision}
            onChange={setDecision}
            options={DECISIONS.map((d) => ({ value: d, label: label(t, "review.decision", d) }))}
          />
          <Input placeholder={t("review.rationale")} label={t("review.rationale")} value={rationale} onChangeText={setRationale} maxLength={2000} />
          <Button
            title={t("review.record")}
            disabled={rationale.trim().length < 3 || busy}
            onPress={() => run(() => api.addDecision(data.id, decision, rationale), () => setRationale(""))}
          />
        </View>
      )}
      {state.decisions.map((d) => (
        <Muted key={d.id}>{`${dateTime(d.created_at)} · ${label(t, "review.decision", d.kind)} · ${d.rationale}`}</Muted>
      ))}

      {data.patient_id != null && (
        <View style={{ gap: space.sm, marginTop: space.sm }}>
          <Txt weight="semibold">{t("review.patientReport")}</Txt>
          <Muted>{t("review.patientReportHint")}</Muted>
          {report && (
            <Row wrap>
              <Pill text={label(t, "review.report", report.status)} tone={published ? "ok" : "warn"} />
              {report.published_at ? (
                <Muted>
                  {`${t("review.publishedRevision", { n: String(report.published_revision_no) })} · ${dateTime(report.published_at)}`}
                </Muted>
              ) : null}
            </Row>
          )}
          {report && report.revisions.length > 0 && (
            <View style={{ backgroundColor: colors.bg, padding: space.md, borderRadius: 8 }}>
              <Txt size={14} ltr={writtenLtr(report.revisions[report.revisions.length - 1].body)}>
                {report.revisions[report.revisions.length - 1].body}
              </Txt>
            </View>
          )}
          {!readOnly && (
            <>
              <Input
                label={published ? t("review.correction") : t("review.reportText")}
                value={body}
                onChangeText={setBody}
                ltr={writtenLtr(body)}
                multiline
                maxLength={10000}
                style={{ minHeight: 100 }}
              />
              {published && <Input label={t("review.reason")} value={reason} onChangeText={setReason} maxLength={500} />}
              <Button
                title={t("review.saveRevision")}
                disabled={!body.trim() || (published && !reason.trim()) || busy}
                onPress={() =>
                  run(
                    () => api.addReportRevision(data.id, body, published ? reason : null),
                    () => {
                      setBody("");
                      setReason("");
                    },
                  )
                }
              />
              {state.publish_blockers.length > 0 && (
                <View>
                  <Muted weight="medium">{t("review.blockers")}</Muted>
                  {state.publish_blockers.map((b) => (
                    <Txt key={b} size={14}>{`• ${label(t, "review.blocker", b)}`}</Txt>
                  ))}
                </View>
              )}
              <Button
                variant="primary"
                title={t("review.publish")}
                disabled={!report || state.publish_blockers.length > 0 || busy}
                onPress={() => run(() => api.publishReport(data.id))}
              />
            </>
          )}
        </View>
      )}
      {error ? <Banner tone="flag">{error}</Banner> : null}
    </Card>
  );
}
