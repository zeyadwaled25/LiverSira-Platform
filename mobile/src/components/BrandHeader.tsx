import { Image, type ImageSourcePropType, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Svg, { Path, Rect } from "react-native-svg";
import { useI18n } from "../lib/i18n";
import { colors, space } from "../lib/theme";
import { Logo } from "./Logo";
import { Row, Txt } from "./ui";

/** The institution's own logo, when there is one: put the file in assets/images/ and set it here, e.g.
 * `require("../../assets/images/institution-logo.png")`. Without it, a plain building mark stands in.
 * The name is "institution.name" in the shared strings (frontend/src/strings.ts). */
const INSTITUTION_LOGO: ImageSourcePropType | null = null;

export function InstitutionLogo({ size = 30 }: { size?: number }) {
  if (INSTITUTION_LOGO) {
    return (
      <Image
        source={INSTITUTION_LOGO}
        style={{ width: size, height: size, borderRadius: 7 }}
        resizeMode="contain"
        accessibilityElementsHidden
      />
    );
  }
  return (
    <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <Svg width={size} height={size} viewBox="0 0 32 32">
        <Rect x="0.5" y="0.5" width="31" height="31" rx="7.5" fill={colors.card} stroke={colors.border} />
        <Path d="M16 6.5 7 11.2V13h18v-1.8z" fill={colors.text2} />
        <Path d="M9.5 14.5h2.6v8h-2.6zM14.7 14.5h2.6v8h-2.6zM19.9 14.5h2.6v8h-2.6z" fill={colors.text2} />
        <Path d="M7 23.8h18v2.2H7z" fill={colors.text2} />
      </Svg>
    </View>
  );
}

/** The home tab's header, in place of a "Dashboard" title: the LiverSira logo and name at the start
 * and the institution the app is made for at the end. The app's direction puts the start on the left
 * in English and on the right in Arabic. */
export function BrandHeader() {
  const { t } = useI18n();
  const { top } = useSafeAreaInsets();
  const name = t("institution.name");
  return (
    <View style={[styles.bar, { paddingTop: top }]}>
      <Row style={styles.row}>
        <View accessible accessibilityRole="header" accessibilityLabel="LiverSira AI">
          <Logo size={28} />
        </View>
        <View style={styles.institution} accessible accessibilityLabel={t("institution.label", { name })}>
          <Row gap={space.sm}>
            <Txt weight="semibold" size={14} color={colors.text2} numberOfLines={2} style={styles.name}>
              {name}
            </Txt>
            <InstitutionLogo />
          </Row>
        </View>
      </Row>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    backgroundColor: colors.card,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: colors.border,
  },
  row: { minHeight: 56, paddingHorizontal: space.lg, justifyContent: "space-between" },
  institution: { flexShrink: 1, marginStart: space.md },
  name: { flexShrink: 1 },
});
