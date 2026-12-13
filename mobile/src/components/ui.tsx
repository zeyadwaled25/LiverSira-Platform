// The app's building blocks, styled like the web app. Every text follows the language: Arabic is
// right-aligned in IBM Plex Sans Arabic, English left-aligned in Inter. `ltr` keeps report text, e-mails,
// codes and file names left-to-right in both languages.
import Feather from "@expo/vector-icons/Feather";
import { useState, type ComponentProps, type ReactNode } from "react";
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type StyleProp,
  type TextInputProps,
  type TextProps,
  type TextStyle,
  type ViewStyle,
} from "react-native";
import { useI18n } from "../lib/i18n";
import { colors, fonts, radius, space, type Weight } from "../lib/theme";
import { KeyboardScrollView } from "./KeyboardScrollView";

export type IconName = ComponentProps<typeof Feather>["name"];

export function Icon({ name, size = 18, color = colors.text }: { name: IconName; size?: number; color?: string }) {
  return <Feather name={name} size={size} color={color} />;
}

interface TxtProps extends TextProps {
  weight?: Weight;
  size?: number;
  color?: string;
  /** Left-to-right content (report text, e-mail, codes) in either language. */
  ltr?: boolean;
  center?: boolean;
  style?: StyleProp<TextStyle>;
}

export function Txt({ weight = "regular", size = 15, color = colors.text, ltr, center, style, ...rest }: TxtProps) {
  const { lang, rtl } = useI18n();
  const right = rtl && !ltr;
  const family = fonts[ltr && lang === "ar" ? "en" : lang][weight];
  return (
    <Text
      {...rest}
      style={[
        {
          fontFamily: family,
          fontSize: size,
          lineHeight: Math.round(size * (lang === "ar" ? 1.6 : 1.45)),
          color,
          textAlign: center ? "center" : right ? "right" : "left",
          writingDirection: right ? "rtl" : "ltr",
        },
        style,
      ]}
    />
  );
}

export const H1 = (p: TxtProps) => <Txt weight="bold" size={24} accessibilityRole="header" {...p} />;
export const H2 = (p: TxtProps) => <Txt weight="semibold" size={17} accessibilityRole="header" {...p} />;
export const Muted = (p: TxtProps) => <Txt color={colors.text2} size={13} {...p} />;

export function Screen({
  children,
  refreshing = false,
  onRefresh,
  scroll = true,
}: {
  children: ReactNode;
  refreshing?: boolean;
  onRefresh?: () => void;
  scroll?: boolean;
}) {
  if (!scroll) return <View style={[styles.screen, styles.screenBody]}>{children}</View>;
  return (
    <KeyboardScrollView
      style={styles.screen}
      contentContainerStyle={styles.screenBody}
      refreshControl={
        onRefresh ? (
          <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={colors.action} />
        ) : undefined
      }
    >
      {children}
    </KeyboardScrollView>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Row({
  children,
  gap = space.sm,
  wrap = false,
  style,
}: {
  children: ReactNode;
  gap?: number;
  wrap?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  return (
    <View style={[{ flexDirection: "row", alignItems: "center", gap, flexWrap: wrap ? "wrap" : "nowrap" }, style]}>
      {children}
    </View>
  );
}

type Variant = "primary" | "secondary" | "ghost" | "danger";

export function Button({
  title,
  onPress,
  variant = "secondary",
  disabled = false,
  busy = false,
  icon,
  small = false,
  testID,
  style,
}: {
  title: string;
  onPress?: () => void;
  variant?: Variant;
  disabled?: boolean;
  busy?: boolean;
  icon?: IconName;
  small?: boolean;
  testID?: string;
  style?: StyleProp<ViewStyle>;
}) {
  const off = disabled || busy;
  const palette = {
    primary: { bg: colors.action, fg: colors.white, border: colors.action },
    secondary: { bg: colors.card, fg: colors.action, border: colors.border },
    ghost: { bg: "transparent", fg: colors.text2, border: "transparent" },
    danger: { bg: colors.card, fg: colors.flagText, border: colors.flagBorder },
  }[variant];
  const fg = off ? colors.disabledText : palette.fg;
  return (
    <Pressable
      testID={testID}
      accessibilityRole="button"
      accessibilityState={{ disabled: off, busy }}
      onPress={off ? undefined : onPress}
      style={({ pressed }) => [
        styles.button,
        small && styles.buttonSmall,
        {
          backgroundColor: off && variant !== "ghost" ? colors.disabledBg : palette.bg,
          borderColor: off ? colors.disabledBg : palette.border,
          opacity: pressed ? 0.75 : 1,
        },
        style,
      ]}
    >
      {busy ? <ActivityIndicator size="small" color={fg} /> : icon ? <Icon name={icon} size={16} color={fg} /> : null}
      <Txt weight="semibold" size={small ? 13 : 15} color={fg} center>
        {title}
      </Txt>
    </Pressable>
  );
}

/** A text link: an action inside a sentence or a card. */
export function LinkText({ title, onPress }: { title: string; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="link" onPress={onPress} hitSlop={8}>
      <Txt weight="semibold" size={14} color={colors.action}>
        {title}
      </Txt>
    </Pressable>
  );
}

interface InputProps extends TextInputProps {
  label?: string;
  hint?: string;
  ltr?: boolean;
  /** A small button inside the box, at its end (for example show password). */
  trailing?: ReactNode;
}

export function Input({ label, hint, ltr, style, multiline, trailing, ...rest }: InputProps) {
  const { lang, rtl } = useI18n();
  const right = rtl && !ltr;
  // A button inside the box (show password) sits at its end: the right for left-to-right text.
  const end = right ? { left: 4 } : { right: 4 };
  return (
    <View style={{ gap: space.xs }}>
      {label ? <Muted weight="medium">{label}</Muted> : null}
      <View>
        <TextInput
          accessibilityLabel={label}
          placeholderTextColor="#94a3b8"
          multiline={multiline}
          {...rest}
          style={[
            styles.input,
            multiline && styles.inputMulti,
            {
              fontFamily: fonts[ltr ? "en" : lang].regular,
              textAlign: right ? "right" : "left",
              writingDirection: right ? "rtl" : "ltr",
            },
            trailing ? (right ? { paddingLeft: 48 } : { paddingRight: 48 }) : null,
            style,
          ]}
        />
        {trailing ? (
          <View style={[{ position: "absolute", top: 0, bottom: 0, justifyContent: "center" }, end]}>{trailing}</View>
        ) : null}
      </View>
      {hint ? <Muted>{hint}</Muted> : null}
    </View>
  );
}

/** A password box with a show/hide button (the text stays left-to-right in both languages). */
export function PasswordInput({ showLabel, hideLabel, ...props }: InputProps & { showLabel: string; hideLabel: string }) {
  const [shown, setShown] = useState(false);
  return (
    <Input
      {...props}
      ltr
      secureTextEntry={!shown}
      autoCapitalize="none"
      autoCorrect={false}
      trailing={
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={shown ? hideLabel : showLabel}
          accessibilityState={{ selected: shown }}
          onPress={() => setShown(!shown)}
          hitSlop={8}
          style={{ padding: 10 }}
          testID={props.testID ? `${props.testID}-reveal` : undefined}
        >
          <Icon name={shown ? "eye-off" : "eye"} size={20} color={colors.text2} />
        </Pressable>
      }
    />
  );
}

type Tone = "flag" | "info" | "neutral" | "action";

const TONES: Record<Tone, { bg: string; fg: string; border: string; icon: IconName }> = {
  flag: { bg: colors.flagBg, fg: colors.flagText, border: colors.flagBorder, icon: "flag" },
  info: { bg: colors.infoBg, fg: colors.infoText, border: colors.infoBg, icon: "info" },
  neutral: { bg: colors.card, fg: colors.text, border: colors.border, icon: "flag" },
  action: { bg: colors.actionSoft, fg: colors.actionDark, border: "#bfdbfe", icon: "check-circle" },
};

/** A message across the screen: a review flag or an error (amber), a fact (grey), a success (blue). */
export function Banner({
  tone = "info",
  children,
  icon,
  action,
}: {
  tone?: Tone;
  children: ReactNode;
  icon?: IconName | null;
  action?: ReactNode;
}) {
  const palette = TONES[tone];
  const iconName = icon === undefined ? palette.icon : icon;
  return (
    <View
      accessibilityRole={tone === "flag" ? "alert" : undefined}
      style={[styles.banner, { backgroundColor: palette.bg, borderColor: palette.border }]}
    >
      {iconName ? <Icon name={iconName} size={16} color={palette.fg} /> : null}
      <View style={{ flex: 1, gap: space.xs }}>
        {typeof children === "string" ? (
          <Txt size={14} color={palette.fg}>
            {children}
          </Txt>
        ) : (
          children
        )}
        {action}
      </View>
    </View>
  );
}

/** A small label: a status, a count, a role. */
export function Pill({ text, tone = "neutral" }: { text: string; tone?: "ok" | "warn" | "neutral" | "flag" }) {
  const palette = {
    ok: { bg: "#dcfce7", fg: "#14532d" },
    warn: { bg: colors.flagBg, fg: colors.flagText },
    flag: { bg: colors.flagBg, fg: colors.flagText },
    neutral: { bg: colors.infoBg, fg: colors.infoText },
  }[tone];
  return (
    <View style={[styles.pill, { backgroundColor: palette.bg }]}>
      <Txt size={12} weight="medium" color={palette.fg}>
        {text}
      </Txt>
    </View>
  );
}

/** A row of choices (account type, case part, history filter). */
export function Segmented<V extends string>({
  options,
  value,
  onChange,
  scroll = false,
  label,
}: {
  options: { value: V; label: string; icon?: IconName }[];
  value: V;
  onChange: (value: V) => void;
  scroll?: boolean;
  label?: string;
}) {
  const items = options.map((o) => {
    const on = o.value === value;
    return (
      <Pressable
        key={o.value}
        accessibilityRole="radio"
        accessibilityState={{ selected: on }}
        onPress={() => onChange(o.value)}
        style={[styles.segment, scroll ? styles.chip : { flex: 1 }, on && styles.segmentOn]}
      >
        {o.icon ? <Icon name={o.icon} size={15} color={on ? colors.action : colors.text2} /> : null}
        <Txt size={13} weight={on ? "semibold" : "medium"} color={on ? colors.action : colors.text2} center>
          {o.label}
        </Txt>
      </Pressable>
    );
  });
  if (scroll) {
    return (
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        accessibilityRole="radiogroup"
        accessibilityLabel={label}
        contentContainerStyle={{ gap: space.sm }}
      >
        {items}
      </ScrollView>
    );
  }
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={label} style={styles.segmented}>
      {items}
    </View>
  );
}

/** A label and its value on one line (details lists). */
export function KeyValue({ name, value, ltr }: { name: string; value: ReactNode; ltr?: boolean }) {
  return (
    <View style={styles.kv}>
      <Muted style={{ flexShrink: 0 }}>{name}</Muted>
      <View style={{ flex: 1, alignItems: "flex-end" }}>
        {typeof value === "string" || typeof value === "number" ? (
          <Txt size={14} weight="medium" ltr={ltr}>
            {String(value)}
          </Txt>
        ) : (
          value
        )}
      </View>
    </View>
  );
}

/** A grey block in place of content that is loading. */
export function SkeletonBlock({ height = 16, width = "100%" }: { height?: number; width?: `${number}%` | number }) {
  return <View style={{ height, width, backgroundColor: colors.border, borderRadius: 6 }} />;
}

export function SkeletonCard({ lines = 3 }: { lines?: number }) {
  return (
    <Card>
      <SkeletonBlock height={18} width="40%" />
      {Array.from({ length: lines }, (_, i) => (
        <SkeletonBlock key={i} width={i === lines - 1 ? "60%" : "100%"} />
      ))}
    </Card>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <Row style={{ justifyContent: "center", paddingVertical: space.xl }}>
      <ActivityIndicator color={colors.action} />
      <Muted>{label}</Muted>
    </Row>
  );
}

/** The research disclaimer the web app shows on every page. */
export function Disclaimer() {
  const { t } = useI18n();
  return (
    <View style={styles.disclaimer}>
      <Txt size={12} color={colors.flagText}>
        <Txt size={12} weight="semibold" color={colors.flagText}>
          {t("disclaimer.strong")}
        </Txt>{" "}
        {t("disclaimer.rest")}
      </Txt>
    </View>
  );
}

export const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  screenBody: { padding: space.lg, gap: space.md, paddingBottom: 48 },
  card: {
    backgroundColor: colors.card,
    borderRadius: radius,
    borderWidth: 1,
    borderColor: colors.border,
    padding: space.lg,
    gap: space.sm,
  },
  button: {
    minHeight: 46,
    paddingHorizontal: space.lg,
    borderRadius: 10,
    borderWidth: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: space.sm,
  },
  buttonSmall: { minHeight: 36, paddingHorizontal: space.md },
  input: {
    minHeight: 46,
    borderWidth: 1,
    borderColor: "#cbd5e1",
    borderRadius: 10,
    paddingHorizontal: space.md,
    paddingVertical: 10,
    fontSize: 15,
    color: colors.text,
    backgroundColor: colors.card,
  },
  inputMulti: { minHeight: 150, textAlignVertical: "top" },
  banner: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: space.sm,
    padding: space.md,
    borderRadius: 10,
    borderWidth: 1,
  },
  pill: { alignSelf: "flex-start", paddingHorizontal: 10, paddingVertical: 2, borderRadius: 999 },
  segmented: {
    flexDirection: "row",
    backgroundColor: colors.infoBg,
    borderRadius: 10,
    padding: 3,
    gap: 3,
  },
  segment: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 6,
    paddingVertical: 9,
    paddingHorizontal: space.sm,
    borderRadius: 8,
  },
  chip: { borderWidth: 1, borderColor: colors.border, backgroundColor: colors.card, paddingHorizontal: space.md },
  segmentOn: { backgroundColor: colors.card, borderColor: colors.action },
  kv: {
    flexDirection: "row",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: space.md,
    paddingVertical: 6,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  disclaimer: {
    backgroundColor: colors.disclaimerBg,
    paddingHorizontal: space.lg,
    paddingVertical: space.sm,
    borderTopWidth: 1,
    borderTopColor: colors.flagBorder,
  },
});
