import { Pressable } from "react-native";
import { useI18n } from "../lib/i18n";
import { colors } from "../lib/theme";
import { Icon, Row, Txt } from "./ui";

/** Switches between English and Arabic; the label is always the other language's name. */
export function LanguageToggle() {
  const { t, lang, setLang } = useI18n();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={t("lang.switchLabel")}
      onPress={() => setLang(lang === "ar" ? "en" : "ar")}
      hitSlop={8}
      style={{
        borderWidth: 1,
        borderColor: colors.border,
        borderRadius: 999,
        paddingHorizontal: 12,
        paddingVertical: 6,
        backgroundColor: colors.card,
      }}
    >
      <Row gap={6}>
        <Icon name="globe" size={14} color={colors.action} />
        <Txt size={13} weight="semibold" color={colors.action}>
          {lang === "ar" ? "English" : "العربية"}
        </Txt>
      </Row>
    </Pressable>
  );
}
