// The parts of Case review, as on the web: the flag banner, the image result (first), the image itself,
// and the report with its evidence and the fields the report reader extracted.
import type { ReactNode } from "react";
import { View } from "react-native";
import type { Case, CaseField, CaseFlag, CaseImage, LesionCount, LesionMentioned } from "../lib/api";
import { hasKey, useI18n } from "../lib/i18n";
import { fieldName, flagText, imageLabel } from "../lib/text";
import { colors, space } from "../lib/theme";
import { ReportText, type Highlight } from "./ReportText";
import { Banner, Button, Card, H2, LinkText, Muted, SkeletonBlock, Txt } from "./ui";
import { ZoomableImage, type ImageSource } from "./ZoomableImage";

/** A fact about the model or the data. Never asks the doctor to act. */
export function InfoNote({ children }: { children: string }) {
  return <Banner tone="info">{children}</Banner>;
}

/** A review flag next to the field it is about: what to check, and the pipeline's code. */
export function FlagBox({ flag, label = false }: { flag: CaseFlag; label?: boolean }) {
  const { t } = useI18n();
  return (
    <Banner tone="flag">
      <Txt size={14} color={colors.flagText}>
        {label ? <Txt weight="semibold" size={14} color={colors.flagText}>{`${t("banner.flag")} `}</Txt> : null}
        {flagText(t, flag)}
      </Txt>
      {flag.pipeline_code ? (
        <Txt size={12} color={colors.flagText}>
          {t("report.pipelineFlag", { code: "" })}
          <Txt size={12} ltr color={colors.flagText}>
            {flag.pipeline_code}
          </Txt>
        </Txt>
      ) : null}
    </Banner>
  );
}

/** The line at the top of Case review: the review flags, or that there are none. */
export function FlagBanner({ data, onReveal }: { data: Case; onReveal?: (field: CaseField) => void }) {
  const { t, lang } = useI18n();
  const { flags } = data;
  if (flags.length === 0) {
    return (
      <Banner tone="neutral">
        {`${t("banner.none")}${data.compared ? ` ${t("banner.confirmed")}` : ""}`}
      </Banner>
    );
  }
  const first = flags[0];
  // A flag about the case as a whole (or the whole report) is spelled out; field flags name the field.
  const spelled = flags.length === 1 && (first.field === "report" || first.code === "report_no_lesion_image_lesion");
  const names = [...new Set(flags.map((f) => fieldName(t, f)))].join(lang === "ar" ? "، " : ", ");
  return (
    <Banner
      tone="flag"
      action={
        first.field !== "image" && onReveal ? (
          <LinkText title={t("banner.goTo")} onPress={() => onReveal(first.field)} />
        ) : undefined
      }
    >
      <Txt size={14} color={colors.flagText}>
        <Txt weight="bold" size={14} color={colors.flagText}>
          {spelled ? t("banner.flag") : flags.length === 1 ? t("banner.one") : t("banner.count", { n: flags.length })}
        </Txt>{" "}
        {spelled ? flagText(t, first) : names}
      </Txt>
    </Banner>
  );
}

/** What the server removed from the report automatically, so the doctor knows why "[NAME]" appears. */
export function DeidentifiedNote({ data }: { data: Case }) {
  const { t } = useI18n();
  if (!data.deidentification) return null;
  const removed = Object.entries(data.deidentification.removed ?? {}).filter(([, n]) => n > 0);
  const parts = removed.map(([kind, n]) => t("deid.item", { n, kind: hasKey(`deid.${kind}`) ? t(`deid.${kind}`) : kind }));
  const first = removed.length > 0 ? `${t("deid.removed", { items: parts.join(t("deid.sep")) })} ` : "";
  return <InfoNote>{first + t("deid.burnedIn")}</InfoNote>;
}

/** The image result comes first, then the image itself (zoomable), then the model details. */
export function ImageCard({
  image,
  source,
  onAnotherImage,
}: {
  image: CaseImage;
  source: ImageSource | null;
  onAnotherImage?: () => void;
}) {
  const { t } = useI18n();
  const ok = image.status === "ok";
  return (
    <Card>
      <H2>{t("image.title")}</H2>
      <Muted weight="medium">{t("image.resultLabel")}</Muted>
      <Txt weight="semibold" size={17} testID="image-result">
        {ok ? t("image.classified", { label: imageLabel(t, image.label) }) : t("image.rejected")}
      </Txt>
      {ok && <InfoNote>{t("image.assumes")}</InfoNote>}
      {!ok && onAnotherImage && <Button title={t("image.another")} onPress={onAnotherImage} icon="image" />}
      {source ? <ZoomableImage source={source} alt={t("image.alt")} /> : <SkeletonBlock height={220} />}
      <Muted>
        {ok ? t("image.bmode") : t("image.plain")} · {image.input_name ?? ""}
      </Muted>
      {ok && (
        <Muted>
          {t("image.model", { details: "" })}
          {image.model_details}
        </Muted>
      )}
    </Card>
  );
}

function Quote({ text, highlighted }: { text: string; highlighted: boolean }) {
  const { t } = useI18n();
  return (
    <View style={{ borderStartWidth: 3, borderStartColor: colors.evidence, paddingStart: space.sm }}>
      <Muted>
        {t("report.fromReport")}
        {highlighted ? ` · ${t("report.highlighted")}` : ""}
      </Muted>
      <Txt size={14} ltr>{`“${text}”`}</Txt>
    </View>
  );
}

function Field({ name, children }: { name: string; children: ReactNode }) {
  return (
    <View style={{ gap: 6, paddingVertical: space.sm, borderTopWidth: 1, borderTopColor: colors.border }}>
      <Muted weight="medium">{name}</Muted>
      {children}
    </View>
  );
}

function MentionValue({ mention, flags, note }: { mention: LesionMentioned; flags: CaseFlag[]; note?: string }) {
  const { t } = useI18n();
  const value =
    mention.state === "inferred"
      ? mention.value === "Yes"
        ? t("mention.yes")
        : t("mention.no")
      : t(`mention.${mention.state}`);
  const detail =
    mention.state === "inferred"
      ? t("mention.inferred")
      : mention.state === "unclear"
        ? t("mention.unclear.detail")
        : mention.state === "not_mentioned"
          ? t("mention.not_mentioned.detail")
          : null;
  return (
    <>
      <Txt weight="semibold" testID="lesion-mentioned">
        {value}
      </Txt>
      {detail ? <Muted>{detail}</Muted> : null}
      {mention.quote?.text ? <Quote text={mention.quote.text} highlighted={mention.quote.start !== null} /> : null}
      {note ? <Muted>{t("note.lesion_mentioned")}</Muted> : null}
      {flags.map((f) => (
        <FlagBox key={f.code} flag={f} />
      ))}
    </>
  );
}

function CountValue({ count, flags }: { count: LesionCount; flags: CaseFlag[] }) {
  const { t } = useI18n();
  const value =
    count.state === "not_stated" ? t("count.not_stated") : count.state === "not_shown" ? t("count.not_shown") : count.label;
  return (
    <>
      <Txt weight="semibold" testID="lesion-count">
        {value}
      </Txt>
      {count.state === "estimated" ? <Muted>{t("count.estimated.detail")}</Muted> : null}
      {count.quote?.text ? <Quote text={count.quote.text} highlighted={count.quote.start !== null} /> : null}
      {flags.map((f) => (
        <FlagBox key={f.code} flag={f} />
      ))}
    </>
  );
}

export function ReportCard({ data, onAddReport }: { data: Case; onAddReport?: () => void }) {
  const { t } = useI18n();
  const report = data.report;
  const flagsFor = (field: string) => data.flags.filter((f) => f.field === field);

  let body: ReactNode;
  if (report === null) {
    body = (
      <>
        <Txt>{t("report.none")}</Txt>
        {onAddReport && <Button title={t("report.add")} onPress={onAddReport} icon="file-text" />}
      </>
    );
  } else if (report.status === "unavailable") {
    body = (
      <>
        <Muted weight="medium">{t("report.original")}</Muted>
        <ReportText text={report.text} highlights={[]} />
        <InfoNote>{t("report.unavailable")}</InfoNote>
      </>
    );
  } else {
    const highlights: Highlight[] = [];
    for (const quote of [report.lesion_mentioned?.quote, report.lesion_count?.quote]) {
      if (quote && quote.start !== null && quote.end !== null) highlights.push({ start: quote.start, end: quote.end });
    }
    const mention = report.lesion_mentioned;
    const count = report.lesion_count;
    body = (
      <>
        <Muted weight="medium">{t("report.fields")}</Muted>
        {flagsFor("report").map((f) => (
          <FlagBox key={f.code} flag={f} label />
        ))}
        {report.fields_shown && mention ? (
          <Field name={t("field.lesion_mentioned")}>
            <MentionValue mention={mention} flags={flagsFor("lesion_mentioned")} note={data.notes.lesion_mentioned} />
          </Field>
        ) : null}
        {report.fields_shown && count ? (
          <Field name={t("field.lesion_count")}>
            <CountValue count={count} flags={flagsFor("lesion_count")} />
          </Field>
        ) : null}
        <Muted weight="medium">{t("report.original")}</Muted>
        <ReportText text={report.text} highlights={highlights} />
      </>
    );
  }
  return (
    <Card>
      <H2>{t("report.title")}</H2>
      {body}
    </Card>
  );
}
